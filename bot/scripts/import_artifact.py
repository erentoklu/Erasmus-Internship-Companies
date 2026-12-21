#!/usr/bin/env python3
"""Bring the agents job's output into the publish job, keeping only known, well-formed files.

  import_artifact.py ARTIFACT_DIR

Copies the batch files, the fixes for existing companies, the agents' summary, transcript and run
figures into bot/work/, and the updated source list and backlog into bot/state/ after checking that
they parse.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import yaml

from common import STATE, WORK, write_jsonl

MAX_BYTES = 30_000_000
BACKLOG_KEYS = ("company", "website", "profile_url", "source_url", "country_hint", "added")
SOURCE_KEYS = ("url", "name", "country", "sector", "status", "added", "updated",
               "estimated_companies", "harvested", "notes")


def find_root(artifact: Path) -> Path:
    for cand in (artifact / "bot", artifact):
        if (cand / "work").is_dir() or (cand / "state").is_dir():
            return cand
    return artifact


def small_file(p: Path) -> bool:
    return p.is_file() and not p.is_symlink() and p.stat().st_size <= MAX_BYTES


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    root = find_root(Path(sys.argv[1]))
    work_in, state_in = root / "work", root / "state"
    copied = []

    for folder in ("enriched", "updates"):
        (WORK / folder).mkdir(parents=True, exist_ok=True)
        for p in sorted((work_in / folder).glob("*.json")) if (work_in / folder).is_dir() else []:
            if small_file(p) and p.name.replace("-", "").replace("_", "").replace(".json", "").isalnum():
                shutil.copyfile(p, WORK / folder / p.name)
                copied.append(f"{folder}/{p.name}")
    for name in ("fixed.json", "summary.md", "transcript.jsonl", "claude-stderr.log", "agents_meta.json",
                 "upkeep_misses.jsonl", "upkeep_summary.json"):
        p = work_in / name
        if small_file(p):
            shutil.copyfile(p, WORK / name)
            copied.append(name)

    src = state_in / "sources.yaml"
    if small_file(src):
        try:
            data = yaml.safe_load(src.read_text(encoding="utf-8")) or {}
            sources = [{k: s.get(k) for k in SOURCE_KEYS if k in s}
                       for s in data.get("sources", []) if isinstance(s, dict) and isinstance(s.get("url"), str)]
            body = yaml.safe_dump({"sources": sources}, allow_unicode=True, sort_keys=False, width=120)
            header = (STATE / "sources.yaml").read_text(encoding="utf-8").split("sources:")[0] if (STATE / "sources.yaml").exists() else ""
            (STATE / "sources.yaml").write_text(header + body, encoding="utf-8")
            copied.append(f"state/sources.yaml ({len(sources)} sources)")
        except yaml.YAMLError as exc:
            print(f"ignored sources.yaml from the agents job: {exc}")

    bl = state_in / "backlog.jsonl"
    if small_file(bl):
        rows = []
        for line in bl.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(r, dict) and isinstance(r.get("company"), str):
                rows.append({k: str(r.get(k) or "") for k in BACKLOG_KEYS})
        write_jsonl(STATE / "backlog.jsonl", rows)
        copied.append(f"state/backlog.jsonl ({len(rows)} companies)")

    print("imported: " + (", ".join(copied) if copied else "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
