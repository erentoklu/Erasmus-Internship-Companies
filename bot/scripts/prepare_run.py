#!/usr/bin/env python3
"""Prepare a headless Claude Code run.

Writes, under bot/work/:
- agents.json  the subagents from .claude/agents/*.md, in the format `claude --agents` takes
               (passing them on the command line makes them load in -p runs, and lets
               bot/config.yaml choose a model per agent)
- prompt.md    bot/prompts/weekly-update.md with this run's settings filled in
- run.env      settings for bot/run_agents.sh (budget, turn limit)
"""
from __future__ import annotations

import json
import re
import shlex
import sys

import yaml

from common import BOT, ROOT, WORK, load_config, max_new, today
from stats import focus_field, focus_parts


def parse_agent(path):
    raw = path.read_text(encoding="utf-8")
    if not raw.startswith("---"):
        raise ValueError(f"{path.name}: missing frontmatter")
    _, front, body = raw.split("---", 2)
    return yaml.safe_load(front) or {}, body.strip()


def build_agents(cfg: dict) -> dict:
    models = cfg.get("models") or {}
    agents = {}
    for path in sorted((ROOT / ".claude" / "agents").glob("*.md")):
        meta, body = parse_agent(path)
        name = meta.pop("name", path.stem)
        entry = {"description": meta.pop("description"), "prompt": body}
        tools = meta.pop("tools", None)
        if tools:
            entry["tools"] = [t.strip() for t in tools.split(",")] if isinstance(tools, str) else list(tools)
        model = str(models.get(name) or meta.pop("model", None) or "inherit").strip()
        meta.pop("model", None)
        if model != "inherit":
            entry["model"] = model
        entry.update(meta)
        entry["permissionMode"] = "dontAsk"
        agents[name] = entry
    return agents


def render_prompt(cfg: dict) -> str:
    mode = cfg.get("publish_mode", "review")
    top, low = focus_parts(cfg)
    values = {
        "TODAY": today(),
        "MAX_NEW": str(max_new(cfg)),
        "MODE_TEXT": "to a review sheet the owner approves" if mode == "review" else "straight to the live site",
        "BATCH_SIZE": str(cfg.get("enricher_batch_size", 8)),
        "PARALLEL": str(cfg.get("parallel_enrichers", 4)),
        "MAX_SOURCES": str(cfg.get("max_sources_per_run", 2)),
        "MIN_SOURCES": str(cfg.get("min_new_sources_in_queue", 3)),
        "FOCUS": ", ".join(top + low) or "none set (choose by coverage)",
        "LOW_FOCUS": ", ".join(low) or "none",
        "PRIORITY": ", ".join(cfg.get("target_countries_priority") or []) or "none (choose by coverage)",
        "EXCLUDED": ", ".join(cfg.get("excluded_countries") or []) or "none",
        "FIELDS": ", ".join(cfg.get("target_fields_priority") or []) or "none set (any field)",
        "FEWER_FIELDS": ", ".join(cfg.get("fewer_fields") or []) or "none",
        "FOCUS_FIELD": focus_field(cfg) or "none",
    }
    text = (BOT / "prompts" / "weekly-update.md").read_text(encoding="utf-8")
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), m.group(0)), text)
    missing = re.findall(r"\{\{(\w+)\}\}", text)
    if missing:
        raise ValueError(f"unknown placeholders in prompt: {missing}")
    return text


def main():
    cfg = load_config()
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "enriched").mkdir(exist_ok=True)
    (WORK / "harvest").mkdir(exist_ok=True)
    agents = build_agents(cfg)
    (WORK / "agents.json").write_text(json.dumps(agents, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "prompt.md").write_text(render_prompt(cfg), encoding="utf-8")
    budget = float(cfg.get("max_budget_usd") or 10)
    turns = int(cfg.get("max_turns") or 400)
    with open(WORK / "run.env", "w", encoding="utf-8") as fh:
        fh.write(f"BOT_MAX_BUDGET_USD={shlex.quote(str(budget))}\n")
        fh.write(f"BOT_MAX_TURNS={shlex.quote(str(turns))}\n")
    print(f"prepared run: {len(agents)} agents ({', '.join(agents)}), max_new {max_new(cfg)}, "
          f"budget ${budget}, max turns {turns}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
