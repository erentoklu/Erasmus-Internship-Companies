#!/usr/bin/env python3
"""Upkeep of the companies that are already on the site.

  upkeep.py auto [--max-minutes M]
      Runs before the agents and uses no AI. Picks this run's rows from bot/work/live.json:
      - links that point to a directory page (a technology park's profile page, Photo London ...)
        or are missing: reads the profile page, takes the company's own website from it and
        checks that the website names the company;
      - empty contacts: reads the company's own contact and imprint pages and takes shared
        mailboxes (careers@, info@ ...) on the company's own domain.
      Writes bot/work/updates/auto.json, bot/work/upkeep_misses.jsonl, bot/work/upkeep_summary.json
      and, for links it could not find, bot/work/fix-queue-N.jsonl for the fixer agent.
  upkeep.py status
      What `auto` did and which fix queues wait for the fixer (for the orchestrator).
  upkeep.py check FILE
      For the fixer agent: checks one update file against the live data and prints problems.
  upkeep.py gate
      Publish job: strict check of every update (bot/work/updates/*.json and the updates still
      waiting in bot/state/pending_updates.jsonl). Writes bot/work/updates_validated.jsonl and
      bot/work/updates_rejected.jsonl. No AI.

An update never overwrites what a person entered: a link is only replaced while it still points
to a directory page or is missing, and contacts are only written into an empty cell. The Apps
Script web app checks both again before it writes, and logs every change in the
"Bot Güncellemeler" sheet.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import math
import re
import sys
import time
from urllib.parse import urlparse

from common import (STATE, WORK, blocked_domains, bot_path, die, host_of, is_blocked_link, is_role_email,
                    load_config, load_live, name_key, read_jsonl, registrable_domain, rel, strip_accents,
                    today, write_json, write_jsonl)
from validate import EMAIL_RE, PHONE_RE, clean_url, text

UPDATES = WORK / "updates"
LOG = STATE / "upkeep.jsonl"
PENDING = STATE / "pending_updates.jsonl"
RETRY_DAYS = 180
FIELDS = ("link", "contacts")
# Results in bot/state/upkeep.jsonl after which a field is never touched again: the fix was written
# (or suggested, in review mode), or someone changed the cell before the bot could.
DONE = ("updated", "suggested", "conflict")

# Links on a directory's profile page that are never the company's own website.
NOT_A_WEBSITE = ("linkedin.", "facebook.", "instagram.", "twitter.", "x.com/", "youtube.", "youtu.be",
                 "tiktok.", "xing.", "glassdoor.", "google.", "goo.gl", "apple.com", "maps.", "wa.me",
                 "t.me", "pinterest.", "spotify.", "soundcloud.", "vimeo.", "flickr.", "behance.",
                 "dribbble.", "medium.com", "github.com", "bit.ly", "linktr.ee", "eventbrite.",
                 "europa.eu", "cookiedatabase.", "datocms-assets.", "wordpress.org", "w3.org")
FILE_EXT = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".zip", ".doc", ".docx", ".ppt",
            ".pptx", ".xls", ".xlsx", ".mp3", ".mp4", ".ics")
WEBSITE_HINT = re.compile(
    r"web ?site|homepage|home page|webseite|ga naar|naar website|bezoek|visit|learn more|more info|"
    r"sito|sitio|site web|site internet|strona|\bwww\.", re.I)
PARKED = re.compile(r"domain (is|may be) for sale|buy this domain|this domain (is|has been) (parked|registered)|"
                    r"domain parking|hugedomains|sedo\.com|dan\.com|afternic|parked free", re.I)
# Words that say little about which company a name means.
GENERIC = {
    "the", "and", "for", "digital", "agency", "studio", "studios", "gallery", "galerie", "galeria",
    "galleria", "group", "systems", "system", "solutions", "solution", "technologies", "technology",
    "tech", "engineering", "consulting", "consultancy", "services", "service", "international",
    "europe", "european", "company", "design", "media", "labs", "lab", "software", "art", "arts",
    "photo", "photography", "fine", "contemporary", "projects", "project", "house", "center",
    "centre", "institute", "partners", "team", "global", "creative", "development", "industries",
    "products", "research", "innovation", "innovations", "network", "online", "communication",
    "communications", "marketing", "strategy", "interactive", "productions", "production", "works",
    "eindhoven", "london", "paris", "berlin", "amsterdam", "porto", "poznan", "rotterdam", "utrecht",
}
# Mailbox words: careers first, then general ones. Other shared mailboxes are not used here.
CAREER_WORDS = ("career", "karriere", "jobs", "job", "hr", "recruit", "talent", "people", "bewerb", "apply",
                "intern", "praktik", "stage", "stagi", "vacature", "werkenbij", "empleo", "trabaj", "lavora",
                "kariera", "praca", "rekrut", "personal", "rh", "emploi", "candidat")
GENERAL_WORDS = ("info", "contact", "kontakt", "hello", "hallo", "hi", "hey", "office", "mail", "post",
                 "team", "general", "welcome", "enquir", "inquir", "studio", "bureau", "biuro", "kancelar",
                 "ufficio", "oficina", "hola", "ciao", "bonjour", "hej", "ahoj", "moi", "hei", "contatt",
                 "contacto", "geral", "zentrale", "central", "headoffice", "reception", "secretar",
                 "sekretar", "gallery", "galerie", "atelier")
BAD_MAILBOX = ("privacy", "datenschutz", "dpo", "gdpr", "rgpd", "abuse", "webmaster", "postmaster",
               "hostmaster", "noreply", "billing", "invoice", "rechnung", "factur", "accounting",
               "newsletter", "unsubscribe", "security", "legal", "compliance", "press", "presse",
               "media", "support", "helpdesk", "service", "sales", "order", "shop", "booking",
               "ticket", "reservation")


# ---------------------------------------------------------------- small helpers

def contacts_of(row: dict) -> str:
    return str(row.get("contacts") or row.get("contact") or "").strip()


def link_problem(link: str, blocked: set[str]) -> str:
    """Why a site link needs fixing ('' when it is fine)."""
    link = str(link or "").strip()
    if not re.match(r"^https?://[^\s]+\.[^\s]+$", link, re.I):
        return "missing"
    if is_blocked_link(link, blocked):
        return f"directory page ({host_of(link)})"
    return ""


def row_id(row: dict):
    try:
        return int(str(row.get("id", "")).strip())
    except ValueError:
        return None


def words(name: str) -> list[str]:
    """Distinctive lower-case words of a company name."""
    from common import LEGAL_SUFFIXES
    plain = strip_accents(str(name or "")).lower()
    out = []
    for w in re.split(r"[^a-z0-9]+", plain):
        if len(w) >= 3 and w not in GENERIC and w not in LEGAL_SUFFIXES and w not in out:
            out.append(w)
    return out


def compact(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", strip_accents(str(value or "")).lower())


def domain_names_company(company: str, url: str) -> bool:
    label = registrable_domain(url).split(".")[0].replace("-", "")
    key = name_key(company)
    if len(label) < 3 or not key:
        return False
    if (len(label) >= 4 and label in key) or key in label:
        return True
    if len(key) >= 6 and key[:6] in label:
        return True
    return any(len(w) >= 4 and w in label for w in words(company))


def clean_link(url: str) -> str:
    """Scheme, host and path only: drops tracking parameters and fragments."""
    p = urlparse(url)
    path = p.path or "/"
    return f"{p.scheme}://{p.netloc}{path}"


def load_log() -> dict:
    """Latest result per (id, field) from bot/state/upkeep.jsonl."""
    latest = {}
    for r in read_jsonl(LOG):
        try:
            key = (int(r.get("id")), r.get("field"))
        except (TypeError, ValueError):
            continue
        latest[key] = r
    return latest


def is_recent(date: str, days: int = RETRY_DAYS) -> bool:
    try:
        return (dt.date.today() - dt.date.fromisoformat(str(date)[:10])).days < days
    except ValueError:
        return False


def pending_ids() -> set[int]:
    return {i for i in (row_id(r) for r in read_jsonl(PENDING)) if i is not None}


def cfg_int(cfg: dict, key: str, default: int) -> int:
    try:
        return max(0, int(cfg.get(key, default)))
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- choosing rows

def plan(live: list[dict], cfg: dict, blocked: set[str]) -> dict:
    """Rows for this run: auto link fixes, auto contact fills and rows for the fixer agent."""
    log = load_log()
    waiting = pending_ids()
    link_auto, contact_auto, agent_first, agent_later = [], [], [], []
    for row in sorted(live, key=lambda r: row_id(r) or 0):
        rid = row_id(row)
        if rid is None or rid in waiting:
            continue
        problem = link_problem(row.get("link", ""), blocked)
        if problem:
            last = log.get((rid, "link"))
            result = last.get("result") if last else ""
            if result in DONE:
                continue
            if result in ("not_found", "rejected", "auto_failed") and is_recent(last.get("date", "")):
                if result == "auto_failed":
                    agent_later.append(row)
                continue
            if problem == "missing":
                agent_first.append(row)
            else:
                link_auto.append(row)
        elif not contacts_of(row):
            last = log.get((rid, "contacts"))
            result = last.get("result") if last else ""
            if result in DONE:
                continue
            if result and is_recent(last.get("date", "")):
                continue
            contact_auto.append(row)
    return {
        "links": link_auto[: cfg_int(cfg, "upkeep_links_per_run", 80)],
        "contacts": contact_auto[: cfg_int(cfg, "upkeep_contacts_per_run", 80)],
        "agent": agent_first + agent_later,
        "remaining_links": len(link_auto) + len(agent_first) + len(agent_later),
        "remaining_contacts": len(contact_auto),
    }


# ---------------------------------------------------------------- finding the website

def website_candidates(final_url: str, body: bytes, company: str, blocked: set[str]) -> list[dict]:
    """External links on a directory profile page, best first, with a score."""
    from page import clean, soup_of
    soup = soup_of(body)
    for tag in soup.find_all(["footer", "nav", "header"]):
        tag.decompose()
    own = registrable_domain(final_url)
    found = {}
    for i, a in enumerate(soup.find_all("a", href=True)):
        href = a["href"].strip()
        if not href.lower().startswith(("http://", "https://")):
            continue
        low = href.lower()
        if registrable_domain(href) in ("", own) or any(s in low for s in NOT_A_WEBSITE):
            continue
        if urlparse(low).path.endswith(FILE_EXT) or is_blocked_link(href, blocked):
            continue
        label = clean(a.get_text(" ") or a.get("title", "") or a.get("aria-label", ""))[:80]
        score = 0
        if domain_names_company(company, href):
            score += 3
        if WEBSITE_HINT.search(label) or (label and registrable_domain(label) == registrable_domain(href)):
            score += 2
        if urlparse(href).path in ("", "/"):
            score += 1
        url = clean_link(href)
        if url not in found or found[url]["score"] < score:
            found[url] = {"url": url, "score": score, "text": label, "order": i}
    return sorted(found.values(), key=lambda c: (-c["score"], c["order"]))


def site_names_company(company: str, final_url: str, body: bytes) -> tuple[bool, str]:
    """Does this page belong to the company? Returns (yes, reason)."""
    from page import meta, page_text, soup_of
    soup = soup_of(body)
    info = meta(soup)
    head = " ".join([info["title"], info["site_name"], info["description"]])
    body_text = page_text(soup)[:8000]
    if PARKED.search(head + " " + body_text[:3000]):
        return False, "looks like a parked or for-sale domain"
    key = name_key(company)
    hay = compact(head + " " + body_text)
    if len(key) >= 4 and key in hay:
        return True, "the site shows the company name"
    plain = " " + re.sub(r"[^a-z0-9]+", " ", strip_accents(head + " " + body_text).lower()) + " "
    hits = [w for w in words(company) if len(w) >= 4 and f" {w} " in plain]
    if hits:
        return True, f"the site shows '{hits[0]}'"
    return False, "the site does not show the company name"


def find_website(row: dict, fetch, blocked: set[str]) -> tuple[dict | None, str, tuple | None]:
    """(result, reason, (final_url, body)) for a row whose link is a directory profile page."""
    from page import FetchError
    company = str(row.get("company", ""))
    try:
        final, body, _ = fetch(str(row.get("link", "")).strip())
    except FetchError as exc:
        return None, f"directory page could not be read ({exc})", None
    candidates = [c for c in website_candidates(final, body, company, blocked) if c["score"] >= 2]
    if not candidates:
        return None, "the directory page links to no website for this company", None
    reasons = []
    for cand in candidates[:2]:
        try:
            site_final, site_body, ctype = fetch(cand["url"])
        except FetchError as exc:
            reasons.append(f"{cand['url']} could not be read ({exc})")
            continue
        if ctype and "html" not in ctype.lower():
            reasons.append(f"{cand['url']} is not a web page")
            continue
        if is_blocked_link(site_final, blocked):
            reasons.append(f"{cand['url']} redirects to a directory or social site")
            continue
        same = registrable_domain(site_final) == registrable_domain(cand["url"])
        if not same and not domain_names_company(company, site_final):
            reasons.append(f"{cand['url']} redirects to {host_of(site_final)}")
            continue
        ok, why = site_names_company(company, site_final, site_body)
        if not ok:
            reasons.append(f"{cand['url']}: {why}")
            continue
        named = domain_names_company(company, site_final)
        result = {
            "link": clean_link(site_final),
            "confidence": "high" if named else "medium",
            "notes": f"Website from the directory page ({host_of(row.get('link', ''))}); {why}.",
        }
        return result, "", (site_final, site_body)
    return None, "; ".join(reasons) or "no website confirmed", None


# ---------------------------------------------------------------- contacts

def mailbox_rank(email: str) -> int | None:
    local = email.split("@", 1)[0].lower()
    tokens = [t for t in re.split(r"[._+\-]+", local) if t] or [local]

    def has(word_list):
        # words of up to three letters must be the whole token ("hr", "job"), longer ones may start it
        for tok in tokens:
            for w in word_list:
                if (len(w) <= 3 and tok == w) or (len(w) > 3 and tok.startswith(w)):
                    return True
        return False

    if has(BAD_MAILBOX):
        return None
    if has(CAREER_WORDS):
        return 0
    if has(GENERAL_WORDS):
        return 1
    return None


def pick_contacts(info: dict, site_url: str) -> dict | None:
    """Shared mailboxes on the company's own domain (and a phone from a tel: link on the same page)."""
    own = registrable_domain(site_url)
    picks = []
    for n, e in enumerate(info.get("emails") or []):
        email = str(e.get("email", "")).lower()
        if not EMAIL_RE.fullmatch(email) or registrable_domain(email.split("@", 1)[1]) != own:
            continue
        if not is_role_email(email):
            continue
        rank = mailbox_rank(email)
        if rank is not None:
            picks.append((rank, n, email, e.get("source", "")))
    if not picks:
        return None
    picks.sort()
    chosen = [p[2] for p in picks[:2]]
    evidence = picks[0][3] or site_url
    phone = next((p["phone"] for p in info.get("phones") or []
                  if p.get("tel_link") and p.get("source") == evidence), "")
    careers = next((c["url"] for c in info.get("careers_links") or []
                    if registrable_domain(c.get("url", "")) == own), "")
    contacts = ", ".join(chosen + ([phone] if phone else []))
    return {"contacts": contacts, "evidence_url": evidence, "careers_url": careers}


