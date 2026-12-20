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
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bot" / "scripts"))

import build_pages as bp  # noqa: E402
from common import load_taxonomy  # noqa: E402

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

    def test_index_without_markers_is_left_alone(self):
        plain = "<!DOCTYPE html>\r\n<html><body></body></html>"
        with site(plain) as root:
            _, result = build(root, sample_rows())
            self.assertTrue(result.index_missing_markers)
            self.assertTrue(result.meta_missing_markers)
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


class TestRepositoryFiles(unittest.TestCase):
    def test_index_html_has_the_markers(self):
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        for start, end in ((bp.BLOCK_START, bp.BLOCK_END), (bp.META_START, bp.META_END)):
            with self.subTest(marker=start):
                self.assertEqual(index.count(start), 1)
                self.assertEqual(index.count(end), 1)
                self.assertLess(index.index(start), index.index(end))
        self.assertLess(index.index(bp.META_END), index.index("</head>"), "the description belongs in <head>")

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
        self.assertIn("git add -A internships sitemap.xml robots.txt index.html", workflow)
        self.assertNotIn("skip netlify", workflow.lower(), "the pages commit must reach Netlify")


if __name__ == "__main__":
    unittest.main()
