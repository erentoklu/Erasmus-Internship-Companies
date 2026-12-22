#!/usr/bin/env python3
"""Summarise one agents run from its Claude Code transcript (bot/work/transcript.jsonl).

  agent_log.py STARTED FINISHED [EXIT]   (Unix times in seconds and Claude Code's exit code,
                                         taken by run_agents.sh)
  agent_log.py --outputs                 "limited=..." and "weekly=..." lines for $GITHUB_OUTPUT

Prints a short summary for the Actions log and writes bot/work/agents_meta.json for the
run report: result, turns, cost, minutes on the clock and the tool calls that were refused.
A refused call usually means a helper command was written in a form the permission rules
do not allow, so the report lists it. It also notes whether the Claude usage limit stopped
the run, so a collection (bot/next_run.sh) can wait for the limit to reset.
"""
from __future__ import annotations

import json
import re
import sys

from common import WORK

REFUSAL_WORDS = ("permission", "denied", "not allowed", "haven't granted", "requires approval")
# Messages of a run stopped by the plan's usage limit (or an API too busy to answer), such as
# "You've hit your 5-hour limit · resets 2:20pm (UTC)", "Weekly limit reached ∙ resets Dec 28"
# or "Claude AI usage limit reached|1766400000". Only looked at when the run did not end
# normally: a summary may well mention a "per-run limit".
LIMIT_RE = re.compile(r"limit reached|hit your\b[^\n.]{0,40}?\blimit|usage limit|limit\W{1,4}resets|rate.?limit|overloaded",
                      re.I)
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


def usage_limit(result: dict, stderr: str, exit_code: int = 0) -> tuple[bool, bool]:
    """(limited, weekly): whether the usage limit stopped the run, and whether it was the weekly one."""
    if exit_code == 0 and result.get("subtype") == "success" and not result.get("is_error"):
        return False, False
    text = " ".join([str(result.get("result") or ""), str(result.get("error") or ""), stderr[-4000:]])
    if not LIMIT_RE.search(text):
        return False, False
    return True, "weekly" in text.lower()


def outputs() -> int:
    try:
        meta = json.loads((WORK / "agents_meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {}
    print(f"limited={'true' if meta.get('limited') else 'false'}")
    print(f"weekly={'true' if meta.get('weekly_limit') else 'false'}")
    return 0


def log_safe(text: str) -> str:
    """Agent text for the Actions log; a line starting with '::' would be read as a workflow command."""
    return "\n".join(" " + line if line.lstrip().startswith("::") else line for line in text.splitlines())


def main():
    if sys.argv[1:] == ["--outputs"]:
        return outputs()
    try:
        started, finished = float(sys.argv[1]), float(sys.argv[2])
        exit_code = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    except (IndexError, ValueError):
        print(__doc__)
        return 2
    result, refused = read_transcript(WORK / "transcript.jsonl")
    result = result or {}
    try:
        stderr = (WORK / "claude-stderr.log").read_text(encoding="utf-8", errors="replace")
    except OSError:
        stderr = ""
    limited, weekly = usage_limit(result, stderr, exit_code)
    meta = {
        "status": result.get("subtype"),
        "is_error": result.get("is_error"),
        "turns": result.get("num_turns"),
        "cost_usd": result.get("total_cost_usd"),
        "minutes": round(max(finished - started, 0) / 60, 1),
        "refused": refused[:MAX_LISTED],
        "refused_total": len(refused),
        "limited": limited,
        "weekly_limit": weekly,
    }
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "agents_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    if not result:
        print("no result event in transcript")
    else:
        cost = meta["cost_usd"] if isinstance(meta["cost_usd"], (int, float)) else 0
        print(f"result: {meta['status']}, turns {meta['turns']}, cost ${cost:.2f}, {meta['minutes']} min")
    if limited:
        print(f"::warning::The Claude {'weekly ' if weekly else ''}usage limit stopped the agents.")
    if refused:
        print(f"::warning::{len(refused)} tool call(s) were refused by the permission rules; see the run report.")
        for r in refused[:MAX_LISTED]:
            print(log_safe(f"  - {r['tool']}: {r['call']}"))
    if result:
        print(log_safe(str(result.get("result") or "")[:1500]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
