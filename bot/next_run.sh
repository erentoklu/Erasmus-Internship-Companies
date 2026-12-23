#!/usr/bin/env bash
# Starts the next run of a collection: "Kaç çalışma" above 1 in Run workflow. It is the last job
# of every run of a collection.
#
# - The agents finished normally: the next run starts at once.
# - The Claude usage limit stopped them: wait, check about once an hour with one tiny request
#   whether the limit has reset, then start the next run. When the limit message says "weekly",
#   or the limit has not reset after about five and a half hours, the collection ends here. With
#   collection_stop_at_limit: true in bot/config.yaml it ends at the first limit instead.
# - Anything else went wrong: the collection ends, so a fault does not repeat all day.
#
# The next run goes to main once main has this feature (the pull request was merged), otherwise
# to the branch this run came from (REF), so a collection can start before the merge.
#
# Environment: REPO, REF, ROUNDS (runs left, this one included), MAX_NEW, AGENTS_RESULT and
# PUBLISH_RESULT (job results), LIMITED and WEEKLY (true/false), GH_TOKEN, and
# CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY for the check. WAIT_SECONDS and CHECKS are for tests.
set -euo pipefail

# The owner's setting, read from main each time (this checkout as a fallback), so changing it on
# main also ends a collection that is waiting for the limit to reset.
stop_at_limit() {
  local cfg
  cfg=$(gh api "repos/$REPO/contents/bot/config.yaml?ref=main" -H "Accept: application/vnd.github.raw" 2>/dev/null) \
    || cfg=$(cat bot/config.yaml 2>/dev/null) || cfg=""
  printf '%s\n' "$cfg" | grep -Eq '^collection_stop_at_limit:[[:space:]]*true([[:space:]]|#|$)'
}

ends_at_limit() {
  echo "::notice::The Claude usage limit stopped the agents and the settings end a collection at the limit (collection_stop_at_limit), so it ends here."
  exit 0
}

left=$(( ${ROUNDS:-0} - 1 ))
if [ "$left" -lt 1 ]; then
  echo "This was the last run of the collection."
  exit 0
fi

if [ "${WEEKLY:-false}" = "true" ]; then
  echo "::notice::The weekly Claude usage limit is reached, so the collection ends here."
  exit 0
fi

if [ "${LIMITED:-false}" = "true" ]; then
  if stop_at_limit; then
    ends_at_limit
  fi
  if ! command -v claude >/dev/null 2>&1; then
    curl -fsSL https://claude.ai/install.sh | bash >/dev/null
    export PATH="$HOME/.local/bin:$PATH"
  fi
  checks=${CHECKS:-6}
  reset=false
  for i in $(seq 1 "$checks"); do
    echo "The Claude usage limit stopped the agents. Check $i of $checks after a wait..."
    sleep "${WAIT_SECONDS:-3300}"
    if stop_at_limit; then
      ends_at_limit
    fi
    probe=0
    out=$(timeout 180 claude -p "Reply with the single word OK." --max-turns 1 --output-format json 2>/tmp/probe-err.log) || probe=$?
    if [ "$probe" -eq 0 ] && printf '%s' "$out" | python3 -c 'import json, sys; d = json.loads(sys.stdin.read()); sys.exit(1 if d.get("is_error") else 0)' 2>/dev/null; then
      reset=true
      break
    fi
    if printf '%s\n' "$out" | cat - /tmp/probe-err.log 2>/dev/null | grep -qi "weekly"; then
      echo "::notice::The weekly Claude usage limit is reached, so the collection ends here."
      exit 0
    fi
  done
  if [ "$reset" != true ]; then
    echo "::notice::The Claude usage limit has not reset after $checks checks (probably the weekly limit), so the collection ends here."
    exit 0
  fi
  echo "The usage limit has reset."
elif [ "${AGENTS_RESULT:-}" != "success" ] || [ "${PUBLISH_RESULT:-}" != "success" ]; then
  echo "::warning::This run did not finish normally (agents: ${AGENTS_RESULT:-?}, publish: ${PUBLISH_RESULT:-?}), so the collection stops here. Start it again from Run workflow once the cause is fixed."
  exit 0
fi

ref=main
if [ "${REF:-main}" != "main" ] && ! gh api "repos/$REPO/contents/.github/workflows/internerasmus-bot.yml?ref=main" \
    -H "Accept: application/vnd.github.raw" 2>/dev/null | grep -q "rounds:"; then
  ref=$REF
fi
gh api -X POST "repos/$REPO/actions/workflows/internerasmus-bot.yml/dispatches" \
  -f "ref=$ref" -f "inputs[rounds]=$left" -f "inputs[max_new]=${MAX_NEW:-}" -f "inputs[dry_run]=false" >/dev/null
echo "Started the next run of the collection on $ref ($left runs left)."
