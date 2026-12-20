"""Safety checks for the website files (index.html, script.js). No network.

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import json
import re
import shutil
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


class TestLocationFilter(unittest.TestCase):
    def test_filter_lists_the_bot_countries(self):
        """The bot only adds companies in bot/taxonomy.yaml countries; each needs a box in the location filter."""
        import yaml

        html = INDEX_HTML.read_text(encoding="utf-8")
        block = re.search(r'<ul class="items" id="location-items">(.*?)</ul>', html, re.S)
        self.assertIsNotNone(block, "location filter list not found in index.html")
        boxes = re.findall(r'<input type="checkbox" value="([^"]+)"', block.group(1))
        self.assertEqual(boxes[0], "ALL")
        taxonomy = yaml.safe_load((ROOT / "bot" / "taxonomy.yaml").read_text(encoding="utf-8"))
        self.assertEqual(boxes[1:], sorted(boxes[1:]), "keep the countries in alphabetical order")
        self.assertEqual(sorted(boxes[1:]), sorted(taxonomy["countries"] + (taxonomy.get("extra_countries") or [])))


if __name__ == "__main__":
    unittest.main()
