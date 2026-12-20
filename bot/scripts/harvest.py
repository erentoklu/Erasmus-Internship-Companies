#!/usr/bin/env python3
"""Pull company names and links out of a directory page (tech park, cluster, association list).

  harvest.py list URL --link-match REGEX [--exclude REGEX] [--selector CSS]
                      [--pages N --page-param page | --page-template "https://x/page/{n}/"]
                      [--max-items N] --out bot/work/harvest/NAME.jsonl
      Collects links whose URL matches REGEX (company profile pages or company websites).

  harvest.py json URL --items-path data.items --name-key name [--website-key website]
                      [--profile-key url] --out bot/work/harvest/NAME.jsonl
      Same, for directories that load their list from a JSON endpoint.

  harvest.py resolve --file bot/work/harvest/NAME.jsonl [--max-items N]
      Opens each profile page that has no website yet and fills in the company's
      own website (the first external link that is not social media or a directory).

Each output line: {"company", "website", "profile_url", "source_url"}.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from common import (WORK, blocked_domains, bot_path, domain_matches, name_key, read_jsonl,
                    registrable_domain, rel, write_jsonl)
from page import FetchError, clean, fetch, links, soup_of

GENERIC_TEXT = re.compile(
    r"^(read more|more|details?|learn more|view|view profile|profile|visit|website|mehr|meer|"
    r"lees meer|weiterlesen|en savoir plus|leer más|scopri di più|więcej|zobacz|>|»|→|\+|)$",
    re.I,
)
WEBSITE_HINT = re.compile(r"website|homepage|www\.|visit|web ?site|webseite|strona|sito|sitio|site web", re.I)
SOCIAL = ("linkedin.", "facebook.", "instagram.", "twitter.", "x.com", "youtube.", "tiktok.",
          "xing.", "glassdoor.", "google.", "apple.com", "maps.", "wa.me", "t.me", "pinterest.")


def name_from(text: str, url: str) -> str:
    text = clean(text)
    if text and not GENERIC_TEXT.match(text) and len(text) <= 90:
        return text
    slug = [p for p in urlparse(url).path.split("/") if p]
    if not slug:
        return registrable_domain(url).split(".")[0].title()
    return re.sub(r"[-_]+", " ", slug[-1]).strip().title()


def is_candidate_website(url: str, blocked: set[str]) -> bool:
    dom = registrable_domain(url)
    if not dom or any(s in url.lower() for s in SOCIAL):
        return False
    return not any(domain_matches(dom, b) for b in blocked)


def page_urls(args) -> list[str]:
    urls = [args.url]
    if args.page_template:
        urls += [args.page_template.format(n=n) for n in range(2, args.pages + 1)]
    elif args.pages > 1:
        sep = "&" if "?" in args.url else "?"
        urls += [f"{args.url}{sep}{args.page_param}={n}" for n in range(2, args.pages + 1)]
    return urls


def cmd_list(args):
    match = re.compile(args.link_match, re.I)
    exclude = re.compile(args.exclude, re.I) if args.exclude else None
    blocked = blocked_domains()
    source_dom = registrable_domain(args.url)
    items, seen = [], set()
    for url in page_urls(args):
        try:
            final, body, _ = fetch(url)
        except FetchError as exc:
            print(f"FETCH FAILED {url}: {exc}")
            if url == args.url:
                return 3
            break
        soup = soup_of(body)
        scope = soup.select(args.selector) if args.selector else [soup]
        found_here = 0
        for node in scope:
            sub = BeautifulSoup(str(node), "lxml")
            for item in links(sub, final):
                u = item["url"]
                if not match.search(u) or (exclude and exclude.search(u)) or u in seen:
                    continue
                seen.add(u)
                found_here += 1
                own_site = registrable_domain(u) != source_dom and is_candidate_website(u, blocked)
                items.append({
                    "company": name_from(item["text"], u),
                    "website": u if own_site else "",
                    "profile_url": "" if own_site else u,
                    "source_url": args.url,
                })
        print(f"{url}: {found_here} matching links")
        if found_here == 0 and url != args.url:
            break
        if len(items) >= args.max_items:
            break
    items = dedupe_names(items)[: args.max_items]
    out = bot_path(args.out, WORK)
    write_jsonl(out, items)
    print(f"saved {len(items)} items to {rel(out)}")
    for it in items[:15]:
        print(f"  {it['company']} | {it['website'] or it['profile_url']}")
    if len(items) > 15:
        print(f"  ... {len(items) - 15} more")
    return 0


def dig(data, path: str):
    for part in [p for p in path.split(".") if p]:
        if isinstance(data, list) and part.isdigit():
            data = data[int(part)]
        elif isinstance(data, dict):
            data = data.get(part)
        else:
            return None
    return data


def cmd_json(args):
    blocked = blocked_domains()
    try:
        _, body, _ = fetch(args.url)
        data = json.loads(body.decode("utf-8", "replace"))
    except (FetchError, json.JSONDecodeError) as exc:
        print(f"FETCH FAILED: {exc}")
        return 3
    rows = dig(data, args.items_path) if args.items_path else data
    if not isinstance(rows, list):
        print("items path does not point to a list")
        return 3
    items = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = clean(str(dig(row, args.name_key) or ""))
        if not name:
            continue
        website = str(dig(row, args.website_key) or "") if args.website_key else ""
        if website and "://" not in website:
            website = "https://" + website
        if website and not is_candidate_website(website, blocked):
            website = ""
        profile = str(dig(row, args.profile_key) or "") if args.profile_key else ""
        items.append({"company": name, "website": website, "profile_url": profile, "source_url": args.url})
    items = dedupe_names(items)[: args.max_items]
    out = bot_path(args.out, WORK)
    write_jsonl(out, items)
    print(f"saved {len(items)} items to {rel(out)}")
    return 0


def best_website(final_url: str, body: bytes, company: str, blocked: set[str]) -> str:
    soup = soup_of(body)
    own = registrable_domain(final_url)
    key = name_key(company)
    scored = []
    for i, item in enumerate(links(soup, final_url)):
        u = item["url"]
        if registrable_domain(u) == own or not is_candidate_website(u, blocked):
            continue
        score = 0
        dom_key = registrable_domain(u).split(".")[0].replace("-", "")
        if key and (dom_key in key or key[:6] in dom_key):
            score += 3
        if WEBSITE_HINT.search(item["text"]) or WEBSITE_HINT.search(u):
            score += 2
        if urlparse(u).path in ("", "/"):
            score += 1
        scored.append((score, -i, u))
    if not scored:
        return ""
    scored.sort(reverse=True)
    return scored[0][2] if scored[0][0] > 0 else ""


def cmd_resolve(args):
    path = bot_path(args.file, WORK)
    items = read_jsonl(path)
    blocked = blocked_domains()
    done = failed = 0
    for it in items:
        if it.get("website") or not it.get("profile_url"):
            continue
        if done + failed >= args.max_items:
            break
        try:
            final, body, _ = fetch(it["profile_url"])
            site = best_website(final, body, it.get("company", ""), blocked)
        except FetchError as exc:
            site = ""
            print(f"  {it['company']}: {exc}")
        if site:
            it["website"] = site
            done += 1
        else:
            failed += 1
    # A website shared by several companies is the park's or directory's, not theirs.
    counts = {}
    for it in items:
        dom = registrable_domain(it.get("website", ""))
        if dom:
            counts[dom] = counts.get(dom, 0) + 1
    shared = {d for d, n in counts.items() if n >= 2}
    for it in items:
        if registrable_domain(it.get("website", "")) in shared:
            it["website"] = ""
    if shared:
        print(f"cleared websites shared by several companies: {', '.join(sorted(shared))}")
    write_jsonl(path, items)
    missing = sum(1 for it in items if not it.get("website"))
    print(f"resolved {done}, not found {failed}, still without website {missing} of {len(items)}")
    return 0


def dedupe_names(items: list[dict]) -> list[dict]:
    out, keys = [], set()
    for it in items:
        k = name_key(it["company"]) or it.get("website") or it.get("profile_url")
        if k in keys:
            continue
        keys.add(k)
        out.append(it)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("list")
    p.add_argument("url")
    p.add_argument("--link-match", required=True)
    p.add_argument("--exclude")
    p.add_argument("--selector")
    p.add_argument("--pages", type=int, default=1)
    p.add_argument("--page-param", default="page")
    p.add_argument("--page-template")
    p.add_argument("--max-items", type=int, default=300)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("json")
    p.add_argument("url")
    p.add_argument("--items-path", default="")
    p.add_argument("--name-key", required=True)
    p.add_argument("--website-key")
    p.add_argument("--profile-key")
    p.add_argument("--max-items", type=int, default=500)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_json)

    p = sub.add_parser("resolve")
    p.add_argument("--file", required=True)
    p.add_argument("--max-items", type=int, default=80)
    p.set_defaults(fn=cmd_resolve)

    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
