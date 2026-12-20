#!/usr/bin/env python3
"""Download the live company list (the same JSON the website reads).

Writes bot/work/live.json. With --from-file, copies a local JSON file instead
(useful for tests or when the network is restricted).
"""
from __future__ import annotations

import argparse
import json
import sys
import time

import requests

from common import USER_AGENT, WORK, die, sheet_url, write_json


def fetch(url: str, attempts: int = 3) -> list:
    last = None
    for i in range(attempts):
        try:
            resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=90, allow_redirects=True)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, dict):
                for key in ("data", "rows", "items"):
                    if isinstance(data.get(key), list):
                        data = data[key]
                        break
            if not isinstance(data, list):
                raise ValueError("unexpected JSON shape")
            return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(5 * (i + 1))
    die(f"could not download live data: {last}")
    return []


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-file", help="use a local JSON file instead of the web app")
    args = ap.parse_args()

    if args.from_file:
        with open(args.from_file, encoding="utf-8") as fh:
            data = json.load(fh)
    else:
        data = fetch(sheet_url())

    rows = [r for r in data if isinstance(r, dict)]
    filled = [r for r in rows if str(r.get("company", "")).strip()]
    if len(filled) < 100:
        die(f"live data looks wrong: only {len(filled)} companies")
    write_json(WORK / "live.json", rows)
    ids = [int(r["id"]) for r in rows if str(r.get("id", "")).strip().isdigit()]
    print(f"live.json: {len(filled)} companies, max id {max(ids) if ids else '?'}")


if __name__ == "__main__":
    sys.exit(main())
