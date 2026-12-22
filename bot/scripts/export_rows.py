#!/usr/bin/env python3
"""Print the companies the bot has found, one JSON line each, for the owner's Excel file.

  export_rows.py

Every line starts with "excel-row " and holds one company:
  kind "new":  written to the collection ("Bot İnceleme") in this run; mode "live" if it also
               went to the site, "review" if it waits in the collection
  kind "site": put on the site by an earlier run (status live in bot/state/seen.jsonl),
               with its current values from the live list (bot/work/live.json)
The lines only go to the Actions log; nothing is written. A dry run prints nothing.
"""
from __future__ import annotations

import json
import sys

from common import STATE, WORK, load_live, name_key, read_jsonl, run_id, today

PREFIX = "excel-row "
FIELDS = ["company", "location", "category", "subcategory", "subcategory2", "description", "requirements",
          "contacts", "link", "careers_url", "source_url", "confidence"]


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def rows() -> list[dict]:
    publish = load_json(WORK / "publish_result.json")
    if not isinstance(publish, dict) or publish.get("dry_run"):
        return []
    out = []
    added = {name_key(n) for n in publish.get("added", [])} if publish.get("ok") else set()
    on_site = {name_key(n) for n in publish.get("published") or []}
    for v in read_jsonl(WORK / "validated.jsonl"):
        key = name_key(v.get("company", ""))
        if key in added:
            mode = ("live" if key in on_site else "review") if "published" in publish else publish.get("mode", "")
            out.append({"kind": "new", "mode": mode, "run_id": run_id(), "date": today(),
                        **{k: str(v.get(k, "") or "") for k in FIELDS}})
    earlier = {}
    for s in read_jsonl(STATE / "seen.jsonl"):
        if s.get("status") in ("live", "published"):
            earlier.setdefault(name_key(s.get("company", "")), s)
    for r in load_live():
        s = earlier.get(name_key(str(r.get("company", ""))))
        if s:
            out.append({"kind": "site", "mode": "live", "run_id": str(s.get("run_id", "")),
                        "date": str(s.get("date", "")), "site_id": str(r.get("id", "")),
                        **{k: str(r.get(k, "") or "") for k in FIELDS if k in r}})
    return out


def main():
    found = rows()
    if not found:
        print("No companies to list (dry run, or nothing written yet).")
        return 0
    new = sum(1 for r in found if r["kind"] == "new")
    print(f"::group::{len(found)} companies for the owner's Excel file ({new} new in this run)")
    for r in found:
        print(PREFIX + json.dumps(r, ensure_ascii=False))
    print("::endgroup::")
    return 0


if __name__ == "__main__":
    sys.exit(main())
