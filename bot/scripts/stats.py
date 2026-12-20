#!/usr/bin/env python3
"""Facts about the live data, for the agents.

  stats.py coverage              companies per country (site filter countries first)
  stats.py categories            main categories in use, with counts
  stats.py subcategories CAT     sub-categories used under a main category
  stats.py lookup NAME_OR_URL    is this company or domain already on the site / seen by the bot?
"""
from __future__ import annotations

import argparse
import collections
import sys

from common import known_index, load_config, load_live, load_taxonomy, name_key, registrable_domain


def country_of(location: str, countries: list[str], aliases: dict) -> str | None:
    loc = (location or "").strip()
    if not loc:
        return None
    upper = loc.upper()
    for c in countries:
        if c.upper() in upper:
            return c
    for alias, target in aliases.items():
        if alias.upper() in upper:
            return target
    return None


def cmd_coverage(_args):
    tax = load_taxonomy()
    cfg = load_config()
    countries = tax["countries"]
    extra = tax.get("extra_countries", [])
    aliases = tax.get("country_aliases", {})
    counts = collections.Counter()
    other = collections.Counter()
    for r in load_live():
        c = country_of(str(r.get("location", "")), countries + extra, aliases)
        if c:
            counts[c] += 1
        else:
            tail = str(r.get("location", "")).split(",")[-1].strip() or "(empty)"
            other[tail] += 1
    excluded = set(cfg.get("excluded_countries") or [])
    print("Companies per site-filter country (lowest first):")
    for c in sorted(countries, key=lambda x: (counts[x], x)):
        flag = "  [excluded]" if c in excluded else ""
        print(f"  {counts[c]:5d}  {c}{flag}")
    print("Allowed but not in the site filter:")
    for c in extra:
        print(f"  {counts[c]:5d}  {c}")
    if other:
        print("Locations that match no country:", ", ".join(f"{k} ({v})" for k, v in other.most_common(12)))
    prio = cfg.get("target_countries_priority") or []
    if prio:
        print("Owner's priority countries:", ", ".join(prio))
    else:
        low = [c for c in sorted(countries, key=lambda x: (counts[x], x)) if c not in excluded][:10]
        print("Suggested focus (fewest companies):", ", ".join(low))


def cmd_categories(_args):
    tax = load_taxonomy()
    allowed = tax["categories"]
    counts = collections.Counter()
    for r in load_live():
        for c in str(r.get("category", "")).split(","):
            c = c.strip().upper()
            if c:
                counts[c] += 1
    print("Allowed main categories (count on the site):")
    for c in allowed:
        print(f"  {counts.get(c, 0):5d}  {c}")
    print(f"Use at most {tax.get('max_categories_per_company', 2)} per company, comma separated.")


def cmd_subcategories(args):
    want = args.category.strip().upper()
    sub1 = collections.Counter()
    sub2 = collections.Counter()
    for r in load_live():
        cats = [c.strip().upper() for c in str(r.get("category", "")).split(",")]
        if want not in cats:
            continue
        for s in str(r.get("subcategory", "")).split(","):
            if s.strip():
                sub1[s.strip().title()] += 1
        for s in str(r.get("subcategory2", "")).split(","):
            if s.strip():
                sub2[s.strip().title()] += 1
    print(f"subcategory values used under {want} (reuse these spellings when they fit):")
    print("  " + "; ".join(f"{k} ({v})" for k, v in sub1.most_common(args.top)))
    print(f"subcategory2 values used under {want}:")
    print("  " + "; ".join(f"{k} ({v})" for k, v in sub2.most_common(args.top)))


def cmd_lookup(args):
    idx = known_index(include_backlog=True)
    hits = []
    for q in args.query:
        key = name_key(q)
        dom = registrable_domain(q) if "." in q else ""
        if key and key in idx["names"]:
            hits.append(f"{q}: name already known ({idx['names'][key]})")
        elif dom and dom in idx["domains"]:
            hits.append(f"{q}: domain {dom} already known ({idx['domains'][dom]})")
        else:
            hits.append(f"{q}: new")
    print("\n".join(hits))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("coverage").set_defaults(fn=cmd_coverage)
    sub.add_parser("categories").set_defaults(fn=cmd_categories)
    p = sub.add_parser("subcategories")
    p.add_argument("category")
    p.add_argument("--top", type=int, default=40)
    p.set_defaults(fn=cmd_subcategories)
    p = sub.add_parser("lookup")
    p.add_argument("query", nargs="+")
    p.set_defaults(fn=cmd_lookup)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
