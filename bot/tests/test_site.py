"""Safety checks for the website files (index.html, script.js). No network.

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import json
import os
import re
import shutil
import struct
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT_JS = ROOT / "script.js"
INDEX_HTML = ROOT / "index.html"


class _ScriptTags(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict[str, str | None]] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.scripts.append(dict(attrs))


class TestExternalScripts(unittest.TestCase):
    def test_cdn_scripts_are_pinned_and_verified(self):
        """A CDN script must name an exact version and carry an SRI hash, so a changed file is refused."""
        parser = _ScriptTags()
        parser.feed(INDEX_HTML.read_text(encoding="utf-8"))
        external = [s for s in parser.scripts if re.match(r"https?://", s.get("src") or "")]
        self.assertTrue(external, "index.html is expected to load chart.js from a CDN")
        for attrs in external:
            with self.subTest(src=attrs["src"]):
                self.assertRegex(attrs["src"], r"@\d+\.\d+\.\d+/", "pin an exact version in the URL")
                self.assertRegex(attrs.get("integrity") or "", r"^sha(256|384|512)-[A-Za-z0-9+/]+={0,2}$")
                self.assertEqual(attrs.get("crossorigin"), "anonymous")


class TestShareImages(unittest.TestCase):
    """The pictures for link previews. WhatsApp ignores a picture above 600 KB."""

    def test_pictures_match_the_tags(self):
        pictures = sorted((ROOT / "share").glob("*.png"))
        self.assertTrue(pictures)
        for path in pictures:
            with self.subTest(path=path.name):
                data = path.read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", data[16:24]), (1200, 630))
                self.assertLess(len(data), 300_000)

    def test_every_page_has_a_picture_that_exists(self):
        site = "https://internerasmus.com/"
        for path in (INDEX_HTML, *(ROOT / "internships").rglob("index.html")):
            with self.subTest(path=str(path.relative_to(ROOT))):
                urls = re.findall(r'<meta property="og:image" content="([^"]*)">', path.read_text(encoding="utf-8"))
                self.assertEqual(len(urls), 1)
                self.assertTrue(urls[0].startswith(site), urls[0])
                self.assertTrue((ROOT / urls[0][len(site):]).is_file(), urls[0])


class TestTemplates(unittest.TestCase):
    def test_sheet_values_are_escaped_in_templates(self):
        """Every sheet value printed into an HTML template goes through escapeHTML()."""
        raw = []
        for number, line in enumerate(SCRIPT_JS.read_text(encoding="utf-8").splitlines(), 1):
            if re.match(r"\s*(standard|casual|technical|enthusiastic):", line):
                continue  # mail texts: printed with escapeHTML(templates.standard) or innerText
            pattern = r"\$\{\s*(job\.\w+|sub|cat|subCategoriesText|templates\.\w+)\s*(\}|\|\|)"
            if re.search(pattern, line):
                raw.append(f"script.js:{number}: {line.strip()[:120]}")
        self.assertFalse(raw, "wrap these values in escapeHTML(...):\n" + "\n".join(raw))

    def test_website_link_uses_safe_link(self):
        source = SCRIPT_JS.read_text(encoding="utf-8")
        self.assertFalse('href="${job.link}"' in source, "the website link must go through safeLink()")
        self.assertTrue("safeLink(job.link)" in source, "the website link must go through safeLink()")


def _helper_functions() -> str:
    source = SCRIPT_JS.read_text(encoding="utf-8")
    parts = []
    for name in ("escapeHTML", "safeLink"):
        match = re.search(rf"^function {name}\(value\) \{{.*?^\}}", source, re.S | re.M)
        if not match:
            raise AssertionError(f"function {name} not found in script.js")
        parts.append(match.group(0))
    return "\n".join(parts)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestHelpers(unittest.TestCase):
    ESCAPE = {
        '<img src=x onerror="alert(1)">': "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;",
        "R&D 'Lab'": "R&amp;D &#39;Lab&#39;",
        "Plain text, 2026": "Plain text, 2026",
    }
    LINKS = {
        "https://example.com/jobs?x=1": "https://example.com/jobs?x=1",
        "  HTTP://Example.com  ": "HTTP://Example.com",
        "www.example.com": "https://www.example.com",
        "example.co.uk/careers": "https://example.co.uk/careers",
        "javascript:alert(1)": "",
        "JavaScript:alert(1)": "",
        "data:text/html,<script>alert(1)</script>": "",
        '" onmouseover="alert(1)': "",
        "[Link Not Found]": "",
        "-": "",
        "": "",
    }

    def run_helpers(self, payload: dict) -> dict:
        code = _helper_functions() + """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify({
  escape: input.escape.map(escapeHTML),
  link: input.link.map(safeLink),
}));
"""
        result = subprocess.run(["node", "-e", code], input=json.dumps(payload), capture_output=True,
                                text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_escape_html_and_safe_link(self):
        escape_in = list(self.ESCAPE) + [None, 42]
        link_in = list(self.LINKS) + [None]
        out = self.run_helpers({"escape": escape_in, "link": link_in})
        self.assertEqual(out["escape"], list(self.ESCAPE.values()) + ["", "42"])
        self.assertEqual(out["link"], list(self.LINKS.values()) + [""])


class _Visit(unittest.TestCase):
    """One visit to the main page: script.js runs in Node (site_harness.js) on a made-up sheet."""

    @staticmethod
    def sheet(companies: int, tab: str = "cold") -> list[dict]:
        rows = [{"id": i, "company": f"Company {i}", "location": "Berlin, Germany", "category": "SOFTWARE",
                 "tab": tab, "link": "https://example.com"} for i in range(1, companies + 1)]
        # rows the owner has not finished: a note with a link, a company without its tab, blank rows
        rows.append({"id": companies + 1, "company": "Look at this one", "tab": "", "link": "https://example.com"})
        rows.append({"id": companies + 2, "company": "Half Done", "location": "Berlin, Germany", "tab": ""})
        rows += [{"id": companies + 3 + i, "company": "", "location": "", "tab": ""} for i in range(10)]
        return rows

    def visit(self, rows: list[dict], cache: list[dict] | None = None, dates: dict | None = None,
              timezone: str = "UTC") -> dict:
        result = subprocess.run(["node", str(Path(__file__).with_name("site_harness.js"))],
                                input=json.dumps({"rows": rows, "cache": cache, "dates": dates}),
                                capture_output=True, text=True, timeout=60, env={**os.environ, "TZ": timezone})
        self.assertEqual(result.returncode, 0, result.stderr)
        out = json.loads(result.stdout)
        self.assertEqual(out["errors"], [])
        return out


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestCompanyCount(_Visit):
    """The number in the header is the number of companies in the list, whatever else is in the sheet."""

    def test_unfinished_rows_are_not_counted(self):
        out = self.visit(self.sheet(1003))
        self.assertEqual(out["list"], "1,003 companies")
        self.assertEqual(out["header"], "(1,003)")
        self.assertEqual(out["analytics"], "ALL COMPANIES (1,003)")

    def test_unfinished_rows_are_not_recently_added(self):
        self.assertEqual(self.visit(self.sheet(60))["recent"], "60 companies, newest first")

    def test_space_or_capitals_in_the_tab_cell(self):
        out = self.visit(self.sheet(60, tab=" Cold "))
        self.assertEqual((out["header"], out["list"]), ("(60)", "60 companies"))

    def test_returning_visitor(self):
        """The list saved by an earlier visit has the unfinished rows too; then the owner finishes one."""
        rows = self.sheet(60)
        rows[61]["tab"] = "cold"
        out = self.visit(rows, cache=self.sheet(60))
        self.assertEqual(out["cached"], {"header": "(60)", "list": "60 companies"})
        self.assertEqual((out["header"], out["list"]), ("(61)", "61 companies"))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestAddedDate(_Visit):
    """The "Recently Added" cards show the day a company was added, when that day is known."""

    DATES = {"2026-12-21": [58, 59], "2026-12-22": [60]}

    def test_date_on_the_recent_cards_only(self):
        for timezone in ("America/Los_Angeles", "Europe/Istanbul", "Pacific/Auckland"):
            with self.subTest(timezone=timezone):
                out = self.visit(self.sheet(60), dates=self.DATES, timezone=timezone)
                self.assertEqual(out["recentDays"][:4], [
                    'Added <time datetime="2026-12-22">22 Dec 2026</time>',
                    'Added <time datetime="2026-12-21">21 Dec 2026</time>',
                    'Added <time datetime="2026-12-21">21 Dec 2026</time>',
                    ""])
                self.assertEqual(set(out["recentDays"][3:]), {""}, "no date for a company without a known day")
                self.assertEqual(set(out["listDays"]), {""}, "only the Recently Added tab shows dates")

    def test_page_without_dates(self):
        self.assertEqual(set(self.visit(self.sheet(60))["recentDays"]), {""})


class TestSearchConsole(unittest.TestCase):
    def test_google_verification_file_is_kept(self):
        """Google Search Console checks this file now and then; without it the site loses its verification."""
        files = sorted(ROOT.glob("google*.html"))
        self.assertTrue(files, "the Google Search Console verification file (google<code>.html) is missing")
        for path in files:
            with self.subTest(file=path.name):
                self.assertRegex(path.name, r"^google[0-9a-f]{16}\.html$")
                self.assertEqual(path.read_text(encoding="utf-8").strip(),
                                 f"google-site-verification: {path.name}")


if __name__ == "__main__":
    unittest.main()
