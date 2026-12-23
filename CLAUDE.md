# internErasmus

Static site (index.html, script.js, style.css) listing European companies for Erasmus+ internships.
The company data is not in the repo: script.js fetches it from a Google Apps Script web app
(`SHEET_URL`) that reads a Google Sheet. The owner edits the sheet by hand.

- `bot/` holds the weekly update bot: Claude Code subagents in `.claude/agents/`, helper scripts in
  `bot/scripts/`, settings in `bot/config.yaml`, data rules in `bot/DATA_RULES.md`.
  Workflow: `.github/workflows/internerasmus-bot.yml`.
- Public texts stay short: README files, comments and pull request descriptions carry no setup steps, account
  details or run reports. `bot/README.md` is only an overview; the setup guide is kept outside the repository.
- script.js builds the page with innerHTML: every sheet value in a template must go through
  `escapeHTML()`, and company links through `safeLink()` (http/https only). The bot still writes
  plain text only (`bot/scripts/validate.py`), as a second layer.
- A sheet row is a company on the site only when its `tab` cell says `cold`. The header count, the lists, the
  filters and Analytics all use `listedCompanies()` in script.js, and `parse_company()` in build_pages.py
  follows the same rule. Never count with `jobsData.length`: it includes the sheet's blank and unfinished rows.
- index.html loads chart.js from jsDelivr at a pinned version with an SRI `integrity` hash; when
  updating, change the version, the hash and the address in `netlify.toml` together.
- The site files (index.html, script.js, style.css) use CRLF line endings; keep them.
- `bot/scripts/build_pages.py` (settings `bot/pages.yaml`) writes the static SEO pages in `internships/`,
  `sitemap.xml`, `robots.txt`, the links between the `internerasmus-pages` markers in index.html and the
  home page description between the `internerasmus-meta` markers (wording: `home_description` in
  `bot/pages.yaml`) and the country and field links between the `internerasmus-readme` markers in README.md
  from the live sheet. `.github/workflows/internerasmus-pages.yml` runs it after each
  bot run and commits the result. Never edit those generated files by hand; change the script or the
  settings.
- `share/` holds the pictures WhatsApp, LinkedIn and others show for a shared site link (`og:image`), one per
  round number of companies. `build_pages.py` uses the largest number that is still true, on the main page and
  every generated page. WhatsApp cuts a square from the middle, so keep the text inside the middle 630 pixels.
- `.github/images/` holds the README screenshot (`website.png`) and the picture GitHub shows for shared
  repository links (`social-preview.png`; GitHub uses it only after an upload in the repository settings).
- The same script writes the field and country settings of the main page's search filters (JSON between
  the `internerasmus-filters` markers in index.html, from `bot/pages.yaml` and `bot/taxonomy.yaml`).
  script.js finds a company's fields and countries with the same rules as `match_fields()` and
  `find_countries()` (the code between `// filter-logic:start` and `// filter-logic:end`; `test_pages.py`
  runs it in Node and compares it with Python). After changing fields or countries run
  `python3 bot/scripts/build_pages.py --filters-only`.
- The dates on the "Recently Added" cards: `build_pages.py` keeps the first day it saw each company in
  `bot/pages/added.jsonl` and copies the days between the `internerasmus-dates` markers in index.html.
  Companies 1 to 1783 were on the site before that and their day is not known: never make one up.
- `google96b74d28b3bbc6f6.html` in the root verifies the site in Google Search Console, which checks it
  again from time to time: never delete, rename or edit it (`test_site.py` checks it).
- Netlify publishes `_site/`, which `bot/scripts/build_site.py` makes on every deploy (`netlify.toml`): the web
  files in the root and the folders in `SITE_FOLDERS`, nothing else. A new folder for the site goes into that
  list. Links to scripts, styles and pictures get a version from the file's content there; write them without one.
- `netlify.toml` also sends the security headers. A new outside service (script, font, data address) or a
  changed inline script needs a change in its `Content-Security-Policy`, or browsers refuse it. Event handlers
  go through `addEventListener`, never through `onclick=` attributes.
- The number of deploys is limited, so avoid needless pushes to main. Netlify skips a push that changes only
  `bot/`, `.github/`, `.claude/` or `*.md` files. Bot bookkeeping commits use `[skip netlify]`.
- `bot/scripts/upkeep.py` fixes rows already on the site (directory-page links, empty contacts) before the
  agents run; leftovers go to the `fixer` agent and every fix passes `upkeep.py gate`. The fixes are written
  compare-and-set only: a link only while the cell still holds the old link, contacts only into an empty
  cell, each change logged with its old value in "Bot Güncellemeler". Two writers follow that rule:
  `bot/scripts/sheets_api.py` (Google service account, secrets `GOOGLE_SERVICE_ACCOUNT_JSON` and
  `SHEET_SPREADSHEET_URL`; it reads the cells again right before writing) and the Apps Script `update_live`.
  Keep the rule in both; never overwrite a value the owner typed. `bot/tests/test_apps_script.py` runs the
  .gs in Node; `bot/tests/test_sheets_api.py` runs sheets_api.py against a fake sheet.
- New companies go to the collection ("Bot İnceleme") first; with `publish_mode: live`, `publish.py append`
  then ticks `onay` for its own high/medium rows (service account) and the Apps Script `publish_approved`
  moves them to the site. Without the service account it uses `append_live` for those rows instead.
  Collection runs (`rounds` above 0, `BOT_COLLECT_ONLY=1`) never put anything on the site.
- Run workflow with `rounds` above 1 starts a collection: `bot/next_run.sh` (the `next` job) dispatches the next
  run, after the Claude usage limit resets if it stopped the agents (`agent_log.py` notes `limited`). Every run
  prints the companies the bot found as `excel-row` JSON lines (`bot/scripts/export_rows.py`) in the publish log.
  GitHub masks every line of the multi-line `GOOGLE_SERVICE_ACCOUNT_JSON` secret in that job, `{` and `}` included,
  so the lines read `excel-row ***"kind": ...***`: put the braces back before parsing them.
- `bot/requirements.txt` holds exact versions with hashes. Change `bot/requirements.in` and make it again with
  the command written there.
- Tests: `python3 -m unittest discover -s bot/tests` (bot logic, plus site checks in `test_site.py` and
  `test_netlify.py`).
- The owner reads Turkish: write run reports and messages to the owner in Turkish. README files and data rows
  are in English.
