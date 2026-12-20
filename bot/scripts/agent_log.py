#!/usr/bin/env python3
"""Summarise one agents run from its Claude Code transcript (bot/work/transcript.jsonl).

  agent_log.py STARTED FINISHED     (Unix times in seconds, taken by run_agents.sh)

Prints a short summary for the Actions log and writes bot/work/agents_meta.json for the
run report: result, turns, cost, minutes on the clock and the tool calls that were refused.
A refused call usually means a helper command was written in a form the permission rules
do not allow, so the report lists it.
"""
from __future__ import annotations

import json
import sys

from common import WORK

REFUSAL_WORDS = ("permission", "denied", "not allowed", "haven't granted", "requires approval")
MAX_LISTED = 20


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(str(b.get("text") or "") for b in content if isinstance(b, dict))
    return ""


def describe(args) -> str:
    """One line saying what a tool call tried to do (the command, URL or file)."""
    if not isinstance(args, dict):
        args = {}
    value = (args.get("command") or args.get("url") or args.get("file_path") or args.get("pattern")
             or json.dumps(args, ensure_ascii=False))
    return " ".join(str(value).split())[:300]


def read_transcript(path):
    """The final result event and the refused tool calls of the main agent and the subagents."""
    result, calls, refused, seen = None, {}, [], set()
    if not path.exists():
        return result, refused
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(ev, dict):
                continue
            if ev.get("type") == "result":
                result = ev
                continue
            msg = ev.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    calls[block.get("id")] = (str(block.get("name") or "?"), block.get("input"))
                elif block.get("type") == "tool_result" and block.get("is_error"):
                    text = _text(block.get("content")).lower()
                    if any(word in text for word in REFUSAL_WORDS) and block.get("tool_use_id") not in seen:
                        seen.add(block.get("tool_use_id"))
                        tool, args = calls.get(block.get("tool_use_id"), ("?", None))
                        refused.append({"tool": tool, "call": describe(args)})
    for d in (result or {}).get("permission_denials") or []:
        if isinstance(d, dict) and d.get("tool_use_id") not in seen:
            seen.add(d.get("tool_use_id"))
            refused.append({"tool": str(d.get("tool_name") or "?"), "call": describe(d.get("tool_input"))})
    return result, refused


def log_safe(text: str) -> str:
    """Agent text for the Actions log; a line starting with '::' would be read as a workflow command."""
    return "\n".join(" " + line if line.lstrip().startswith("::") else line for line in text.splitlines())


def main():
    try:
        started, finished = float(sys.argv[1]), float(sys.argv[2])
    except (IndexError, ValueError):
        print(__doc__)
        return 2
    result, refused = read_transcript(WORK / "transcript.jsonl")
    result = result or {}
    meta = {
        "status": result.get("subtype"),
        "is_error": result.get("is_error"),
        "turns": result.get("num_turns"),
        "cost_usd": result.get("total_cost_usd"),
        "minutes": round(max(finished - started, 0) / 60, 1),
        "refused": refused[:MAX_LISTED],
        "refused_total": len(refused),
    }
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "agents_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if not result:
        print("no result event in transcript")
    else:
        cost = meta["cost_usd"] if isinstance(meta["cost_usd"], (int, float)) else 0
        print(f"result: {meta['status']}, turns {meta['turns']}, cost ${cost:.2f}, {meta['minutes']} min")
    if refused:
        print(f"::warning::{len(refused)} tool call(s) were refused by the permission rules; see the run report.")
        for r in refused[:MAX_LISTED]:
            print(log_safe(f"  - {r['tool']}: {r['call']}"))
    if result:
        print(log_safe(str(result.get("result") or "")[:1500]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
