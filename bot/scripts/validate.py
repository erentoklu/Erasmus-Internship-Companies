#!/usr/bin/env python3
"""Check company rows before they reach Google Sheets.

  validate.py check FILE   quick check of one batch file, for the agents (prints problems)
  validate.py gate         strict check of everything in bot/work/enriched/; writes
                           bot/work/validated.jsonl, bot/work/rejected.jsonl and
                           bot/work/validation_summary.json

The website escapes these values itself (escapeHTML in script.js), but anything that
could be read as HTML or script is still removed or rejected here, as a second layer.
This step does not use an LLM.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from common import (WORK, blocked_domains, bot_path, domain_matches, is_role_email, known_index,
                    load_config, load_taxonomy, max_new, name_key, registrable_domain, write_json,
                    write_jsonl)

FIELDS = ["company", "location", "category", "subcategory", "subcategory2", "description",
          "requirements", "contacts", "link"]
EXTRA_FIELDS = ["website", "careers_url", "source_url", "evidence_url", "confidence", "notes"]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,24}")
PHONE_RE = re.compile(r"\+?\d[\d\s().\-/]{6,20}\d")
URL_RE = re.compile(r"^https?://[^\s<>\"'`]+$", re.I)
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\u2028\u2029\ufeff]")
ACRONYMS = {"IT", "IOT", "AI", "UX", "UI", "PR", "HR", "R&D", "B2B", "B2C", "NGO", "3D", "5G", "AV", "EV",
            "ICT", "ERP", "CAD", "BIM", "SaaS", "HVAC", "PCB", "RF", "VR", "AR", "ML", "QA", "SEO"}


class Row:
    def __init__(self, raw: dict):
        self.raw = raw
        self.out: dict = {}
        self.errors: list[str] = []
        self.warnings: list[str] = []


def text(value) -> str:
    """Plain, single-line, HTML-free text."""
    if value is None:
        return ""
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    s = str(value)
    s = CONTROL_RE.sub(" ", s)
    s = re.sub(r"<[^>]*>", " ", s)
    s = s.replace("<", " ").replace(">", " ").replace("`", "'").replace('"', "'")
    s = s.replace("\u201c", "'").replace("\u201d", "'").replace("\u201e", "'")
    s = re.sub(r"\s+", " ", s).strip()
    s = s.lstrip("=").strip()
    return s


def title_case(s: str) -> str:
    words = []
    for w in s.split(" "):
        if w.upper() in {a.upper() for a in ACRONYMS}:
            words.append(next(a for a in ACRONYMS if a.upper() == w.upper()))
        elif w.lower() in {"and", "of", "for", "&", "in", "the", "to"} and words:
            words.append(w.lower())
        else:
            words.append(w[:1].upper() + w[1:])
    return " ".join(words)


def clean_url(value: str) -> str:
    u = text(value).strip().rstrip(".,;")
    if not u:
        return ""
    if u.lower().startswith(("javascript:", "data:", "vbscript:", "file:")):
        return "BAD"
    if "://" not in u and re.match(r"^[a-z0-9.\-]+\.[a-z]{2,}(/.*)?$", u, re.I):
        u = "https://" + u
    return u if URL_RE.match(u) else "BAD"


def check_row(raw: dict, tax: dict, cfg: dict, blocked: set[str]) -> Row:
    row = Row(raw)
    r = {k: raw.get(k, "") for k in FIELDS + EXTRA_FIELDS}
    countries = tax["countries"]
    allowed_countries = countries + tax.get("extra_countries", [])
    aliases = tax.get("country_aliases", {})
    excluded = {c.lower() for c in (cfg.get("excluded_countries") or [])}

    for k, v in r.items():
        if isinstance(v, str) and re.search(r"(javascript|vbscript)\s*:", v, re.I):
            row.errors.append(f"{k} contains a script-like value")

    # company
    company = text(r["company"])
    if not (2 <= len(company) <= 90):
        row.errors.append("company name missing or too long")
    row.out["company"] = company
    if raw.get("skip"):
        row.errors.append(f"skipped by agent: {text(r['notes'])[:200] or 'no reason given'}")
        for k in FIELDS + EXTRA_FIELDS:
            row.out.setdefault(k, text(r.get(k, "")))
        return row

    # location
    location = text(r["location"])
    for alias, target in aliases.items():
        location = re.sub(rf"\b{re.escape(alias)}\b", target, location, flags=re.I)
    country = next((c for c in allowed_countries if c.lower() in location.lower()), None)
    if not country:
        row.errors.append(f"location '{location}' has no allowed country (write 'City, Country')")
    else:
        if country.lower() in excluded:
            row.errors.append(f"{country} is excluded in config.yaml")
        parts = [p.strip() for p in location.split(",") if p.strip()]
        if len(parts) < 2:
            row.errors.append("location needs a city: 'City, Country'")
        if country not in countries:
            row.warnings.append(f"{country} is not in the website's country filter")
    row.out["location"] = location

    # category
    cats_in = [c.strip().upper() for c in text(r["category"]).split(",") if c.strip()]
    cats = [c for c in cats_in if c in tax["categories"]]
    dropped = [c for c in cats_in if c not in tax["categories"]]
    if dropped:
        row.warnings.append(f"category not in taxonomy, dropped: {', '.join(dropped)}")
    cats = cats[: tax.get("max_categories_per_company", 2)]
    if not cats:
        row.errors.append("no valid category (see bot/taxonomy.yaml)")
    row.out["category"] = ", ".join(cats)

    # sub-categories
    for key in ("subcategory", "subcategory2"):
        items = [title_case(text(s)) for s in text(r[key]).split(",") if text(s)]
        items = [s for s in items if len(s) <= 40][:3]
        row.out[key] = ", ".join(items)
    if not row.out["subcategory"]:
        row.warnings.append("subcategory empty")

    # description
    desc = text(r["description"])
    if EMAIL_RE.search(desc) or re.search(r"https?://|www\.", desc, re.I):
        row.errors.append("description must not contain links or e-mails")
    if len(desc) < 40:
        row.errors.append("description too short (min 40 characters)")
    if len(desc) > 320:
        row.errors.append("description too long (max 320 characters)")
    if desc and not desc.endswith((".", "!", "?")):
        desc += "."
    row.out["description"] = desc

    # requirements
    req = text(r["requirements"])
    if req and not req.lower().startswith("suitable for"):
        row.warnings.append("requirements should start with 'Suitable for'")
    if len(req) > 260:
        row.errors.append("requirements too long (max 260 characters)")
    if req and not req.endswith("."):
        req += "."
    row.out["requirements"] = req

    # links
    link = clean_url(r["link"]) or clean_url(r["website"])
    if not link or link == "BAD":
        row.errors.append("link missing or not a valid http(s) URL")
        link = ""
    else:
        dom = registrable_domain(link)
        if any(domain_matches(dom, b) for b in blocked):
            row.errors.append(f"link points to a directory or social site ({dom}); use the company's own website")
    row.out["link"] = link
    for key in ("website", "careers_url", "source_url", "evidence_url"):
        u = clean_url(r[key])
        if u == "BAD":
            row.warnings.append(f"{key} is not a valid URL, removed")
            u = ""
        row.out[key] = u

    # contacts: only role mailboxes and phone numbers, and only with evidence
    contacts = text(r["contacts"])
    emails = []
    for e in EMAIL_RE.findall(contacts):
        e = e.lower().strip(".")
        if not is_role_email(e):
            row.warnings.append(f"personal-looking e-mail removed: {e}")
        elif e not in emails:
            emails.append(e)
    rest = EMAIL_RE.sub(" ", contacts)
    phones = [re.sub(r"\s+", " ", p).strip() for p in PHONE_RE.findall(rest)]
    phones = [p for p in phones if 8 <= len(re.sub(r"\D", "", p)) <= 15]
    parts = emails[:2] + phones[:1]
    if parts and not row.out["evidence_url"]:
        row.warnings.append("contacts removed: evidence_url (page where they were found) is missing")
        parts = []
    row.out["contacts"] = ", ".join(parts)

    conf = text(r["confidence"]).lower()
    if conf not in ("high", "medium", "low"):
        conf = "low"
    row.out["confidence"] = conf
    if cfg.get("publish_mode") == "live" and conf == "low":
        row.errors.append("confidence low: not allowed in live mode")
    row.out["notes"] = text(r["notes"])[:300]
    return row


def load_rows(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    data = json.loads(raw)
    if isinstance(data, dict):
        data = data.get("companies") or data.get("rows") or [data]
    return [d for d in data if isinstance(d, dict)]


def cmd_check(args):
    path = bot_path(args.file, WORK)
    try:
        rows = load_rows(path)
    except json.JSONDecodeError as exc:
        print(f"INVALID JSON in {args.file}: {exc}")
        return 1
    tax, cfg, blocked = load_taxonomy(), load_config(), blocked_domains()
    idx = known_index()
    ok = 0
    for i, raw in enumerate(rows, 1):
        row = check_row(raw, tax, cfg, blocked)
        key = name_key(row.out["company"])
        dom = registrable_domain(row.out["link"])
        if key in idx["names"]:
            row.errors.append(f"already known: {idx['names'][key]}")
        elif dom and dom in idx["domains"]:
            row.errors.append(f"domain already known: {idx['domains'][dom]}")
        status = "OK" if not row.errors else "REJECT"
        ok += not row.errors
        print(f"{i}. {status} {row.out['company']}")
        for e in row.errors:
            print(f"   error: {e}")
        for w in row.warnings:
            print(f"   warning: {w}")
    print(f"{ok}/{len(rows)} rows pass")
    return 0


def cmd_gate(_args):
    tax, cfg, blocked = load_taxonomy(), load_config(), blocked_domains()
    idx = known_index()
    files = sorted((WORK / "enriched").glob("*.json")) + sorted((WORK / "enriched").glob("*.jsonl"))
    if (WORK / "fixed.json").exists():
        files.append(WORK / "fixed.json")
    valid, rejected, run_names, run_domains = [], [], {}, {}
    bad_files = []
    for f in files:
        try:
            rows = load_rows(f)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            bad_files.append(f"{f.name}: {exc}")
            continue
        for raw in rows:
            row = check_row(raw, tax, cfg, blocked)
            key = name_key(row.out["company"])
            dom = registrable_domain(row.out["link"])
            if key in idx["names"]:
                row.errors.append(f"already known: {idx['names'][key]}")
            elif dom and dom in idx["domains"]:
                row.errors.append(f"domain already known: {idx['domains'][dom]}")
            if not row.errors:
                if key in run_names or (dom and dom in run_domains):
                    # A later file (e.g. the checker's fixed.json) replaces an earlier row.
                    prev = run_names.get(key) or run_domains.get(dom)
                    if prev in valid:
                        valid.remove(prev)
                entry = dict(row.out)
                entry["warnings"] = row.warnings
                entry["batch_file"] = f.name
                valid.append(entry)
                run_names[key] = entry
                if dom:
                    run_domains[dom] = entry
            else:
                if raw.get("skip") and key in run_names:
                    # The checker vetoed a row that an enricher had accepted.
                    prev = run_names.pop(key)
                    if prev in valid:
                        valid.remove(prev)
                    run_domains = {d: v for d, v in run_domains.items() if v is not prev}
                rej = dict(row.out)
                rej["errors"] = row.errors
                rej["warnings"] = row.warnings
                rej["batch_file"] = f.name
                rej["raw"] = row.raw
                rejected.append(rej)
    # A rejected row that was later fixed should not be reported as rejected.
    valid_keys = {name_key(v["company"]) for v in valid}
    rejected = [r for r in rejected if name_key(r.get("company", "")) not in valid_keys]
    limit = max_new(cfg)
    if len(valid) > limit:
        for extra in valid[limit:]:
            extra = dict(extra)
            extra["errors"] = [f"over the per-run limit of {limit}"]
            rejected.append(extra)
        valid = valid[:limit]
    write_jsonl(WORK / "validated.jsonl", valid)
    write_jsonl(WORK / "rejected.jsonl", rejected)
    summary = {
        "files": [f.name for f in files],
        "bad_files": bad_files,
        "valid": len(valid),
        "rejected": len(rejected),
        "by_confidence": {c: sum(1 for v in valid if v["confidence"] == c) for c in ("high", "medium", "low")},
        "with_contacts": sum(1 for v in valid if v["contacts"]),
    }
    write_json(WORK / "validation_summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    for r in rejected[:30]:
        print(f"rejected: {r.get('company')} -> {'; '.join(r['errors'])}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("file")
    p.set_defaults(fn=cmd_check)
    sub.add_parser("gate").set_defaults(fn=cmd_gate)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
