"""Checks for what Netlify publishes (bot/scripts/build_site.py) and the rules in netlify.toml. No network.

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bot" / "scripts"))

import build_site  # noqa: E402

SITE = "https://internerasmus.com/"
NETLIFY = tomllib.loads((ROOT / "netlify.toml").read_text(encoding="utf-8"))
PAGES = [ROOT / "index.html", *sorted((ROOT / "internships").rglob("*.html"))]


class TestPublishedFiles(unittest.TestCase):
    """The website is these files and nothing else from the repository."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name)
        cls.files = build_site.build(ROOT, cls.out)

    def test_only_website_files(self):
        written = sorted(p.relative_to(self.out).as_posix() for p in self.out.rglob("*") if p.is_file())
        self.assertEqual(written, self.files)
        self.assertEqual({name.split("/")[0] for name in self.files if "/" in name}, set(build_site.SITE_FOLDERS))
        for name in self.files:
            self.assertNotRegex(name, r"^bot/|^\.|/\.|\.(md|toml|py|gs|ya?ml|jsonl?)$")

    def test_every_page_and_picture_is_published(self):
        for path in PAGES:
            self.assertIn(path.relative_to(ROOT).as_posix(), self.files)
        for name in ("script.js", "style.css", "logo.png", "robots.txt", "sitemap.xml", "internships/pages.css"):
            self.assertIn(name, self.files)
        for url in re.findall(r"<loc>([^<]+)</loc>", (self.out / "sitemap.xml").read_text(encoding="utf-8")):
            self.assertTrue((self.out / url.removeprefix(SITE) / "index.html").is_file(), url)
        for path in PAGES:
            for url in re.findall(rf'content="{SITE}([^"]+\.\w+)"', path.read_text(encoding="utf-8")):
                self.assertIn(url, self.files, f"{path.name} names this picture for shared links")

    def test_google_verification_file_is_unchanged(self):
        for path in ROOT.glob("google*.html"):
            self.assertEqual((self.out / path.name).read_bytes(), path.read_bytes())

    def test_published_folder(self):
        self.assertEqual(NETLIFY["build"]["publish"], build_site.OUT_DIR)
        self.assertEqual(NETLIFY["build"]["command"], "python3 bot/scripts/build_site.py")


class TestVersions(unittest.TestCase):
    """A changed script, style or picture gets a new address, so browsers do not keep the old one."""

    HOME = ('<head>\r\n<link rel="stylesheet" href="style.css?v=2.5">\r\n'
            '<link rel="canonical" href="https://internerasmus.com/">\r\n'
            '<script src="https://cdn.example/chart.js@1.2.3/chart.min.js"></script>\r\n</head>\r\n'
            '<a href="internships/germany/">Germany</a> <a href="#top">Top</a>\r\n<script src="script.js"></script>\r\n')
    PAGE = '<link rel="stylesheet" href="/style.css">\n<link rel="stylesheet" href="../pages.css">\n<a href="/">Home</a>\n'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.out = Path(tmp.name) / "repo", Path(tmp.name) / "site"
        for name, text in {"index.html": self.HOME, "script.js": "one", "style.css": "body{}", "README.md": "notes",
                           "internships/germany/index.html": self.PAGE, "internships/pages.css": "h1{}",
                           "internships/.hidden.html": "x", "share/1800.png": "picture", "bot/tool.js": "x"}.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def build(self) -> str:
        shutil.rmtree(self.out, ignore_errors=True)
        build_site.build(self.root, self.out)
        return (self.out / "index.html").read_bytes().decode("utf-8")

    @staticmethod
    def version(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]

    def test_own_files_only(self):
        expected = (self.HOME.replace("style.css?v=2.5", f"style.css?v={self.version('body{}')}")
                    .replace('"script.js"', f'"script.js?v={self.version("one")}"'))
        self.assertEqual(self.build(), expected)
        self.assertEqual((self.out / "internships/germany/index.html").read_text(encoding="utf-8"),
                         self.PAGE.replace("/style.css", f"/style.css?v={self.version('body{}')}")
                         .replace("../pages.css", f"../pages.css?v={self.version('h1{}')}"))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()),
                         ["index.html", "internships", "script.js", "share", "style.css"])
        self.assertFalse((self.out / "internships/.hidden.html").exists())

    def test_new_version_after_a_change(self):
        before = self.build()
        self.assertEqual(self.build(), before)
        (self.root / "script.js").write_text("two", encoding="utf-8")
        after = self.build()
        self.assertNotEqual(after, before)
        self.assertIn(f"script.js?v={self.version('two')}", after)

    def test_file_that_is_not_published_stops_the_build(self):
        for link in ("missing.js", "/bot/tool.js", "../outside.css", "README.md"):
            with self.subTest(link=link):
                (self.root / "index.html").write_text(f'<script src="{link}"></script>', encoding="utf-8")
                with self.assertRaises(SystemExit) as stop:
                    self.build()
                self.assertIn("not published", str(stop.exception))
        (self.root / "index.html").unlink()
        with self.assertRaises(SystemExit):
            self.build()