# ---------------------------------------------------------------- auto

def work_one(job: dict, blocked: set[str], fetch, contact_info) -> dict:
    """One row: returns {"update": ... or None, "misses": [...]}."""
    from page import FetchError
    row = job["row"]
    rid, company = row_id(row), str(row.get("company", ""))
    update = {"id": rid, "company": company, "method": "auto"}
    misses = []
    first = None
    site = ""
    if job["kind"] == "link":
        found, reason, first = find_website(row, fetch, blocked)
        if not found:
            return {"update": None, "misses": [{"id": rid, "company": company, "field": "link", "reason": reason}]}
        update.update(found)
        site = found["link"]
    else:
        site = str(row.get("link", "")).strip()
        update["confidence"] = "high"
    if not contacts_of(row):
        try:
            info = contact_info(site, 3, first) if first else contact_info(site, 3)
            picked = pick_contacts(info, info.get("url") or site)
        except FetchError as exc:
            picked, info = None, {"errors": [str(exc)]}
        if picked:
            update.update({"contacts": picked["contacts"], "evidence_url": picked["evidence_url"],
                           "careers_url": picked["careers_url"]})
        else:
            why = "no shared mailbox on the company's own site"
            if info.get("errors") and not info.get("emails"):
                why = f"site could not be read ({info['errors'][0][:120]})"
            misses.append({"id": rid, "company": company, "field": "contacts", "reason": why})
    if not update.get("link") and not update.get("contacts"):
        return {"update": None, "misses": misses}
    update.setdefault("notes", "")
    return {"update": update, "misses": misses}


