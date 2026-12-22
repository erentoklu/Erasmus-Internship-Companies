#!/usr/bin/env python3
"""Queue of companies that were found but not yet researched (bot/state/backlog.jsonl).

  backlog.py add --file bot/work/harvest/NAME.jsonl --country COUNTRY
      Adds harvested companies, skipping ones already on the site, already seen by
      the bot, or already in the queue.
  backlog.py add-one --company NAME --website URL --country COUNTRY [--source URL]
  backlog.py count
  backlog.py take N [--batches K]
      Picks N companies for this run and writes bot/work/queue-1.jsonl ... queue-K.jsonl:
      companies from sources in fields the site has plenty of (fewer_fields) last, then by
      focus country, companies from sources in the focus fields (target_fields_priority) first.
      The backlog itself is only trimmed at the end of the run (finalize.py).
"""
from __future__ import annotations

import argparse
import collections
import math
import re
import sys

from common import (STATE, WORK, blocked_domains, bot_path, host_of, is_blocked_link, known_index,
                    load_config, load_yaml, name_key, read_jsonl, registrable_domain, today, write_jsonl,
                    append_jsonl)
from stats import focus_countries

PATH = STATE / "backlog.jsonl"

# Words that show a source's sector belongs to one of the site's fields (bot/taxonomy.yaml
# categories). Fields not listed here are matched by the first word of their name.
FIELD_WORDS = {
    "SOFTWARE": ("software", "it", "saas", "cybersecurity", "cloud"),
    "ARCHITECTURE": ("architecture", "architects", "architect", "urbanism", "interior"),
    "DESIGN": ("design",),
    "CREATIVE": ("creative", "games", "game", "animation", "music"),
    "MEDIA": ("media", "film", "films", "video", "audiovisual", "broadcast", "tv"),
    "ART GALLERY": ("art", "arts", "gallery", "galleries"),
    "ART PUBLISHING": ("publishing",),
    "PHOTOGRAPHY GALLERY": ("photography", "photo"),
    "PHOTOGRAPHY ORGANIZATION": ("photography", "photo"),
}


def field_words(fields) -> set[str]:
    out = set()
    for f in fields or []:
        name = str(f).strip().upper()
        if name:
            out |= set(FIELD_WORDS.get(name, (name.split()[0].lower(),)))
    return out


def source_sectors() -> list[tuple[str, str, str]]:
    """(host, url, sector) of every source in bot/state/sources.yaml."""
    path = STATE / "sources.yaml"
    data = load_yaml(path) if path.exists() else {}
    return [(host_of(s.get("url", "")), str(s.get("url", "")), str(s.get("sector", "") or ""))
            for s in (data or {}).get("sources", []) or [] if isinstance(s, dict)]


def sector_of(source_url: str, sources) -> str:
    """The sector of the source a company came from (the longest source URL it starts with,
    else the first source on the same host)."""
    host = host_of(source_url or "")
    same = [(url, sector) for h, url, sector in sources if h and h == host]
    prefix = [(url, sector) for url, sector in same if (source_url or "").startswith(url)]
    if prefix:
        return max(prefix, key=lambda x: len(x[0]))[1]
    return same[0][1] if same else ""


def field_rank(sector: str, wanted: set, fewer: set) -> int:
    """0: the source lists companies in a focus field; 2: only in fields the site has plenty of; 1: other."""
    words = set(re.findall(r"[a-z]+", (sector or "").lower()))
    if words & wanted:
        return 0
    if words & fewer:
        return 2
    return 1


def duplicate_reason(item: dict, idx: dict) -> str:
    key = name_key(item.get("company", ""))
    if key and key in idx["names"]:
        return f"name known ({idx['names'][key]})"
    dom = registrable_domain(item.get("website", ""))
    if dom and dom in idx["domains"]:
        return f"domain {dom} known ({idx['domains'][dom]})"
    return ""


