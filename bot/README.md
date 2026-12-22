# Update pipeline

Keeps the company list on [internerasmus.com](https://internerasmus.com/) up to date. A weekly GitHub Actions workflow finds new companies, checks each one on its official website, validates the rows and publishes them. A second workflow then rebuilds the country and field pages.

| Path | Purpose |
|---|---|
| `scripts/` | Collecting, validating and publishing rows; building the pages |
| `prompts/` | Instructions for the research agents |
| `config.yaml`, `pages.yaml`, `taxonomy.yaml` | Settings |
| `DATA_RULES.md` | Rules every company row follows |
| `state/` | Companies and sources already processed |
| `tests/` | `python3 -m unittest discover -s bot/tests` |
