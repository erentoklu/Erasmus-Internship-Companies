# internErasmus

Static site (index.html, script.js, style.css) listing European companies for Erasmus+ internships.
The company data is not in the repo: script.js fetches it from a Google Apps Script web app
(`SHEET_URL`) that reads a Google Sheet. The owner edits the sheet by hand.

- `bot/` holds the weekly update bot: Claude Code subagents in `.claude/agents/`, helper scripts in
  `bot/scripts/`, settings in `bot/config.yaml`, data rules in `bot/DATA_RULES.md`, setup guide
  (Turkish) in `bot/README.md`. Workflow: `.github/workflows/internerasmus-bot.yml`.
- script.js renders sheet values with innerHTML without escaping, so any data written to the sheet
  must be plain text. `bot/scripts/validate.py` enforces this.
- Tests: `python3 -m unittest discover -s bot/tests`.
- The owner reads Turkish; write user-facing text (reports, docs) in Turkish, data rows in English.
