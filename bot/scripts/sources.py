#!/usr/bin/env python3
"""Keep the list of directory pages (sources) the bot harvests companies from.

  sources.py list [--status todo]
  sources.py add --url URL --name NAME --country COUNTRY --sector SECTOR [--est N] [--notes TEXT]
  sources.py update --url URL --status todo|partial|done|failed [--harvested N] [--notes TEXT]

The list lives in bot/state/sources.yaml and is committed after every run.
"""
from __future__ import annotations

import argparse
import sys

import yaml

from common import STATE, die, load_yaml, registrable_domain, today

PATH = STATE / "sources.yaml"
STATUSES = ("todo", "partial", "done", "failed")
HEADER = (
    "# Directory pages the bot harvests companies from. Managed by bot/scripts/sources.py.\n"
    "# status: todo (not started), partial (more pages left), done, failed (could not be read).\n"
)


def load() -> list[dict]:
    if not PATH.exists():
        return []
    return list(load_yaml(PATH).get("sources") or [])


def save(sources: list[dict]) -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump({"sources": sources}, allow_unicode=True, sort_keys=False, width=120)
    PATH.write_text(HEADER + body, encoding="utf-8")


def norm_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    return url.rstrip("/")


def find(sources, url):
    target = norm_url(url).lower().replace("://www.", "://")
    for s in sources:
        if norm_url(s["url"]).lower().replace("://www.", "://") == target:
            return s
    return None


def cmd_list(args):
    sources = load()
    rows = [s for s in sources if not args.status or s.get("status") == args.status]
    counts = {st: sum(1 for s in sources if s.get("status") == st) for st in STATUSES}
    print("sources: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    for s in rows:
        print(f"- [{s.get('status')}] {s.get('name')} | {s.get('country')} | {s.get('sector')} | "
              f"{s['url']} | harvested {s.get('harvested', 0)} | {s.get('notes', '')}")


def cmd_add(args):
    sources = load()
    if find(sources, args.url):
        print(f"already listed: {args.url}")
        return 0
    same_domain = [s for s in sources if registrable_domain(s["url"]) == registrable_domain(args.url)]
    sources.append({
        "url": norm_url(args.url),
        "name": args.name.strip(),
        "country": args.country.strip(),
        "sector": args.sector.strip(),
        "status": "todo",
        "added": today(),
        "estimated_companies": args.est,
        "harvested": 0,
        "notes": (args.notes or "").strip(),
    })
    save(sources)
    note = f" (note: {len(same_domain)} other source(s) on the same site)" if same_domain else ""
    print(f"added: {args.name} {args.url}{note}")
    return 0


def cmd_update(args):
    sources = load()
    s = find(sources, args.url)
    if not s:
        die(f"not in sources.yaml: {args.url}")
    s["status"] = args.status
    if args.harvested is not None:
        s["harvested"] = int(s.get("harvested") or 0) + args.harvested
    if args.notes:
        s["notes"] = args.notes.strip()
    s["updated"] = today()
    save(sources)
    print(f"updated: {s['name']} -> {args.status}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("--status", choices=STATUSES)
    p.set_defaults(fn=cmd_list)
    p = sub.add_parser("add")
    p.add_argument("--url", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--country", required=True)
    p.add_argument("--sector", required=True)
    p.add_argument("--est", type=int, default=0)
    p.add_argument("--notes")
    p.set_defaults(fn=cmd_add)
    p = sub.add_parser("update")
    p.add_argument("--url", required=True)
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--harvested", type=int)
    p.add_argument("--notes")
    p.set_defaults(fn=cmd_update)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