def add_items(items: list[dict], country: str, source: str | None) -> int:
    idx = known_index(include_backlog=True)
    blocked = blocked_domains()
    added, dupes, no_site = [], [], 0
    for it in items:
        company = str(it.get("company", "")).strip()
        if not company:
            continue
        website = str(it.get("website", "")).strip()
        if website and is_blocked_link(website, blocked):
            website = ""
        row = {
            "company": company,
            "website": website,
            "profile_url": str(it.get("profile_url", "")).strip(),
            "source_url": str(it.get("source_url") or source or "").strip(),
            "country_hint": country,
            "added": today(),
        }
        reason = duplicate_reason(row, idx)
        if reason:
            dupes.append(f"{company}: {reason}")
            continue
        key = name_key(company)
        idx["names"][key] = "backlog"
        dom = registrable_domain(website)
        if dom:
            idx["domains"][dom] = "backlog"
        if not website:
            no_site += 1
        added.append(row)
    append_jsonl(PATH, added)
    print(f"added {len(added)} to backlog ({no_site} without website yet), skipped {len(dupes)} duplicates")
    for d in dupes[:20]:
        print(f"  skip {d}")
    if len(dupes) > 20:
        print(f"  ... {len(dupes) - 20} more duplicates")
    return len(added)


def cmd_add(args):
    items = read_jsonl(bot_path(args.file, WORK))
    add_items(items, args.country, None)
    return 0


def cmd_add_one(args):
    add_items([{"company": args.company, "website": args.website, "source_url": args.source or ""}], args.country, args.source)
    return 0


def cmd_count(_args):
    rows = read_jsonl(PATH)
    by_country = collections.Counter(r.get("country_hint") or "?" for r in rows)
    with_site = sum(1 for r in rows if r.get("website"))
    print(f"backlog: {len(rows)} companies ({with_site} with website)")
    if by_country:
        print("  " + ", ".join(f"{k} {v}" for k, v in by_country.most_common()))
    return 0


def cmd_take(args):
    cfg = load_config()
    rows = read_jsonl(PATH)
    idx = known_index(include_backlog=False)
    prio = [c.lower() for c in (cfg.get("target_countries_priority") or [])]
    focus = [c.lower() for c in focus_countries(cfg)]
    excluded = {c.lower() for c in (cfg.get("excluded_countries") or [])}
    fresh = []
    for r in rows:
        if (r.get("country_hint") or "").lower() in excluded:
            continue
        if duplicate_reason(r, idx):
            continue
        fresh.append(r)

    wanted = field_words(cfg.get("target_fields_priority"))
    fewer = field_words(cfg.get("fewer_fields")) - wanted
    sources = source_sectors()

    def rank(r):
        country = (r.get("country_hint") or "").lower()
        field = field_rank(sector_of(r.get("source_url", ""), sources), wanted, fewer)
        return (1 if field == 2 else 0, 0 if country in focus else 1 if country in prio else 2, field,
                0 if r.get("website") else 1, r.get("added", ""))

    fresh.sort(key=rank)
    chosen = fresh[: args.n]
    for old in WORK.glob("queue-*.jsonl"):
        old.unlink()
    if not chosen:
        print("backlog is empty: harvest a source first")
        return 0
    size = cfg.get("enricher_batch_size", 8)
    batches = args.batches or max(1, math.ceil(len(chosen) / size))
    per = math.ceil(len(chosen) / batches)
    paths = []
    for i in range(batches):
        part = chosen[i * per:(i + 1) * per]
        if not part:
            continue
        p = WORK / f"queue-{i + 1}.jsonl"
        write_jsonl(p, part)
        paths.append(p)
    print(f"took {len(chosen)} companies in {len(paths)} batches:")
    for p in paths:
        print(f"  bot/work/{p.name}  ->  write results to bot/work/enriched/{p.stem.replace('queue', 'batch')}.json")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--file", required=True)
    p.add_argument("--country", required=True)
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("add-one")
    p.add_argument("--company", required=True)
    p.add_argument("--website", default="")
    p.add_argument("--country", required=True)
    p.add_argument("--source")
    p.set_defaults(fn=cmd_add_one)
    sub.add_parser("count").set_defaults(fn=cmd_count)
    p = sub.add_parser("take")
    p.add_argument("n", type=int)
    p.add_argument("--batches", type=int)
    p.set_defaults(fn=cmd_take)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