def write_fix_queues(rows: list[dict], reasons: dict, blocked: set[str], size: int) -> list[str]:
    for old in WORK.glob("fix-queue-*.jsonl"):
        old.unlink()
    if not rows:
        return []
    batches = max(1, math.ceil(len(rows) / max(1, size)))
    per = math.ceil(len(rows) / batches)
    paths = []
    for i in range(batches):
        part = rows[i * per:(i + 1) * per]
        if not part:
            continue
        lines = []
        for r in part:
            needs = ["link"] + ([] if contacts_of(r) else ["contacts"])
            lines.append({"id": row_id(r), "company": str(r.get("company", "")), "location": str(r.get("location", "")),
                          "link": str(r.get("link", "")).strip(), "needs": needs,
                          "hint": reasons.get(row_id(r)) or link_problem(r.get("link", ""), blocked)})
        p = WORK / f"fix-queue-{i + 1}.jsonl"
        write_jsonl(p, lines)
        paths.append(rel(p))
    return paths


def cmd_auto(args):
    from page import contact_info, fetch
    if (WORK / "upkeep_summary.json").exists() and not args.force:
        print("upkeep.py auto already ran in this run: see `python3 bot/scripts/upkeep.py status`.")
        return 0
    cfg = load_config()
    blocked = blocked_domains()
    live = load_live()
    chosen = plan(live, cfg, blocked)
    jobs = [{"kind": "link", "row": r} for r in chosen["links"]] + [{"kind": "contacts", "row": r} for r in chosen["contacts"]]
    started = time.time()
    deadline = started + args.max_minutes * 60
    updates, misses, skipped = [], [], 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {}
        for job in jobs:
            futures[pool.submit(lambda j=job: None if time.time() > deadline else work_one(j, blocked, fetch, contact_info))] = job
        for fut in concurrent.futures.as_completed(futures):
            job = futures[fut]
            try:
                res = fut.result()
            except Exception as exc:  # noqa: BLE001 - one bad page must not stop the run
                field = "link" if job["kind"] == "link" else "contacts"
                res = {"update": None, "misses": [{"id": row_id(job["row"]), "company": job["row"].get("company", ""),
                                                   "field": field, "reason": f"error: {exc.__class__.__name__}"}]}
            if res is None:
                skipped += 1
                continue
            if res["update"]:
                updates.append(res["update"])
            misses += res["misses"]
    updates.sort(key=lambda u: u["id"])
    misses.sort(key=lambda m: (m["id"], m["field"]))
    UPDATES.mkdir(parents=True, exist_ok=True)
    write_json(UPDATES / "auto.json", updates)
    write_jsonl(WORK / "upkeep_misses.jsonl", misses)

    # The fixer agent gets missing links first, then links that the automatic step could not find.
    link_misses = {m["id"]: m["reason"] for m in misses if m["field"] == "link"}
    by_id = {row_id(r): r for r in live}
    agent_rows = chosen["agent"] + [by_id[i] for i in link_misses if i in by_id]
    seen, unique = set(), []
    for r in agent_rows:
        if row_id(r) not in seen:
            seen.add(row_id(r))
            unique.append(r)
    agent_rows = unique[: cfg_int(cfg, "upkeep_agent_per_run", 15)]
    queues = write_fix_queues(agent_rows, link_misses, blocked, cfg_int(cfg, "enricher_batch_size", 8) or 8)

    summary = {
        "date": today(),
        "links_tried": len(chosen["links"]),
        "links_found": sum(1 for u in updates if u.get("link")),
        "contacts_tried": len(chosen["contacts"]) + sum(1 for r in chosen["links"] if not contacts_of(r)),
        "contacts_found": sum(1 for u in updates if u.get("contacts")),
        "not_finished": skipped,
        "misses": len(misses),
        "agent_rows": len(agent_rows),
        "fix_queues": queues,
        "remaining_links": chosen["remaining_links"],
        "remaining_contacts": chosen["remaining_contacts"],
        "minutes": round((time.time() - started) / 60, 1),
    }
    write_json(WORK / "upkeep_summary.json", summary)
    print(status_text(summary))
    return 0