class _Page(HTMLParser):
    """What a page loads or runs: inline scripts, outside addresses, on...= attributes."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.inline: list[str] = []
        self.loads: list[tuple[str, str]] = []
        self.handlers: list[str] = []
        self._script: list[str] | None = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        self.handlers += [name for name in values if name.startswith("on")]
        if tag == "script" and values.get("src"):
            self.loads.append(("script-src", values["src"]))
        elif tag == "script" and values.get("type", "") in ("", "module", "text/javascript"):
            self._script = []
        elif tag == "link" and values.get("rel") == "stylesheet":
            self.loads.append(("style-src", values["href"]))
        elif tag == "img":
            self.loads.append(("img-src", values["src"]))

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.inline.append("".join(self._script))
            self._script = None


def _allowed(source: str, url: str) -> bool:
    """Whether one source of a policy directive covers this address."""
    if not re.match(r"https?://", url):
        return source == "'self'"
    allowed, wanted = urlsplit(source), urlsplit(url)
    if (allowed.scheme, allowed.netloc) != (wanted.scheme, wanted.netloc):
        return False
    return allowed.path in ("", wanted.path) or (allowed.path.endswith("/") and wanted.path.startswith(allowed.path))


class TestHeaders(unittest.TestCase):
    """The rules in netlify.toml let the pages load what they need and nothing else."""

    @classmethod
    def setUpClass(cls):
        rules = NETLIFY["headers"]
        assert [rule["for"] for rule in rules] == ["/*"], "one rule for every address"
        cls.headers = rules[0]["values"]
        cls.policy = {name: sources for name, *sources in
                      (part.split() for part in cls.headers["Content-Security-Policy"].split(";"))}

    def test_pages_load_only_what_the_policy_allows(self):
        for path in PAGES:
            page = _Page(path.read_bytes().decode("utf-8").replace("\r\n", "\n"))
            with self.subTest(page=str(path.relative_to(ROOT))):
                self.assertTrue(page.loads and page.inline)
                self.assertEqual(page.handlers, [], "use addEventListener: the policy blocks on...= attributes")
                for directive, url in page.loads:
                    self.assertTrue(any(_allowed(s, url) for s in self.policy[directive]), f"{directive}: {url}")
                for code in page.inline:
                    digest = base64.b64encode(hashlib.sha256(code.encode("utf-8")).digest()).decode("ascii")
                    self.assertIn(f"'sha256-{digest}'", self.policy["script-src"], "inline script changed")

    def test_script_js_fits_the_policy(self):
        source = (ROOT / "script.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"""\son[a-z]+=["'][^\n]*""", source), [], "use addEventListener instead")
        sheet = re.search(r'const SHEET_URL = "([^"]+)"', source).group(1)
        # Apps Script answers with a redirect to the second address
        for url in (sheet, "https://script.googleusercontent.com/macros/echo"):
            self.assertTrue(any(_allowed(s, url) for s in self.policy["connect-src"]), url)

    def test_policy_stays_strict(self):
        for word in ("'unsafe-inline'", "'unsafe-eval'", "*", "https:", "data:", "blob:"):
            self.assertNotIn(word, self.policy["script-src"])
        for directive in ("object-src", "base-uri", "frame-ancestors"):
            self.assertEqual(self.policy[directive], ["'none'"])
        self.assertEqual(self.policy["default-src"], ["'self'"])
        self.assertEqual(self.policy["form-action"], ["'self'"])
        self.assertEqual(self.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(self.headers["X-Frame-Options"], "DENY")

    def test_other_websites_can_show_the_share_picture(self):
        """WhatsApp, LinkedIn and others fetch share/*.png for link previews."""
        self.assertNotIn("Cross-Origin-Resource-Policy", self.headers)


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash are needed")
class TestSkippedDeploys(unittest.TestCase):
    """A push that changes nothing for visitors is not published (exit code 0 skips the deploy)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q")
        self.first = self.commit({"index.html": "1", "internships/germany/index.html": "1", "README.md": "1",
                                  "bot/state/seen.jsonl": "1", "bot/scripts/build_site.py": "1"})

    def git(self, *args: str) -> str:
        result = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                                 "-c", "commit.gpgsign=false", *args],
                                cwd=self.repo, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, files: dict[str, str]) -> str:
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-qm", "change")
        return self.git("rev-parse", "HEAD")

    def skipped(self, cached: str, commit: str) -> bool:
        env = {**os.environ, "CACHED_COMMIT_REF": cached, "COMMIT_REF": commit}
        command = NETLIFY["context"]["production"]["ignore"]
        return subprocess.run(["bash", "-c", command], cwd=self.repo, env=env, capture_output=True,
                              timeout=60).returncode == 0

    def test_only_visible_changes_are_deployed(self):
        cases = (({"bot/state/seen.jsonl": "2"}, True), ({"README.md": "2"}, True),
                 ({".github/workflows/bot.yml": "2"}, True), ({".claude/agents/a.md": "2"}, True),
                 ({"index.html": "2"}, False), ({"internships/germany/index.html": "2"}, False),
                 ({"share/2000.png": "2"}, False), ({"netlify.toml": "2"}, False),
                 ({"bot/scripts/build_site.py": "2"}, False), ({"bot/config.yaml": "3", "style.css": "3"}, False))
        before = self.first
        for files, skipped in cases:
            after = self.commit(files)
            with self.subTest(files=list(files)):
                self.assertEqual(self.skipped(before, after), skipped)
            before = after
        self.assertFalse(self.skipped(self.first, before), "all changes since the last deploy count")

    def test_deploy_when_in_doubt(self):
        self.assertFalse(self.skipped(self.first, self.first), "no earlier deploy to compare with")
        self.assertFalse(self.skipped("0" * 40, self.first), "the earlier commit is gone")
        self.assertFalse(self.skipped("", self.first))


if __name__ == "__main__":
    unittest.main()
