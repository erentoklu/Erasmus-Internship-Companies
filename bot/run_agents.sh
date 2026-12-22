#!/usr/bin/env bash
# Runs the internErasmus agent network once with Claude Code in headless mode.
# Used by .github/workflows/internerasmus-bot.yml; you can also run it locally from the
# repository root after `python3 bot/scripts/fetch_live.py`.
#
# Safety: Claude may only run the helper scripts in bot/scripts, search and read the web,
# and write files under bot/work/. It never sees the Google Sheets token (that is used in a
# later job) and cannot read credentials, git config or files outside the repository.
set -euo pipefail
cd "$(dirname "$0")/.."

# GitHub passes unset secrets as empty strings. An empty ANTHROPIC_API_KEY would still
# take precedence over the subscription token, so drop empty values.
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then unset ANTHROPIC_API_KEY; fi
if [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then unset CLAUDE_CODE_OAUTH_TOKEN; fi
if [ -z "${ANTHROPIC_API_KEY:-}" ] && [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then
  echo "::error::Neither CLAUDE_CODE_OAUTH_TOKEN nor ANTHROPIC_API_KEY is set in the repository's Actions secrets."
  exit 1
fi

python3 bot/scripts/prepare_run.py
# shellcheck disable=SC1091
source bot/work/run.env

MODEL_ARGS=()
if [ -n "${BOT_MODEL:-}" ]; then
  MODEL_ARGS=(--model "$BOT_MODEL")
fi

ALLOWED=(
  "Agent" "Task"
  "Read(./**)" "Glob" "Grep"
  "WebSearch" "WebFetch"
  "Edit(./bot/work/**)"
)
# The helper scripts, by relative path and by absolute path: agents sometimes write the full path
# (/home/runner/work/.../bot/scripts/page.py), which is the same file.
for script in page harvest sources backlog stats validate upkeep; do
  ALLOWED+=("Bash(python3 bot/scripts/$script.py *)" "Bash(python3 $PWD/bot/scripts/$script.py *)")
done
DENIED=(
  "Read(./.git/**)" "Read(//proc/**)" "Read(//sys/**)" "Read(//etc/**)"
  "Read(~/.claude/**)" "Read(~/.claude.json)" "Read(~/.config/**)" "Read(~/.ssh/**)"
  "Bash(curl *)" "Bash(wget *)" "Bash(env *)" "Bash(printenv *)" "Bash(git *)"
)

# Remove credentials from the environment of every command Claude runs. On Linux this needs a
# working bubblewrap (the workflow installs it); without it the other limits above still apply.
# Credential scrubbing runs every command Claude starts in Claude Code's sandbox, which on
# Linux needs bubblewrap and socat. On GitHub Actions the agents never run without it: the
# Claude token would otherwise be visible to those commands. Locally, a missing sandbox only
# prints a warning (set CLAUDE_CODE_SUBPROCESS_ENV_SCRUB yourself to choose).
if [ -z "${CLAUDE_CODE_SUBPROCESS_ENV_SCRUB:-}" ]; then
  if command -v bwrap >/dev/null 2>&1 && command -v socat >/dev/null 2>&1 \
      && bwrap --dev-bind / / --unshare-pid true >/dev/null 2>&1; then
    export CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1
  elif [ "${GITHUB_ACTIONS:-}" = "true" ]; then
    echo "::error::The command sandbox is not usable (bubblewrap or socat missing, or bubblewrap blocked). Stopping so the Claude token is never exposed to commands."
    exit 1
  else
    echo "warning: the command sandbox is not usable here, so commands run without credential scrubbing." >&2
    export CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=0
  fi
fi
export DISABLE_AUTOUPDATER=1

# Upkeep of companies already on the site, without AI: the company's own website instead of a
# directory page, shared e-mail addresses for empty contacts. Links it cannot find go to the fixer
# agent through bot/work/fix-queue-N.jsonl. A failure here must not stop the search for new companies.
# During a collection (BOT_UPKEEP=0) the whole run goes to finding new companies.
if [ "${BOT_UPKEEP:-1}" = "0" ]; then
  echo "Upkeep of companies already on the site is off for this run (collection)."
else
  echo "Upkeep without AI started at $(date -u +%H:%M) UTC"
  python3 bot/scripts/upkeep.py auto || echo "::warning::upkeep.py auto failed; the agents run without it."
fi

echo "Starting agents at $(date -u +%H:%M) UTC"
started=$(date +%s)
set +e
claude -p \
  --agents bot/work/agents.json \
  --permission-mode dontAsk \
  --allowedTools "${ALLOWED[@]}" \
  --disallowedTools "${DENIED[@]}" \
  --max-turns "$BOT_MAX_TURNS" \
  --max-budget-usd "$BOT_MAX_BUDGET_USD" \
  --output-format stream-json --verbose \
  --no-session-persistence \
  "${MODEL_ARGS[@]}" \
  < bot/work/prompt.md > bot/work/transcript.jsonl 2> bot/work/claude-stderr.log
status=$?
set -e
finished=$(date +%s)
echo "Agents finished at $(date -u +%H:%M) UTC with exit code $status"

# Short log for the Actions page (result, cost, minutes, refused tool calls) and
# bot/work/agents_meta.json for the run report.
python3 bot/scripts/agent_log.py "$started" "$finished" "$status"

if [ "$status" -ne 0 ]; then
  tail -n 20 bot/work/claude-stderr.log || true
  if ! ls bot/work/enriched/*.json >/dev/null 2>&1; then
    echo "::error::Claude Code exited with $status and produced no rows."
    exit "$status"
  fi
  echo "::warning::Claude Code exited with $status; keeping the rows it produced."
fi