def status_text(s: dict) -> str:
    lines = [
        f"Upkeep without AI ({s.get('minutes', '?')} min): website found for {s.get('links_found', 0)} of "
        f"{s.get('links_tried', 0)} directory links; contacts found for {s.get('contacts_found', 0)} of "
        f"{s.get('contacts_tried', 0)} companies without contacts.",
        f"Still to do on the site: {s.get('remaining_links', 0)} links, {s.get('remaining_contacts', 0)} companies "
        "without contacts.",
    ]
    if s.get("not_finished"):
        lines.append(f"{s['not_finished']} rows were left for the next run (time limit).")
    queues = s.get("fix_queues") or []
    if queues:
        lines.append(f"Fix queues for the fixer agent ({s.get('agent_rows', 0)} companies):")
        for q in queues:
            out = q.replace("fix-queue-", "updates/batch-").replace(".jsonl", ".json")
            lines.append(f"  {q}  ->  write results to {out}")
    else:
        lines.append("No fix queue for the fixer agent in this run.")
    return "\n".join(lines)


def cmd_status(_args):
    path = WORK / "upkeep_summary.json"
    if not path.exists():
        print("upkeep.py auto did not run in this run (no bot/work/upkeep_summary.json).")
        return 0
    print(status_text(json.loads(path.read_text(encoding="utf-8"))))
    return 0


