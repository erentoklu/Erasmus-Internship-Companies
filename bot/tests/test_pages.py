"""Tests for bot/scripts/build_pages.py: the static country and field pages (no network).

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import contextlib
import dataclasses
import datetime as dt
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bot" / "scripts"))

import build_pages as bp  # noqa: E402
from common import load_taxonomy, load_yaml  # noqa: E402

# Every spelling of the category column on the live site on 2026-12-20.
SITE_CATEGORIES = [
    "ADVERTISING", "AEROSPACE ENGINEERING", "AI", "AI, SOFTWARE", "ANIMATION", "ARCHITECTURE", "ART GALLERY",
    "ART PUBLISHING", "AUDIO ENGINEERING", "AUTOMOTIVE ENGINEERING", "Art Gallery", "BIOMEDICAL ENGINEERING",
    "BIOTECH", "BIOTECHNOLOGY", "BUSINESS", "BUSINESS ADMINISTRATION", "BUSINESS, LAW", "BioTech", "Business",
    "Business, Engineering", "Business, Visual Arts", "CHEMICAL ENGINEERING", "CHEMISTRY", "CIVIL ENGINEERING",
    "COMPUTER SCIENCE", "COMPUTER VISION", "CREATIVE", "CYBERSECURITY", "Chemicals", "Creative Media", "DESIGN",
    "DIGITAL MEDIA", "EDUCATION", "ELECTRICAL & ELECTRONICS ENGINEERING", "ELECTRONICS", "ENERGY ENGINEERING",
    "ENGINEERING", "ENGINEERING, BUSINESS", "EVENT TECHNOLOGY", "Education", "Education & Business", "Engineering",
    "Engineering, Business", "Engineering, Telecom", "Engineering, Visual Arts", "FACILITY MANAGEMENT",
    "FILM PRODUCTION", "FINANCE", "FINE ARTS", "FINTECH", "FOOD ENGINEERING", "Finance", "FoodTech & Chemicals",
    "GAMING", "GOVERNMENT", "GRAPHIC DESIGN", "HARDWARE", "HEALTHCARE", "INDUSTRIAL DESIGN",
    "INNOVATION MANAGEMENT", "INTERIOR ARCHITECTURE", "IOT", "IT", "IT & BioTech", "IT & Engineering",
    "IT & Software", "Innovation", "LOGISTICS", "Legal & Business", "Lighting Design", "Logistics",
    "MANUFACTURING", "MARKETING", "MATERIALS SCIENCE", "MECHANICAL ENGINEERING", "MEDIA", "MEDIA PRODUCTION",
    "MEDICAL", "MEDTECH", "MICROBIOLOGY", "MICROELECTRONICS", "MUSEUM & CURATION", "Marketing", "MedTech",
    "MedTech & BioTech", "Medicine", "NGO", "NON-PROFIT", "Nanotechnology", "OPTICAL ENGINEERING", "ORGANIZATION",
    "PERFORMING ARTS", "PHOTOGRAPHY", "PHOTOGRAPHY GALLERY", "PHOTOGRAPHY ORGANIZATION", "PHOTONICS", "PRINTING",
    "PUBLISHING", "Print Services", "Publishing", "REAL ESTATE", "RESEARCH", "Research & Science", "SCIENCE",
    "SEMICONDUCTORS", "SMART CITY", "SOFTWARE", "SOFTWARE, Engineering", "SOFTWARE, electroonics, engineering",
    "STARTUP", "SUSTAINABILITY", "TELECOMMUNICATIONS", "TELECOMMUNICATIONS ENGINEERING", "TRANSPORTATION",
    "TRANSPORTATION ENGINEERING", "Telecommunications", "Visual Arts",
]

INDEX_HTML = (
    "<!DOCTYPE html>\r\n<html lang=\"en\">\r\n<head>\r\n"
    "    <!-- internerasmus-meta:start: generated description -->\r\n"
    "    <!-- internerasmus-meta:end -->\r\n"
    "</head>\r\n<body>\r\n    <main class=\"container\"></main>\r\n\r\n"
    "    <!-- internerasmus-pages:start: generated links -->\r\n"
    "    <!-- internerasmus-pages:end -->\r\n\r\n"
    "    <script src=\"script.js\"></script>\r\n</body>\r\n</html>"
)


# The real index.html also has the search filter settings, between their own markers before script.js
INDEX_WITH_FILTERS = INDEX_HTML.replace(
    "    <script src=\"script.js\"></script>",
    "    <!-- internerasmus-filters:start: generated settings -->\r\n"
    "    <!-- internerasmus-filters:end -->\r\n"
    "    <script src=\"script.js\"></script>")


INDEX_WITH_DATES = INDEX_HTML.replace(
    "    <script src=\"script.js\"></script>",
    "    <!-- internerasmus-dates:start: generated dates -->\r\n"
    "    <!-- internerasmus-dates:end -->\r\n"
    "    <script src=\"script.js\"></script>")


README_MD = ("# internErasmus\n\n## Browse companies\n\n"
             "<!-- internerasmus-readme:start: generated links -->\n"
             "<!-- internerasmus-readme:end -->\n\n## Contributing\n")


def filter_settings(index_html: str) -> dict:
    """The JSON that script.js reads for the field and country filters."""
    m = re.search(r'<script type="application/json" id="filter-settings">(.*?)</script>', index_html, re.S)
    return json.loads(m.group(1))


def row(i, company, location, category, sub="", sub2="", link="", description="", requirements=""):
    return {"id": i, "company": company, "location": location, "category": category, "subcategory": sub,
            "subcategory2": sub2, "tab": "cold", "description": description or f"{company} builds things.",
            "requirements": requirements or "Students of any engineering field.", "link": link}


def sample_rows() -> list[dict]:
    rows = [row(i, f"Berlin Soft {i}", "Berlin, Germany", "SOFTWARE", "Web Development", "",
                f"https://soft{i}.de") for i in range(1, 7)]
    rows += [row(10 + i, f"Munich Chips {i}", "Munich, Germany, International", "Engineering, Business",
                 "Hardware, Electronics", "Sales", f"www.chips{i}.de") for i in range(1, 6)]
    rows += [row(20 + i, f"Dutch Studio {i}", "Amsterdam, Netherlands", "DESIGN", "UX Design", "",
                 f"https://studio{i}.nl") for i in range(1, 6)]
    rows += [
        row(31, "Madrid Uno", "Madrid, Spain", "SOFTWARE", link="https://uno.es"),
        row(32, "London Lens", "UK, International", "PHOTOGRAPHY GALLERY", link="https://lens.co.uk"),
        row(33, "Kyiv Code", "Kyiv, Ukraine", "SOFTWARE", link="https://kyiv.example"),
        row(34, "Brno Vision", "Brno, Czech Republic", "ENGINEERING", link="https://brno.example"),
        row(35, "Valley Corp", "Santa Clara, CA, USA, International", "SOFTWARE", link="https://valley.example"),
        row(36, '<script>alert(1)</script> GmbH', "Berlin, Germany", "SOFTWARE",
            '<img src=x onerror="alert(2)">', "", "javascript:alert(3)",
            description='Writes "quotes" & <b>tags</b>.'),
        row(37, "", "Berlin, Germany", "SOFTWARE"),
        {"id": 38, "company": "Hidden Row", "location": "Berlin, Germany", "category": "SOFTWARE", "tab": "about"},
        {"id": 39, "company": "Unfinished Row", "location": "Berlin, Germany", "category": "SOFTWARE", "tab": ""},
    ]
    return rows


@contextlib.contextmanager
def site(index_html: str = INDEX_HTML):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.html").write_bytes(index_html.encode("utf-8"))
        yield root


def build(root: Path, rows: list[dict], day: str = "2026-12-21", **kwargs):
    settings = bp.load_settings()
    plan = bp.make_plan(bp.load_companies(rows, settings), settings)
    return plan, bp.build(plan, root, dt.date.fromisoformat(day), write=True, **kwargs)


class TestFields(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = bp.load_settings()

    def fields(self, category, *tags):
        return bp.match_fields(category, list(tags), self.settings.fields)

    def test_every_site_spelling_has_a_field(self):
        missing = [c for c in SITE_CATEGORIES if not self.fields(c)]
        self.assertEqual(missing, [], "add these spellings to bot/pages.yaml")

    def test_every_bot_category_has_a_field(self):
        missing = [c for c in load_taxonomy()["categories"] if not self.fields(c)]
        self.assertEqual(missing, [], "bot/taxonomy.yaml categories that no page field takes")

    def test_examples(self):
        cases = [
            (("Engineering, Business", "Hardware", "Electronics"),
             {"engineering", "electrical-engineering", "business"}),
            (("IT & BioTech",), {"software", "biotech"}),
            (("PHOTOGRAPHY GALLERY",), {"art", "photography"}),
            (("Legal & Business",), {"business", "law"}),
            (("MEDTECH",), {"healthcare"}),
            (("COMPUTER SCIENCE",), {"software"}),
            (("DESIGN", "Brand Strategy"), {"design", "sales-marketing"}),
            (("ENGINEERING", "Management"), {"engineering", "business"}),
            (("ENGINEERING", "Energy Management"), {"engineering", "energy"}),
            (("ART GALLERY", "Lighting"), {"art"}),
            (("SOFTWARE, electroonics, engineering",), {"software", "engineering", "electrical-engineering"}),
            (("ENGINEERING", "Market Research"), {"engineering", "sales-marketing"}),
            (("MARKETING", "Market Research"), {"sales-marketing"}),
            (("DESIGN", "UX Research"), {"design"}),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assertEqual(set(self.fields(*args)), expected)

    def test_words_not_parts_of_words(self):
        self.assertNotIn("software", self.fields("DIGITAL MEDIA"))  # IT inside DIGITAL
        self.assertNotIn("photography", self.fields("ENGINEERING", "Photonics"))
        self.assertNotIn("ai-data-science", self.fields("ENGINEERING", "Maintenance"))

    def test_slugs(self):
        field_slugs = [f.slug for f in self.settings.fields]
        country_slugs = [c.slug for c in self.settings.countries]
        self.assertEqual(len(set(field_slugs)), len(field_slugs))
        self.assertEqual(len(set(country_slugs)), len(country_slugs))
        self.assertFalse(set(field_slugs) & set(country_slugs))
        self.assertIn("turkiye", country_slugs)
        self.assertIn("north-macedonia", country_slugs)


class TestCompanies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = bp.load_settings()

    def test_countries_and_cities(self):
        cases = {
            "Berlin, Germany, International": (["Germany"], "Berlin"),
            "Germany, International": (["Germany"], ""),
            "UK, International": (["United Kingdom"], ""),
            "Kyiv, Ukraine": (["Ukraine"], "Kyiv"),
            "Brno, Czech Republic": (["Czechia"], "Brno"),
            "Lund, Sweden": (["Sweden"], "Lund"),
            "Istanbul, Türkiye": (["Türkiye"], "Istanbul"),
            "Santa Clara, CA, USA, International": ([], "Santa Clara"),
            "": ([], ""),
        }
        for location, (countries, city) in cases.items():
            with self.subTest(location=location):
                self.assertEqual(bp.find_countries(location, self.settings), countries)
                self.assertEqual(bp.find_city(location, self.settings), city)

    def test_links(self):
        self.assertEqual(bp.safe_url("https://example.com/a?b=1"), "https://example.com/a?b=1")
        self.assertEqual(bp.safe_url("www.example.de"), "https://www.example.de")
        for bad in ("javascript:alert(1)", "[Link Not Found]", "-", "", None, 'https://x.com/" onclick="a'):
            with self.subTest(link=bad):
                self.assertEqual(bp.safe_url(bad), "")

    def test_skips_empty_and_hidden_rows(self):
        names = [c.name for c in bp.load_companies(sample_rows(), self.settings)]
        self.assertNotIn("", names)
        self.assertNotIn("Hidden Row", names)
        self.assertNotIn("Unfinished Row", names)  # not in the list of the main page either
        self.assertIn("Valley Corp", names)

    def test_text_cleanup(self):
        self.assertEqual(bp.title_case("EMBEDDED SYSTEMS"), "Embedded Systems")
        self.assertEqual(bp.title_case("AI & MACHINE LEARNING"), "AI & Machine Learning")
        self.assertEqual(bp.title_case("INTERNET OF THINGS (IOT)"), "Internet of Things (IOT)")
        self.assertEqual(bp.title_case("Photography Publishing"), "Photography Publishing")
        self.assertEqual(bp.sentence_case("BUILDS ROBOTS."), "Builds robots.")


class TestBuild(unittest.TestCase):
    def test_pages_sitemap_robots_and_index(self):
        with site() as root:
            plan, result = build(root, sample_rows())
            out = root / "internships"
            for path in ("index.html", "germany/index.html", "germany/software/index.html",
                         "netherlands/design/index.html", "software/index.html", "design/index.html",
                         "pages.css"):
                with self.subTest(path=path):
                    self.assertTrue((out / path).is_file())
            # too few companies: no page
            for path in ("spain", "united-kingdom", "photography", "germany/design"):
                with self.subTest(path=path):
                    self.assertFalse((out / path).exists())

            sitemap = ET.parse(root / "sitemap.xml").getroot()
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locs = [u.find("s:loc", ns).text for u in sitemap.findall("s:url", ns)]
            self.assertEqual(locs[0], "https://internerasmus.com/")
            self.assertEqual(len(locs), len(plan.pages()) + 1)
            self.assertIn("https://internerasmus.com/internships/germany/software/", locs)
            for u in sitemap.findall("s:url", ns):
                self.assertRegex(u.find("s:lastmod", ns).text, r"^\d{4}-\d{2}-\d{2}$")
            robots = (root / "robots.txt").read_text(encoding="utf-8")
            self.assertIn("Sitemap: https://internerasmus.com/sitemap.xml", robots)

            index = (root / "index.html").read_bytes().decode("utf-8")
            self.assertNotIn("\n", index.replace("\r\n", ""), "index.html must keep CRLF line endings")
            self.assertIn('<a href="/internships/germany/">Germany <span>(12)</span></a>', index)
            self.assertIn('<a href="/internships/software/">Software &amp; IT', index)
            self.assertTrue(index.startswith(INDEX_HTML.split("    <!-- internerasmus-meta:start")[0]))
            self.assertTrue(index.endswith("    <!-- internerasmus-pages:end -->\r\n\r\n"
                                           "    <script src=\"script.js\"></script>\r\n</body>\r\n</html>"))
            self.assertTrue(result.index_updated)
            self.assertTrue(result.browse_updated)

    def test_main_page_description(self):
        with site() as root:
            plan, result = build(root, sample_rows())
            self.assertEqual(len(plan.companies), 22)
            text = bp.home_page_description(plan)
            self.assertIn(" 20+ ", text)
            self.assertNotIn("{companies}", text)
            index = (root / "index.html").read_bytes().decode("utf-8")
            self.assertIn("    <!-- internerasmus-meta:start: generated description -->\r\n"
                          f'    <meta name="description" content="{bp.e(text)}">\r\n'
                          f'    <meta property="og:description" content="{bp.e(text)}">\r\n'
                          '    <meta property="og:image" content="https://internerasmus.com/logo.png">\r\n'
                          '    <meta name="twitter:card" content="summary">\r\n'
                          "    <!-- internerasmus-meta:end -->\r\n</head>", index)
            self.assertTrue(result.description_updated)

            # three more companies: still "20+", so the description stays as it is
            more = sample_rows() + [row(40 + i, f"Extra Soft {i}", "Berlin, Germany", "SOFTWARE") for i in range(3)]
            _, again = build(root, more, day="2027-01-04")
            self.assertTrue(again.browse_updated)
            self.assertFalse(again.description_updated)
            # seven more (32 in all): "30+"
            more += [row(50 + i, f"Extra Chips {i}", "Munich, Germany", "ENGINEERING") for i in range(7)]
            plan, again = build(root, more, day="2027-01-11")
            self.assertTrue(again.description_updated)
            self.assertIn(" 30+ ", bp.home_page_description(plan))
            self.assertIn(" 30+ ", (root / "index.html").read_text(encoding="utf-8"))

    def test_rounded_company_count(self):
        for n, shown in ((1773, "1,700+"), (1700, "1,700+"), (1699, "1,600+"), (250, "200+"), (199, "190+"),
                         (22, "20+"), (7, "7"), (0, "0")):
            with self.subTest(n=n):
                self.assertEqual(bp.at_least(n), shown)

    def test_no_description_setting_leaves_the_head_alone(self):
        with site() as root:
            settings = dataclasses.replace(bp.load_settings(), home_description="")
            plan = bp.make_plan(bp.load_companies(sample_rows(), settings), settings)
            result = bp.build(plan, root, dt.date(2026, 12, 21), write=True)
            index = (root / "index.html").read_bytes().decode("utf-8")
            self.assertIn("    <!-- internerasmus-meta:start: generated description -->\r\n"
                          "    <!-- internerasmus-meta:end -->\r\n", index)
            self.assertEqual(result.description, "")
            self.assertFalse(result.meta_missing_markers)

    def test_page_content(self):
        with site() as root:
            build(root, sample_rows())
            page = (root / "internships/germany/software/index.html").read_text(encoding="utf-8")
            self.assertIn('<link rel="canonical" href="https://internerasmus.com/internships/germany/software/">',
                          page)
            self.assertIn("<h1>Software internship companies in Germany</h1>", page)
            self.assertIn("<title>Software Internships in Germany – 7 Companies | internErasmus</title>", page)
            self.assertIn('href="https://soft1.de"', page)
            self.assertIn('"@type": "BreadcrumbList"', page)
            self.assertIn('<time datetime="2026-12-21">21 December 2026</time>', page)
            json_ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', page).group(1)
            self.assertEqual(len(json.loads(json_ld)["itemListElement"]), 4)
            chips = (root / "internships/germany/index.html").read_text(encoding="utf-8")
            self.assertIn('href="https://www.chips1.de"', chips)
            self.assertIn("Munich", chips)
            netherlands = (root / "internships/netherlands/index.html").read_text(encoding="utf-8")
            self.assertIn("in the Netherlands", netherlands)

    def test_sheet_values_are_escaped(self):
        with site() as root:
            build(root, sample_rows())
            for path in (root / "internships").rglob("index.html"):
                text = path.read_text(encoding="utf-8")
                for raw in ("<script>alert", "<img src=x", 'onerror="', "<b>", "javascript:"):
                    with self.subTest(page=str(path.relative_to(root)), raw=raw):
                        self.assertFalse(raw in text, f"{raw!r} reached the page unescaped")
            page = (root / "internships/germany/software/index.html").read_text(encoding="utf-8")
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; GmbH", page)
            self.assertIn("Writes &quot;quotes&quot; &amp; &lt;b&gt;tags&lt;/b&gt;.", page)

    def test_second_run_changes_nothing(self):
        with site() as root:
            build(root, sample_rows())
            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            _, result = build(root, sample_rows(), day="2027-01-04")
            after = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(result.written, [])
            self.assertEqual(before, after)

    def test_only_changed_pages_get_a_new_date(self):
        with site() as root:
            build(root, sample_rows())
            rows = sample_rows() + [row(40, "Leiden Pixels", "Leiden, Netherlands", "DESIGN", "UX Design",
                                        link="https://pixels.nl")]
            _, result = build(root, rows, day="2027-01-04")
            changed = set(result.written)
            self.assertIn("internships/netherlands/design/index.html", changed)
            self.assertIn("internships/design/index.html", changed)
            self.assertNotIn("internships/germany/software/index.html", changed)
            new = (root / "internships/netherlands/design/index.html").read_text(encoding="utf-8")
            old = (root / "internships/germany/software/index.html").read_text(encoding="utf-8")
            self.assertIn('datetime="2027-01-04"', new)
            self.assertIn('datetime="2026-12-21"', old)
            sitemap = (root / "sitemap.xml").read_text(encoding="utf-8")
            self.assertIn("<loc>https://internerasmus.com/internships/netherlands/design/</loc>"
                          "<lastmod>2027-01-04</lastmod>", sitemap)
            self.assertIn("<loc>https://internerasmus.com/internships/germany/software/</loc>"
                          "<lastmod>2026-12-21</lastmod>", sitemap)

    def test_pages_that_fall_below_the_minimum_are_removed(self):
        with site() as root:
            build(root, sample_rows())
            keep = root / "internships" / "netherlands" / "notes.html"
            keep.write_text("<p>written by hand</p>", encoding="utf-8")
            rows = [r for r in sample_rows() if not str(r["company"]).startswith("Dutch Studio 5")]
            _, result = build(root, rows, day="2027-01-04")
            self.assertIn("internships/netherlands/design/index.html", result.removed)
            self.assertFalse((root / "internships/netherlands/design").exists())
            self.assertFalse((root / "internships/design").exists())
            self.assertTrue(keep.exists(), "files the script did not write must stay")
            self.assertNotIn("/internships/netherlands/design/", (root / "sitemap.xml").read_text())

    def test_refuses_to_remove_most_pages(self):
        with site() as root:
            build(root, sample_rows())
            tiny = [r for r in sample_rows() if str(r["company"]).startswith("Berlin Soft")]
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                build(root, tiny, day="2027-01-04")
            self.assertTrue((root / "internships/netherlands/index.html").exists())
            _, result = build(root, tiny, day="2027-01-04", allow_shrink=True)
            self.assertFalse((root / "internships/netherlands/index.html").exists())
            self.assertTrue(result.removed)

    def test_filter_settings_for_the_main_page(self):
        with site(INDEX_WITH_FILTERS) as root:
            _, result = build(root, sample_rows())
            self.assertTrue(result.filters_updated)
            self.assertFalse(result.filters_missing_markers)
            index = (root / "index.html").read_bytes().decode("utf-8")
            self.assertNotIn("\n", index.replace("\r\n", ""), "index.html must keep CRLF line endings")
            settings = bp.load_settings()
            data = filter_settings(index)
            self.assertEqual([f["slug"] for f in data["fields"]], [f.slug for f in settings.fields])
            self.assertEqual(data["countries"], [c.name for c in settings.countries])
            self.assertIn(["Deutschland", "Germany"], data["countrySpellings"])
            self.assertIn(["UK", "United Kingdom"], data["countrySpellings"])
            software = next(f for f in data["fields"] if f["slug"] == "software")
            self.assertEqual(software["name"], "Software & IT")
            self.assertIn("SOFTWARE", software["categories"])
            block = re.search(r'id="filter-settings">(.*?)</script>', index, re.S).group(1)
            self.assertNotRegex(block, r"[<>&]", "the JSON must never be able to close its script tag")
            self.assertLess(index.index(bp.FILTERS_END), index.index('<script src="script.js">'))

            _, again = build(root, sample_rows(), day="2027-01-04")
            self.assertFalse(again.filters_updated)

    def test_filters_only_needs_no_company_list(self):
        with site(INDEX_WITH_FILTERS) as root:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                bp.main(["--root", str(root), "--live", str(root / "missing.json"), "--filters-only"])
            self.assertIn("güncellendi", out.getvalue())
            index = (root / "index.html").read_bytes().decode("utf-8")
            self.assertEqual(len(filter_settings(index)["fields"]), len(bp.load_settings().fields))
            self.assertFalse((root / "internships").exists())
            with contextlib.redirect_stdout(io.StringIO()) as out:
                bp.main(["--root", str(root), "--filters-only"])
            self.assertIn("zaten güncel", out.getvalue())

    def test_index_without_markers_is_left_alone(self):
        plain = "<!DOCTYPE html>\r\n<html><body></body></html>"
        with site(plain) as root:
            _, result = build(root, sample_rows())
            self.assertTrue(result.index_missing_markers)
            self.assertTrue(result.meta_missing_markers)
            self.assertTrue(result.filters_missing_markers)
            self.assertFalse(result.index_updated)
            self.assertEqual((root / "index.html").read_bytes().decode("utf-8"), plain)

    def test_check_mode_writes_nothing(self):
        with site() as root:
            live = root / "live.json"
            live.write_text(json.dumps(sample_rows()), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                bp.main(["--live", str(live), "--root", str(root), "--check"])
            self.assertIn("Ülke ve alan sayfaları", out.getvalue())
            self.assertFalse((root / "internships").exists())
            self.assertFalse((root / "sitemap.xml").exists())
            self.assertEqual((root / "index.html").read_bytes().decode("utf-8"), INDEX_HTML)


class TestShareImage(unittest.TestCase):
    """The picture that WhatsApp, LinkedIn and others show next to a shared link: share/<number>.png."""

    def test_largest_number_that_is_still_true(self):
        with site() as root:
            self.assertEqual(bp.share_number(root, 1813), 0, "no pictures: the logo")
            (root / "share").mkdir()
            for name in ("1500.png", "1800.png", "2000.png", "draft.png", "3000.txt"):
                (root / "share" / name).write_bytes(b"")
            for companies, number in ((1499, 0), (1500, 1500), (1813, 1800), (1999, 1800), (2000, 2000),
                                      (9000, 2000)):
                with self.subTest(companies=companies):
                    self.assertEqual(bp.share_number(root, companies), number)

    def test_every_page_names_the_picture(self):
        with site() as root:
            (root / "share").mkdir()
            (root / "share/20.png").write_bytes(b"")
            plan, _ = build(root, sample_rows())
            self.assertEqual(len(plan.companies), 22)
            pages = [root / "index.html", *(root / "internships").rglob("index.html")]
            self.assertEqual(len(pages), len(plan.pages()) + 1)
            for path in pages:
                with self.subTest(path=str(path.relative_to(root))):
                    page = path.read_text(encoding="utf-8")
                    self.assertEqual(page.count('property="og:image"'), 1)
                    self.assertIn('<meta property="og:image" content="https://internerasmus.com/share/20.png">', page)
                    self.assertIn("internErasmus: 20+ European companies", page)
                    self.assertIn('<meta name="twitter:card" content="summary_large_image">', page)


class TestReadme(unittest.TestCase):
    """The country and field links in README.md, for visitors on GitHub."""

    @contextlib.contextmanager
    def readme_site(self, readme: str = README_MD):
        with site() as root:
            (root / "README.md").write_bytes(readme.encode("utf-8"))
            yield root

    def test_links_to_every_country_and_field(self):
        with self.readme_site() as root:
            plan, result = build(root, sample_rows())
            self.assertTrue(result.readme_updated)
            self.assertIn("README.md", result.written)
            text = (root / "README.md").read_bytes().decode("utf-8")
            self.assertNotIn("\r", text, "README.md must keep LF line endings")
            self.assertIn("\n\n**22 companies**, last updated on 21 December 2026.\n\n", text)
            # the largest first
            self.assertIn("\n\n**By country:** [Germany](https://internerasmus.com/internships/germany/) (12) · "
                          "[Netherlands](https://internerasmus.com/internships/netherlands/) (5)\n\n", text)
            self.assertIn("**By field:** [Software & IT](https://internerasmus.com/internships/software/) (", text)
            linked = re.findall(r"\]\(https://internerasmus\.com/(internships/[^)]+)\)", text)
            self.assertEqual(len(linked), len(plan.countries) + len(plan.fields))
            for path in linked:
                with self.subTest(path=path):
                    self.assertTrue((root / path / "index.html").is_file())
            before, after = README_MD.split("<!-- internerasmus-readme:end -->")
            self.assertTrue(text.startswith(before))
            self.assertTrue(text.endswith("<!-- internerasmus-readme:end -->" + after))

    def test_changes_only_with_the_pages(self):
        with self.readme_site() as root:
            build(root, sample_rows())
            first = (root / "README.md").read_bytes()
            _, result = build(root, sample_rows(), day="2027-01-04")
            self.assertFalse(result.readme_updated)
            self.assertEqual((root / "README.md").read_bytes(), first)
            rows = sample_rows() + [row(40, "Leiden Pixels", "Leiden, Netherlands", "DESIGN")]
            plan, result = build(root, rows, day="2027-01-11")
            self.assertTrue(result.readme_updated)
            text = (root / "README.md").read_text(encoding="utf-8")
            self.assertIn("**23 companies**, last updated on 11 January 2027.", text)
            self.assertIn("/netherlands/) (6)", text)
            self.assertIn("README'nin", bp.report(plan, result, write=True))

    def test_readme_without_markers_is_left_alone(self):
        with self.readme_site("# internErasmus\n") as root:
            plan, result = build(root, sample_rows())
            self.assertTrue(result.readme_missing_markers)
            self.assertFalse(result.readme_updated)
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), "# internErasmus\n")
            self.assertIn("internerasmus-readme işaretleri yok", bp.report(plan, result, write=True))

    def test_site_without_a_readme(self):
        with site() as root:
            _, result = build(root, sample_rows())
            self.assertFalse(result.readme_missing_markers)
            self.assertFalse((root / "README.md").exists())

    def test_check_mode_keeps_the_readme(self):
        with self.readme_site() as root:
            settings = bp.load_settings()
            plan = bp.make_plan(bp.load_companies(sample_rows(), settings), settings)
            result = bp.build(plan, root, dt.date(2026, 12, 21), write=False)
            self.assertTrue(result.readme_updated)
            self.assertEqual((root / "README.md").read_text(encoding="utf-8"), README_MD)


class TestAddedDays(unittest.TestCase):
    """The dates on the "Recently Added" cards: kept from run to run, never made up for an old company."""

    KEPT = {1784: {"id": 1784, "company": "First GmbH", "link": "https://first.de", "date": "2026-12-21"},
            1785: {"id": 1785, "company": "Second", "link": "https://second.de", "date": "2026-12-22"}}

    @staticmethod
    def rows(*companies: tuple) -> list[dict]:
        """The sample companies and one more old row, then (id, name, link) rows."""
        return sample_rows() + [row(i, name, "Berlin, Germany", "SOFTWARE", link=link)
                                for i, name, link in ((1783, "Old", "https://old.de"), *companies)]

    FIRST, SECOND = (1784, "First GmbH", "https://first.de"), (1785, "Second", "https://second.de")

    @contextlib.contextmanager
    def kept_site(self):
        with site(INDEX_WITH_DATES) as root, mock.patch.object(bp, "ADDED_PATH", root / "added.jsonl"):
            bp.write_added(bp.ADDED_PATH, self.KEPT)
            yield root

    def run_pages(self, root: Path, rows: list[dict], day: str, *options: str) -> str:
        live = root / "live.json"
        live.write_text(json.dumps(rows), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            bp.main(["--live", str(live), "--root", str(root), "--today", day, *options])
        return out.getvalue()

    def shown(self, root: Path) -> dict:
        """The dates script.js reads from index.html."""
        index = (root / "index.html").read_bytes().decode("utf-8")
        self.assertNotIn("\n", index.replace("\r\n", ""), "index.html must keep CRLF line endings")
        return json.loads(re.search(r'<script type="application/json" id="added-dates">(.*?)</script>',
                                    index, re.S).group(1))

    def test_new_company_gets_the_day_of_the_run(self):
        with self.kept_site() as root:
            rows = self.rows(self.FIRST, self.SECOND, (1786, "Third", "https://third.de"))
            self.assertIn("tarihler güncellendi", self.run_pages(root, rows, "2026-12-29"))
            expected = {"2026-12-21": [1784], "2026-12-22": [1785], "2026-12-29": [1786]}
            self.assertEqual(self.shown(root), expected)

            before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertNotIn("tarihler güncellendi", self.run_pages(root, rows, "2027-01-05"))
            self.assertEqual({p: p.read_bytes() for p in root.rglob("*") if p.is_file()}, before)

    def test_corrected_company_keeps_its_day(self):
        with self.kept_site() as root:
            for first in ((1784, "First Robotics", "https://www.first.de/en"), (1784, "FIRST", "https://first.com")):
                with self.subTest(first=first):
                    bp.write_added(bp.ADDED_PATH, self.KEPT)
                    self.run_pages(root, self.rows(first, self.SECOND), "2026-12-29")
                    self.assertEqual(self.shown(root), {"2026-12-21": [1784], "2026-12-22": [1785]})

    def test_id_of_a_deleted_company_used_again(self):
        with self.kept_site() as root:
            self.run_pages(root, self.rows(self.FIRST), "2026-12-28")
            self.assertEqual(self.shown(root), {"2026-12-21": [1784], "2026-12-22": [1785]})
            self.run_pages(root, self.rows(self.FIRST, (1785, "Other", "https://other.de")), "2026-12-29")
            self.assertEqual(self.shown(root), {"2026-12-21": [1784], "2026-12-29": [1785]})

    def test_unfinished_row_gets_its_day_once_it_is_listed(self):
        with self.kept_site() as root:
            rows = self.rows(self.FIRST, self.SECOND, (1786, "Third", "https://third.de"))
            rows[-1]["tab"] = ""
            self.run_pages(root, rows, "2026-12-29")
            self.assertEqual(self.shown(root), {"2026-12-21": [1784], "2026-12-22": [1785]})
            rows[-1]["tab"] = "cold"
            self.run_pages(root, rows, "2027-01-05")
            self.assertEqual(self.shown(root)["2027-01-05"], [1786])

    def test_no_dates_are_made_up_when_the_kept_ones_are_missing(self):
        with self.kept_site() as root:
            bp.ADDED_PATH.unlink()
            self.assertIn("::warning::", self.run_pages(root, self.rows(self.FIRST, self.SECOND), "2026-12-29"))
            self.assertNotIn("added-dates", (root / "index.html").read_text(encoding="utf-8"))
            self.assertFalse(bp.ADDED_PATH.exists())

    def test_check_mode_keeps_the_days(self):
        with self.kept_site() as root:
            self.run_pages(root, self.rows((1786, "Third", "https://third.de")), "2026-12-29", "--check")
            self.assertEqual(bp.read_added(bp.ADDED_PATH), self.KEPT)


class TestRepositoryFiles(unittest.TestCase):
    def test_index_html_has_the_markers(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        for start, end in ((bp.BLOCK_START, bp.BLOCK_END), (bp.META_START, bp.META_END),
                           (bp.FILTERS_START, bp.FILTERS_END), (bp.DATES_START, bp.DATES_END)):
            with self.subTest(marker=start):
                self.assertEqual(index.count(start), 1)
                self.assertEqual(index.count(end), 1)
                self.assertLess(index.index(start), index.index(end))
        self.assertLess(index.index(bp.META_END), index.index("</head>"), "the description belongs in <head>")

    def test_index_html_filter_settings_are_current(self):
        index = (ROOT / "index.html").read_bytes().decode("utf-8")
        current = bp.replace_block(index, bp.filters_block(bp.load_settings()), bp.FILTERS_START, bp.FILTERS_END)
        self.assertEqual(current, index, "bot/pages.yaml or bot/taxonomy.yaml changed: run "
                                         "python3 bot/scripts/build_pages.py --filters-only")
        self.assertLess(index.index(bp.FILTERS_END), index.index('<script src="script.js">'),
                        "script.js reads the filter settings, so they must come before it")

    def test_index_html_dates_are_current(self):
        index = (ROOT / "index.html").read_bytes().decode("utf-8")
        added = bp.read_added(bp.ADDED_PATH)
        self.assertGreater(min(added), bp.LAST_UNDATED_ID)
        self.assertEqual(bp.replace_block(index, bp.dates_block(added), bp.DATES_START, bp.DATES_END), index,
                         "index.html does not have the dates of bot/pages/added.jsonl: run the pages workflow")
        self.assertLess(index.index(bp.DATES_END), index.index('<script src="script.js">'),
                        "script.js reads the dates, so they must come before it")

    def test_home_description_fits_in_search_results(self):
        settings = bp.load_settings()
        longest = settings.home_description.replace("{companies}", bp.at_least(99_999))
        self.assertGreater(len(longest), 50)
        self.assertLessEqual(len(longest), bp.DESCRIPTION_MAX, "shorten home_description in bot/pages.yaml")

    def test_index_html_points_search_engines_to_the_site(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://internerasmus.com/">', index)
        self.assertRegex(index, r'<meta name="description" content="[^"]{50,}">')

    def test_workflow_commits_the_generated_files(self):
        workflow = (ROOT / ".github/workflows/internerasmus-pages.yml").read_text(encoding="utf-8")
        self.assertIn("python3 bot/scripts/build_pages.py", workflow)
        self.assertIn("git add -A internships sitemap.xml robots.txt index.html README.md bot/pages\n", workflow)
        self.assertNotIn("skip netlify", workflow.lower(), "the pages commit must reach Netlify")

    def test_readme_links(self):
        """The README has the markers, and its links to the site, its images and the issue forms exist."""
        readme = (ROOT / "README.md").read_bytes().decode("utf-8")
        self.assertEqual(readme.count(bp.README_START), 1)
        self.assertEqual(readme.count(bp.README_END), 1)
        self.assertLess(readme.index(bp.README_START), readme.index(bp.README_END))
        pages = re.findall(r"\]\(https://internerasmus\.com/(internships/[^)]+)\)", readme)
        self.assertGreater(len(pages), 20)
        files = [f"{path}index.html" for path in pages]
        files += re.findall(r"\]\((\.github/[^)]+)\)", readme)
        files += [f".github/ISSUE_TEMPLATE/{name}" for name in re.findall(r"/issues/new\?template=([^)]+)\)", readme)]
        for path in files:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file())

    def test_issue_forms(self):
        """GitHub ignores a form with a missing key or a repeated id, without an error on the page."""
        forms = [p for p in (ROOT / ".github/ISSUE_TEMPLATE").glob("*.yml") if p.name != "config.yml"]
        self.assertTrue(forms)
        for path in forms:
            with self.subTest(form=path.name):
                form = load_yaml(path)
                for key in ("name", "description", "body"):
                    self.assertTrue(form.get(key), key)
                ids = [field["id"] for field in form["body"]]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(field["attributes"].get("label") for field in form["body"]))


def _filter_logic() -> str:
    source = (ROOT / "script.js").read_text(encoding="utf-8")
    start, end = source.find("// filter-logic:start"), source.find("// filter-logic:end")
    if start < 0 or end < start:
        raise AssertionError("script.js: the filter-logic:start / filter-logic:end markers are missing")
    return source[start:end]


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class TestMainPageFilter(unittest.TestCase):
    """The field and country filters of the main page (script.js) find the same companies as these pages."""

    SYNTHETIC = [  # whole-value phrases ("=X"), exclusions and requires, which pages.yaml may use later
        {"slug": "art", "name": "Art", "categories": ["=ART", "FINE ARTS"], "tags": ["=PRINT", "SCULPTURE"],
         "exclude": ["=ART GALLERY", "ART DIRECTION"], "requires": []},
        {"slug": "gallery", "name": "Gallery", "categories": ["GALLERY"], "tags": ["LIGHT", "=ART"],
         "exclude": [], "requires": ["art"]},
        {"slug": "media", "name": "Media", "categories": ["MEDIA", "=ART GALLERY"], "tags": ["ART DIRECTION"],
         "exclude": ["SOCIAL MEDIA"], "requires": []},
    ]

    def run_js(self, payload: dict) -> dict:
        code = _filter_logic() + """
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const real = prepareFilterSettings(input.settings);
const synthetic = prepareFilterSettings({fields: input.synthetic, countries: [], countrySpellings: []});
process.stdout.write(JSON.stringify({
  fields: input.fields.map(c => matchFields(c[0], c[1], real)),
  synthetic: input.fields.map(c => matchFields(c[0], c[1], synthetic)),
  countries: input.countries.map(l => findCountries(l, real)),
  names: input.names.map(displayName),
  upper: input.upper.map(titleCaseName),
  search: input.search.map(searchKey),
}));
"""
        result = subprocess.run(["node", "-e", code], input=json.dumps(payload), capture_output=True,
                                text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_same_fields_countries_and_names(self):
        settings = bp.load_settings()
        index = (ROOT / "index.html").read_bytes().decode("utf-8")
        fields = [(c, []) for c in SITE_CATEGORIES + list(load_taxonomy()["categories"])]
        fields += [(r["category"], bp.split_values(r.get("subcategory")) + bp.split_values(r.get("subcategory2")))
                   for r in sample_rows()]
        fields += [
            ("Engineering, Business", ["Hardware", "Electronics"]), ("DESIGN", ["Brand Strategy"]),
            ("ENGINEERING", ["Management"]), ("ENGINEERING", ["Energy Management"]), ("ART GALLERY", ["Lighting"]),
            ("ENGINEERING", ["Market Research"]), ("DESIGN", ["UX Research"]), ("ENGINEERING", ["Photonics"]),
            ("ENGINEERING", ["Maintenance"]), ("DIGITAL MEDIA", []), ("Élelmiszer, Engineering", ["Ölçüm"]),
            ("ART", []), ("ART GALLERY", []), ("Art, Design", ["Print", "Lighting"]), ("ART GALLERY, ART", ["PRINT"]),
            ("Modern Art", ["Print", "Social Media"]), ("MEDIA", ["Art Direction", "Sculpture"]), ("", []),
        ]
        countries = ["Berlin, Germany, International", "UK, International", "Brno, Czech Republic",
                     "Istanbul, Türkiye", "Istanbul, Turkey", "Santa Clara, CA, USA, International", "",
                     "München, Deutschland", "Wien, Österreich", "Zürich, Schweiz", "Den Haag, The Netherlands",
                     "Rotterdam, Holland", "Göteborg, Sverige", "Cluj-Napoca, România", "Skopje, Macedonia",
                     "Belfast, Northern Ireland, UK", "Berlin, Germany & Vienna, Austria", "Αθήνα, Ελλάδα",
                     "London, U.K.", "Germanyx", "Dublin, Republic of Ireland"]
        names = {
            "Azoty Group": "Azoty Group", "WAGO GmbH & Co. KG": "WAGO", "Hecker Poland sp. z o.o.": "Hecker Poland",
            "Expansio Sp Z O O": "Expansio", "Super Micro Computer, BV": "Super Micro Computer",
            "SHOOT’n’POST (Tonbüro GmbH)": "SHOOT’n’POST (Tonbüro)", "Sigma Elektrik San. ve Tic. A.S.": "Sigma Elektrik",
            "greenboatsolutions UG (haftungsbeschränkt)": "greenboatsolutions",
            "Fraunhofer-Gesellschaft e.V.": "Fraunhofer-Gesellschaft", "ASML": "ASML", "AG": "AG",
            "SAS Institute": "SAS Institute", "Reiner Lemoine Institut gGmbH (RLI)": "Reiner Lemoine Institut gGmbH (RLI)",
            "  Mentor   GmbH ": "Mentor", "": "",
        }
        upper = {"AZOTY GROUP": "Azoty Group", "2N TELEKOMUNIKACE": "2N Telekomunikace", "ABB": "ABB",
                 "UNIVERSITY OF TWENTE": "University of Twente", "SZCZOT-MET": "Szczot-Met",
                 "Mixed Case": "Mixed Case"}
        search = {"München": "munchen", "ŁÓDŹ": "lodz", "Straße": "strasse", "İstanbul": "istanbul"}

        out = self.run_js({"settings": filter_settings(index), "synthetic": self.SYNTHETIC,
                           "fields": fields, "countries": countries, "names": list(names),
                           "upper": list(upper), "search": list(search)})

        synthetic = [bp.Field(slug=f["slug"], name=f["name"], title=f["name"], phrase=f["name"],
                              categories=[bp.compile_phrase(x) for x in f["categories"]],
                              tags=[bp.compile_phrase(x) for x in f["tags"]],
                              exclude=[bp.compile_phrase(x) for x in f["exclude"]], requires=f["requires"])
                     for f in self.SYNTHETIC]
        for (category, tags), got, got_synthetic in zip(fields, out["fields"], out["synthetic"]):
            with self.subTest(category=category, tags=tags):
                self.assertEqual(got, bp.match_fields(category, tags, settings.fields))
                self.assertEqual(got_synthetic, bp.match_fields(category, tags, synthetic))
        self.assertTrue(any(out["synthetic"]), "the synthetic fields should match something")
        for location, got in zip(countries, out["countries"]):
            with self.subTest(location=location):
                self.assertEqual(got, bp.find_countries(location, settings))
        self.assertEqual(out["names"], list(names.values()))
        self.assertEqual(out["upper"], list(upper.values()))
        self.assertEqual(out["search"], list(search.values()))


if __name__ == "__main__":
    unittest.main()
