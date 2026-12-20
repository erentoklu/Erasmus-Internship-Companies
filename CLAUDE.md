# internErasmus

Static site (index.html, script.js, style.css) listing European companies for Erasmus+ internships.
The company data is not in the repo: script.js fetches it from a Google Apps Script web app
(`SHEET_URL`) that reads a Google Sheet. The owner edits the sheet by hand.

- `bot/` holds the weekly update bot: Claude Code subagents in `.claude/agents/`, helper scripts in
  `bot/scripts/`, settings in `bot/config.yaml`, data rules in `bot/DATA_RULES.md`, setup guide
  (Turkish) in `bot/README.md`. Workflow: `.github/workflows/internerasmus-bot.yml`.
- script.js builds the page with innerHTML: every sheet value in a template must go through
  `escapeHTML()`, and company links through `safeLink()` (http/https only). The bot still writes
  plain text only (`bot/scripts/validate.py`), as a second layer.
- index.html loads chart.js from jsDelivr at a pinned version with an SRI `integrity` hash; when
  updating, change the version and the hash together.
- The site files (index.html, script.js, style.css) use CRLF line endings; keep them.
- Tests: `python3 -m unittest discover -s bot/tests` (bot logic, plus site checks in `test_site.py`).
- The owner reads Turkish; write user-facing text (reports, docs) in Turkish, data rows in English.