# ---------------------------------------------------------------- checking updates

class Checker:
    def __init__(self):
        cfg = load_config()
        self.mode = cfg.get("publish_mode", "review")
        self.blocked = blocked_domains()
        self.live = {row_id(r): r for r in load_live() if row_id(r) is not None}
        self.site_domains: dict[str, set[str]] = {}
        for r in self.live.values():
            link = str(r.get("link", "")).strip()
            if link and not link_problem(link, self.blocked):
                self.site_domains.setdefault(registrable_domain(link), set()).add(name_key(r.get("company", "")))

    def check(self, raw: dict) -> tuple[dict, list[str], list[str]]:
        errors, warnings = [], []
        rid = row_id(raw)
        live = self.live.get(rid)
        out = {"id": rid, "company": text(raw.get("company")), "old_link": "", "link": "", "contacts": "",
               "evidence_url": "", "careers_url": "", "confidence": "", "method": text(raw.get("method")) or "agent",
               "notes": text(raw.get("notes"))[:300],
               "attempted": ["link"] if raw.get("skip") else [f for f in FIELDS if raw.get(f)]}
        if rid is None or live is None:
            return out, ["id is not on the site"], warnings
        out["company"] = str(live.get("company", ""))
        if name_key(raw.get("company", "")) != name_key(live.get("company", "")):
            return out, [f"company does not match site id {rid} ({live.get('company')})"], warnings
        if raw.get("skip"):
            out["not_found"] = True
            return out, [f"not found: {out['notes'] or 'no reason given'}"], warnings
        live_link = str(live.get("link", "")).strip()
        out["old_link"] = live_link
        needs_link = bool(link_problem(live_link, self.blocked))
        new_link = clean_url(raw.get("link", "")) if raw.get("link") else ""
        if new_link == "BAD":
            errors.append("link is not a valid http(s) URL")
        elif new_link and not needs_link:
            warnings.append("the site's link is already the company's own website; new link ignored")
        elif new_link:
            dom = registrable_domain(new_link)
            others = self.site_domains.get(dom, set()) - {name_key(live.get("company", ""))}
            if is_blocked_link(new_link, self.blocked):
                errors.append(f"link points to a directory or social site ({host_of(new_link)})")
            elif others:
                errors.append(f"{dom} is already the website of another company on the site")
            else:
                out["link"] = clean_link(new_link)
        site = out["link"] or ("" if needs_link else live_link)
        contacts = text(raw.get("contacts"))
        if contacts:
            if contacts_of(live):
                warnings.append("contacts are already filled on the site; new contacts ignored")
            elif not site:
                warnings.append("contacts ignored: the company has no own website on the site yet")
            else:
                out["contacts"], out["evidence_url"] = self.contacts(contacts, raw, site, warnings)
        careers = clean_url(raw.get("careers_url", "")) if raw.get("careers_url") else ""
        if careers and careers != "BAD" and site and registrable_domain(careers) == registrable_domain(site):
            out["careers_url"] = careers
        conf = text(raw.get("confidence")).lower()
        out["confidence"] = conf if conf in ("high", "medium", "low") else "low"
        if out["confidence"] == "low":
            errors.append("confidence low: existing companies are only changed with high or medium confidence")
        if not errors and not out["link"] and not out["contacts"]:
            errors.append("nothing to change" + (f" ({warnings[-1]})" if warnings else ""))
        return out, errors, warnings

    def contacts(self, contacts: str, raw: dict, site: str, warnings: list[str]) -> tuple[str, str]:
        own = registrable_domain(site)
        evidence = clean_url(raw.get("evidence_url", "")) if raw.get("evidence_url") else ""
        if not evidence or evidence == "BAD" or registrable_domain(evidence) != own:
            warnings.append("contacts removed: evidence_url must be a page on the company's own website")
            return "", ""
        emails = []
        for e in EMAIL_RE.findall(contacts):
            e = e.lower().strip(".")
            if registrable_domain(e.split("@", 1)[1]) != own:
                warnings.append(f"e-mail removed (not on the company's domain {own}): {e}")
            elif not is_role_email(e):
                warnings.append(f"personal-looking e-mail removed: {e}")
            elif e not in emails:
                emails.append(e)
        rest = EMAIL_RE.sub(" ", contacts)
        phones = [re.sub(r"\s+", " ", p).strip() for p in PHONE_RE.findall(rest)]
        phones = [p for p in phones if 8 <= len(re.sub(r"\D", "", p)) <= 15]
        if not emails:
            warnings.append("contacts removed: no shared mailbox on the company's own domain")
            return "", ""
        return ", ".join(emails[:2] + phones[:1]), evidence


