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
- `bot/scripts/build_pages.py` (settings `bot/pages.yaml`) writes the static SEO pages in `internships/`,
  `sitemap.xml`, `robots.txt`, the links between the `internerasmus-pages` markers in index.html and the
  home page description between the `internerasmus-meta` markers (wording: `home_description` in
  `bot/pages.yaml`) from the live sheet. `.github/workflows/internerasmus-pages.yml` runs it after each
  bot run and commits the result. Never edit those generated files by hand; change the script or the
  settings.
- `google96b74d28b3bbc6f6.html` in the root verifies the site in Google Search Console, which checks it
  again from time to time: never delete, rename or edit it (`test_site.py` checks it).
- Netlify publishes every push to main; on the free credit plan each production deploy costs 15 of 300
  monthly credits, so avoid needless pushes to main. Bot bookkeeping commits use `[skip netlify]`.
- `bot/scripts/upkeep.py` fixes rows already on the site (directory-page links, empty contacts) before the
  agents run; leftovers go to the `fixer` agent and every fix passes `upkeep.py gate`. The Apps Script
  (`update_live`) writes compare-and-set only: a link only while the cell still holds the old link,
  contacts only into an empty cell, each change logged with its old value in "Bot Güncellemeler". Keep
  that rule; never overwrite a value the owner typed. `bot/tests/test_apps_script.py` runs the .gs in Node.
- The location filter in index.html must list exactly the `countries` of `bot/taxonomy.yaml` (tested).
- Tests: `python3 -m unittest discover -s bot/tests` (bot logic, plus site checks in `test_site.py`).
- The owner reads Turkish; write user-facing text (reports, docs) in Turkish, data rows in English.
