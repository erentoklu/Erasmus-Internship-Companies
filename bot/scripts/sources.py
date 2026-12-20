#!/usr/bin/env python3
"""Keep the list of directory pages (sources) the bot harvests companies from.

  sources.py list [--status todo]
  sources.py add --url URL --name NAME --country COUNTRY --sector SECTOR [--est N] [--notes TEXT]
  sources.py import bot/work/FILE.json   add every source in a JSON array (written by the scout)
  sources.py update --url URL --status todo|partial|done|failed [--harvested N] [--notes TEXT]

The list lives in bot/state/sources.yaml and is committed after every run.
"""
from __future__ import annotations

import argparse
import json
import sys

import yaml

from common import STATE, WORK, bot_path, die, load_yaml, registrable_domain, rel, today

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


def add_source(sources, url, name, country, sector, est=0, notes="") -> bool:
    """Append one source unless its URL is already listed. Prints what happened."""
    if find(sources, url):
        print(f"already listed: {url}")
        return False
    same_domain = [s for s in sources if registrable_domain(s["url"]) == registrable_domain(url)]
    sources.append({
        "url": norm_url(url),
        "name": name.strip(),
        "country": country.strip(),
        "sector": sector.strip(),
        "status": "todo",
        "added": today(),
        "estimated_companies": est,
        "harvested": 0,
        "notes": (notes or "").strip(),
    })
    note = f" (note: {len(same_domain)} other source(s) on the same site)" if same_domain else ""
    print(f"added: {name} {url}{note}")
    return True


def cmd_add(args):
    sources = load()
    if add_source(sources, args.url, args.name, args.country, args.sector, args.est, args.notes):
        save(sources)
    return 0


def cmd_import(args):
    """Add the sources from a JSON file under bot/work/.

    The scout writes the file with its Write tool, so names and notes never have to pass
    through a shell command line (where quotes or special characters get a command refused).
    """
    path = bot_path(args.file, must_be_under=WORK)
    try:
        items = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        die(f"cannot read {rel(path)}: {exc}")
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        die(f"{rel(path)}: expected a JSON array of sources")
    sources = load()
    added = 0
    for n, item in enumerate(items, 1):
        if not isinstance(item, dict):
            print(f"item {n}: not a JSON object, skipped")
            continue
        fields = {k: str(item.get(k) or "").strip() for k in ("url", "name", "country", "sector")}
        missing = [k for k, v in fields.items() if not v]
        if missing:
            print(f"item {n}: missing {', '.join(missing)}, skipped")
            continue
        try:
            est = int(item.get("est") or item.get("estimated_companies") or 0)
        except (TypeError, ValueError):
            est = 0
        if add_source(sources, fields["url"], fields["name"][:200], fields["country"], fields["sector"][:200],
                      est, str(item.get("notes") or "")[:500]):
            added += 1
    if added:
        save(sources)
    print(f"{added} new source(s) saved")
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
    p = sub.add_parser("import")
    p.add_argument("file")
    p.set_defaults(fn=cmd_import)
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