def load_updates(path) -> list[dict]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("updates") or data.get("rows") or [data]
    return [d for d in data if isinstance(d, dict)]


def cmd_check(args):
    path = bot_path(args.file, WORK)
    try:
        rows = load_updates(path)
    except json.JSONDecodeError as exc:
        print(f"INVALID JSON in {args.file}: {exc}")
        return 1
    checker = Checker()
    ok = 0
    for i, raw in enumerate(rows, 1):
        out, errors, warnings = checker.check(raw)
        if raw.get("skip") and errors and errors[0].startswith("not found"):
            print(f"{i}. SKIP {out['company']}: {out['notes']}")
            continue
        ok += not errors
        changes = ", ".join(x for x in ("link" if out["link"] else "", "contacts" if out["contacts"] else "") if x)
        print(f"{i}. {'OK' if not errors else 'REJECT'} {out['company']}" + (f" ({changes})" if changes and not errors else ""))
        for e in errors:
            print(f"   error: {e}")
        for w in warnings:
            print(f"   warning: {w}")
    print(f"{ok}/{len(rows)} updates pass")
    return 0


def cmd_gate(_args):
    checker = Checker()
    files = sorted(UPDATES.glob("*.json")) if UPDATES.is_dir() else []
    entries = [(raw, "pending") for raw in read_jsonl(PENDING)]
    bad_files = []
    for f in files:
        try:
            entries += [(raw, f.name) for raw in load_updates(f)]
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            bad_files.append(f"{f.name}: {exc}")
    valid: dict[int, dict] = {}
    rejected = []
    for raw, origin in entries:
        out, errors, warnings = checker.check(raw)
        out["origin"] = origin
        if errors:
            rej = dict(out, errors=errors, warnings=warnings)
            if out.get("not_found"):
                rej["kind"] = "not_found"
            rejected.append(rej)
            continue
        out["warnings"] = warnings
        valid[out["id"]] = out  # a later file replaces an earlier update of the same company
    # Two different companies must not get the same new website.
    by_domain: dict[str, list[dict]] = {}
    for v in valid.values():
        if v["link"]:
            by_domain.setdefault(registrable_domain(v["link"]), []).append(v)
    for dom, group in by_domain.items():
        if len({name_key(v["company"]) for v in group}) > 1:
            for v in group:
                valid.pop(v["id"], None)
                rejected.append(dict(v, errors=[f"{dom} was found for several companies in this run"]))
    validated = sorted(valid.values(), key=lambda v: v["id"])
    write_jsonl(WORK / "updates_validated.jsonl", validated)
    write_jsonl(WORK / "updates_rejected.jsonl", rejected)
    summary = {
        "files": [f.name for f in files],
        "bad_files": bad_files,
        "valid": len(validated),
        "links": sum(1 for v in validated if v["link"]),
        "contacts": sum(1 for v in validated if v["contacts"]),
        "rejected": len(rejected),
        "pending_in": sum(1 for _, o in entries if o == "pending"),
    }
    write_json(WORK / "updates_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    for r in rejected[:30]:
        print(f"rejected: {r.get('company')} (id {r.get('id')}) -> {'; '.join(r['errors'])}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("auto")
    p.add_argument("--max-minutes", type=float, default=25)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--force", action="store_true", help="run again even if it already ran")
    p.set_defaults(fn=cmd_auto)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    p = sub.add_parser("check")
    p.add_argument("file")
    p.set_defaults(fn=cmd_check)
    sub.add_parser("gate").set_defaults(fn=cmd_gate)
    args = ap.parse_args()
    if not (WORK / "live.json").exists():
        die("bot/work/live.json missing: run python3 bot/scripts/fetch_live.py first")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
