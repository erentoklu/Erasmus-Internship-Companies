#!/usr/bin/env python3
"""Queue of companies that were found but not yet researched (bot/state/backlog.jsonl).

  backlog.py add --file bot/work/harvest/NAME.jsonl --country COUNTRY
      Adds harvested companies, skipping ones already on the site, already seen by
      the bot, or already in the queue.
  backlog.py add-one --company NAME --website URL --country COUNTRY [--source URL]
  backlog.py count
  backlog.py take N [--batches K]
      Picks N companies for this run and writes bot/work/queue-1.jsonl ... queue-K.jsonl.
      The backlog itself is only trimmed at the end of the run (finalize.py).
"""
from __future__ import annotations

import argparse
import collections
import math
import sys

from common import (STATE, WORK, blocked_domains, bot_path, is_blocked_link, known_index,
                    load_config, name_key, read_jsonl, registrable_domain, today, write_jsonl,
                    append_jsonl)
from stats import focus_countries

PATH = STATE / "backlog.jsonl"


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

    def rank(r):
        country = (r.get("country_hint") or "").lower()
        return (0 if country in focus else 1 if country in prio else 2, 0 if r.get("website") else 1, r.get("added", ""))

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
