"""Tests for the deterministic parts of the bot (no network, no AI).

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "bot" / "scripts"
sys.path.insert(0, str(SCRIPTS))

LIVE = [
    {"id": 1, "company": "Phoenix Contact GmbH & Co. KG", "location": "Blomberg, Germany", "category": "ENGINEERING",
     "subcategory": "Electrical", "subcategory2": "Industrial", "link": "https://www.phoenixcontact.com"},
    {"id": 2, "company": "Acme Labs", "location": "Eindhoven, Netherlands", "category": "ENGINEERING, SOFTWARE",
     "subcategory": "Robotics", "subcategory2": "Machine Vision", "link": "https://www.hightechcampus.com/acme"},
    {"id": 3, "company": "Studio Norte", "location": "Porto, Portugal", "category": "DESIGN",
     "subcategory": "Graphic Design", "subcategory2": "Branding", "link": "https://studionorte.pt"},
] + [{"id": 10 + i, "company": f"Filler {i}", "location": "Berlin, Germany", "category": "BUSINESS",
      "link": f"https://filler{i}.de"} for i in range(120)]

GOOD = {
    "company": "Brno Vision Systems",
    "location": "Brno, Czech Republic",
    "category": "engineering, software",
    "subcategory": "machine vision, automation",
    "subcategory2": "quality inspection",
    "description": "Develops machine-vision systems for quality inspection in automotive and electronics factories",
    "requirements": "Suitable for electrical engineering or computer science students interested in computer vision.",
    "contacts": "info@brnovision.cz, jan.novak@brnovision.cz, +420 541 123 456",
    "link": "https://brnovision.cz",
    "evidence_url": "https://brnovision.cz/kontakt",
    "source_url": "https://techpark.example/companies",
    "confidence": "high",
}


class Env:
    """Temporary work/state/runs folders shared by the scripts through environment variables."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.work, self.state, self.runs = base / "work", base / "state", base / "runs"
        for p in (self.work, self.state, self.runs):
            p.mkdir()
        (self.work / "live.json").write_text(json.dumps(LIVE), encoding="utf-8")
        (self.state / "sources.yaml").write_text(
            "sources:\n- url: https://techpark.example/companies\n  name: Tech Park\n  country: Czechia\n"
            "  sector: Technology\n  status: todo\n", encoding="utf-8")
        self.env = dict(os.environ, BOT_WORK_DIR=str(self.work), BOT_STATE_DIR=str(self.state),
                        BOT_RUNS_DIR=str(self.runs), BOT_RUN_ID="test-run", PYTHONPATH=str(SCRIPTS))
        for key in ("SHEET_BOT_TOKEN", "BOT_MAX_NEW", "GOOGLE_SERVICE_ACCOUNT_JSON", "SHEET_SPREADSHEET_URL",
                    "BOT_COLLECT_ONLY", "GITHUB_RUN_NUMBER"):
            self.env.pop(key, None)

    def run(self, script, *args, check=True):
        res = subprocess.run([sys.executable, str(SCRIPTS / script), *args], env=self.env, cwd=ROOT,
                             capture_output=True, text=True)
        if check and res.returncode != 0:
            raise AssertionError(f"{script} {args} failed:\n{res.stdout}\n{res.stderr}")
        return res

    def close(self):
        self.tmp.cleanup()


class TestCommon(unittest.TestCase):
    def test_name_key_strips_legal_forms(self):
        from common import name_key
        self.assertEqual(name_key("Phoenix Contact GmbH & Co. KG"), name_key("PHOENIX CONTACT"))
        self.assertEqual(name_key("Acme sp. z o.o."), "acme")
        self.assertEqual(name_key("Škoda Auto a.s."), "skodaauto")
        self.assertEqual(name_key("Nexperia B.V."), "nexperia")

    def test_registrable_domain(self):
        from common import registrable_domain
        self.assertEqual(registrable_domain("https://www.phoenixcontact.com/en/"), "phoenixcontact.com")
        self.assertEqual(registrable_domain("https://shop.bbc.co.uk/x"), "bbc.co.uk")
        self.assertEqual(registrable_domain("jobs.example.com.tr"), "example.com.tr")

    def test_role_email(self):
        from common import is_role_email
        for e in ("info@x.de", "jobs-berlin@x.de", "hr@x.de", "karriere@x.de", "office.vienna@x.at"):
            self.assertTrue(is_role_email(e), e)
        for e in ("michael.smith@x.de", "j.doe@x.com", "hilary@x.de"):
            self.assertFalse(is_role_email(e), e)


class TestValidate(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        os.environ["BOT_WORK_DIR"] = str(self.e.work)
        os.environ["BOT_STATE_DIR"] = str(self.e.state)

    def tearDown(self):
        os.environ.pop("BOT_WORK_DIR", None)
        os.environ.pop("BOT_STATE_DIR", None)
        self.e.close()

    def check(self, row, mode="review"):
        import importlib
        import common
        import validate
        importlib.reload(common)
        importlib.reload(validate)
        cfg = common.load_config()
        cfg["publish_mode"] = mode
        return validate.check_row(row, common.load_taxonomy(), cfg, common.blocked_domains())

    def test_good_row_is_cleaned(self):
        r = self.check(dict(GOOD))
        self.assertEqual(r.errors, [])
        self.assertEqual(r.out["location"], "Brno, Czechia")
        self.assertEqual(r.out["category"], "ENGINEERING, SOFTWARE")
        self.assertEqual(r.out["subcategory"], "Machine Vision, Automation")
        self.assertTrue(r.out["description"].endswith("."))
        self.assertEqual(r.out["contacts"], "info@brnovision.cz, +420 541 123 456")
        self.assertTrue(any("personal-looking" in w for w in r.warnings))

    def test_html_and_quotes_are_removed(self):
        row = dict(GOOD, company='Brno <b>Vision</b> "Systems"', description=GOOD["description"] + " <script>x</script>")
        r = self.check(row)
        for value in r.out.values():
            self.assertNotIn("<", value)
            self.assertNotIn(">", value)
            self.assertNotIn('"', value)

    def test_script_urls_rejected(self):
        r = self.check(dict(GOOD, link="javascript:alert(1)"))
        self.assertTrue(r.errors)

    def test_directory_link_rejected(self):
        r = self.check(dict(GOOD, link="https://www.hightechcampus.com/companies/brno"))
        self.assertTrue(any("directory" in e for e in r.errors))
        r = self.check(dict(GOOD, link="https://techpark.example/companies/brno"))
        self.assertTrue(any("directory" in e for e in r.errors))

    def test_contacts_need_evidence(self):
        r = self.check(dict(GOOD, evidence_url=""))
        self.assertEqual(r.out["contacts"], "")

    def test_location_needs_allowed_country_and_city(self):
        self.assertTrue(self.check(dict(GOOD, location="Boston, USA")).errors)
        self.assertTrue(self.check(dict(GOOD, location="Czechia")).errors)

    def test_unknown_category_dropped(self):
        r = self.check(dict(GOOD, category="SPACE PIRACY"))
        self.assertTrue(any("category" in e for e in r.errors))

    def test_low_confidence_goes_to_the_collection_in_both_modes(self):
        # publish.py moves only high and medium rows from the collection to the site
        self.assertEqual(self.check(dict(GOOD, confidence="low"), mode="review").errors, [])
        self.assertEqual(self.check(dict(GOOD, confidence="low"), mode="live").errors, [])

    def test_skip_row(self):
        r = self.check({"company": "Gone GmbH", "skip": True, "notes": "Website down"})
        self.assertIn("skipped by agent: Website down", r.errors)

    def test_gate_end_to_end(self):
        e = self.e
        enriched = e.work / "enriched"
        enriched.mkdir()
        dup = dict(GOOD, company="Phoenix Contact", link="https://www.phoenixcontact.com/cz")
        bad = dict(GOOD, company="No City Ltd", location="Spain", link="https://nocity.es")
        second = dict(GOOD, company="Valencia Robotics", location="Valencia, España", link="https://valenciarobotics.es",
                      contacts="hola@valenciarobotics.es", evidence_url="https://valenciarobotics.es/contacto",
                      confidence="medium")
        (enriched / "batch-1.json").write_text(json.dumps([GOOD, dup, bad]), encoding="utf-8")
        (enriched / "batch-2.json").write_text(json.dumps([second, {"company": "Dead Co", "skip": True}]), encoding="utf-8")
        e.run("validate.py", "gate")
        valid = [json.loads(x) for x in (e.work / "validated.jsonl").read_text().splitlines()]
        rejected = [json.loads(x) for x in (e.work / "rejected.jsonl").read_text().splitlines()]
        self.assertEqual([v["company"] for v in valid], ["Brno Vision Systems", "Valencia Robotics"])
        self.assertEqual(valid[1]["location"], "Valencia, Spain")
        reasons = {r["company"]: " ".join(r["errors"]) for r in rejected}
        self.assertIn("already known", reasons["Phoenix Contact"])
        self.assertIn("city", reasons["No City Ltd"])
        self.assertIn("skipped", reasons["Dead Co"])

        # The checker can veto an accepted row and replace another.
        fixed = [{"company": "Valencia Robotics", "skip": True, "notes": "Not a real office"},
                 dict(bad, location="Madrid, Spain")]
        (e.work / "fixed.json").write_text(json.dumps(fixed), encoding="utf-8")
        e.run("validate.py", "gate")
        valid = [json.loads(x)["company"] for x in (e.work / "validated.jsonl").read_text().splitlines()]
        self.assertEqual(valid, ["Brno Vision Systems", "No City Ltd"])

    def test_gate_respects_limit(self):
        e = self.e
        (e.work / "enriched").mkdir()
        rows = [dict(GOOD, company=f"Company {chr(65 + i)} Works", link=f"https://company{i}.cz") for i in range(5)]
        (e.work / "enriched" / "batch-1.json").write_text(json.dumps(rows), encoding="utf-8")
        e.env["BOT_MAX_NEW"] = "3"
        e.run("validate.py", "gate")
        self.assertEqual(len((e.work / "validated.jsonl").read_text().splitlines()), 3)
        self.assertIn("per-run limit", (e.work / "rejected.jsonl").read_text())


class TestBacklogAndFinalize(unittest.TestCase):
    def setUp(self):
        self.e = Env()

    def tearDown(self):
        self.e.close()

    def test_backlog_dedupes_and_take_writes_batches(self):
        e = self.e
        harvest = e.work / "harvest.jsonl"
        items = [{"company": "Acme Labs B.V.", "website": "https://acme.example"},          # on the site by name
                 {"company": "Studio Nord", "website": "https://studionorte.pt/about"},    # on the site by domain
                 {"company": "New One", "website": "https://newone.cz"},
                 {"company": "New One s.r.o.", "website": ""},                              # duplicate in batch
                 {"company": "Directory Linked", "website": "https://techpark.example/x"}]  # source domain dropped
        harvest.write_text("\n".join(json.dumps(i) for i in items), encoding="utf-8")
        out = e.run("backlog.py", "add", "--file", str(harvest), "--country", "Czechia").stdout
        self.assertIn("added 2", out)
        rows = [json.loads(x) for x in (e.state / "backlog.jsonl").read_text().splitlines()]
        self.assertEqual([r["company"] for r in rows], ["New One", "Directory Linked"])
        self.assertEqual(rows[1]["website"], "")
        e.run("backlog.py", "take", "2", "--batches", "2")
        self.assertTrue((e.work / "queue-1.jsonl").exists())
        self.assertTrue((e.work / "queue-2.jsonl").exists())

    def test_take_puts_focus_fields_first_and_plentiful_fields_last(self):
        e = self.e
        (e.state / "sources.yaml").write_text(
            "sources:\n"
            "- {url: 'https://softpark.example/members', name: Soft Park, country: Spain, sector: 'Technology, Software', status: done}\n"
            "- {url: 'https://arquitectos.example/directorio', name: Architects, country: Spain, sector: ARCHITECTURE, status: done}\n"
            "- {url: 'https://cluster.example/', name: Cluster, country: Spain, sector: Engineering, status: done}\n",
            encoding="utf-8")
        rows = [("Soft One", "https://softpark.example/members?page=2", "Spain"),
                ("Engineering One", "https://cluster.example/list", "Spain"),
                ("Studio Arq", "https://arquitectos.example/directorio/page/3", "Spain"),
                ("Studio Elsewhere", "https://arquitectos.example/directorio", "Germany")]
        (e.state / "backlog.jsonl").write_text("".join(
            json.dumps({"company": c, "website": f"https://{c.lower().replace(' ', '')}.example", "source_url": u,
                        "country_hint": k, "added": "2026-12-22"}) + "\n" for c, u, k in rows), encoding="utf-8")
        e.run("backlog.py", "take", "4", "--batches", "1")
        taken = [json.loads(x)["company"] for x in (e.work / "queue-1.jsonl").read_text().splitlines()]
        # Spain is a priority country: its architecture studio first, the software company last
        self.assertEqual(taken, ["Studio Arq", "Engineering One", "Studio Elsewhere", "Soft One"])

    def test_finalize_records_seen_and_trims_backlog(self):
        e = self.e
        (e.state / "backlog.jsonl").write_text(json.dumps({"company": "Brno Vision Systems", "website": ""}) + "\n" +
                                               json.dumps({"company": "Later Co", "website": "https://later.cz"}) + "\n")
        (e.work / "validated.jsonl").write_text(json.dumps(dict(GOOD, company="Brno Vision Systems", confidence="high",
                                                                location="Brno, Czechia", category="ENGINEERING")) + "\n")
        (e.work / "rejected.jsonl").write_text("")
        (e.work / "publish_result.json").write_text(json.dumps({"ok": True, "added": ["Brno Vision Systems"], "skipped": []}))
        e.run("finalize.py")
        seen = (e.state / "seen.jsonl").read_text()
        self.assertIn("Brno Vision Systems", seen)
        backlog = (e.state / "backlog.jsonl").read_text()
        self.assertNotIn("Brno Vision", backlog)
        self.assertIn("Later Co", backlog)
        report = list(e.runs.glob("*.md"))[0].read_text()
        self.assertIn("Brno Vision Systems", report)

    def test_finalize_reports_clock_minutes_and_refused_calls(self):
        e = self.e
        (e.work / "transcript.jsonl").write_text(json.dumps({"type": "result", "num_turns": 3, "duration_ms": 30000}) + "\n")
        (e.work / "agents_meta.json").write_text(json.dumps({
            "status": "success", "turns": 10, "cost_usd": 0.76, "minutes": 4.7, "refused_total": 1,
            "refused": [{"tool": "Bash", "call": "python3 bot/scripts/sources.py add --notes `x` | tail"}]}))
        e.run("finalize.py")
        report = list(e.runs.glob("*.md"))[0].read_text()
        self.assertIn("10 tur, 4.7 dk, maliyet ~0.76 $", report)
        self.assertIn("## İzin verilmeyen komutlar", report)
        self.assertIn("- Bash: `python3 bot/scripts/sources.py add --notes 'x' | tail`", report)

    def test_finalize_keeps_the_first_report_of_the_day(self):
        e = self.e
        e.run("finalize.py")
        e.run("finalize.py")
        names = {p.name for p in e.runs.glob("*.md")}
        day = next(n for n in names if not n.endswith("-2.md"))[:-3]
        self.assertEqual(names, {f"{day}.md", f"{day}-2.md"})

    def test_finalize_prints_agent_text_as_plain_text(self):
        """A line starting with '::' in the Actions log would be read as a workflow command."""
        e = self.e
        note = "4 companies accepted\n::warning::text from the agent"
        (e.work / "summary.md").write_text(note, encoding="utf-8")
        out = e.run("finalize.py").stdout
        self.assertIn("\n ::warning::text from the agent", out)
        self.assertNotIn("\n::", out)
        self.assertIn(note, list(e.runs.glob("*.md"))[0].read_text(encoding="utf-8"))

    def test_finalize_dry_run_marks_nothing(self):
        e = self.e
        (e.work / "validated.jsonl").write_text(json.dumps(dict(GOOD, location="Brno, Czechia")) + "\n")
        (e.work / "publish_result.json").write_text(json.dumps({"ok": True, "dry_run": True, "added": ["Brno Vision Systems"]}))
        e.run("finalize.py")
        self.assertFalse((e.state / "seen.jsonl").exists() and (e.state / "seen.jsonl").read_text().strip())

    def test_publish_without_token_is_dry_run(self):
        e = self.e
        (e.work / "validated.jsonl").write_text(json.dumps(dict(GOOD, location="Brno, Czechia")) + "\n")
        out = e.run("publish.py", "append").stdout
        self.assertIn("dry run", out)
        self.assertTrue(json.loads((e.work / "publish_result.json").read_text())["dry_run"])


class TestPageParsing(unittest.TestCase):
    HTML = b"""<html lang="cs"><head><title>Brno Vision Systems</title>
    <meta name="description" content="Machine vision for factories">
    <script type="application/ld+json">{"@type":"Organization","name":"Brno Vision Systems",
      "address":{"streetAddress":"Technicka 12","postalCode":"616 00","addressLocality":"Brno","addressCountry":"CZ"}}</script>
    </head><body>
    <nav><a href="/kontakt">Kontakt</a> <a href="/kariera">Kariera</a> <a href="https://linkedin.com/company/x">in</a></nav>
    <p>Write to info [at] brnovision.cz or <a href="mailto:jobs@brnovision.cz">jobs</a>.</p>
    <p>Tel: +420 541 123 456</p><p>Technicka 12, 616 00 Brno</p>
    <img src="logo@2x.png"><script>var x = "ignore@me.js";</script>
    </body></html>"""

    def test_extracts_contacts(self):
        import page
        soup = page.soup_of(self.HTML)
        info = page.meta(soup)
        self.assertEqual(info["title"], "Brno Vision Systems")
        self.assertEqual(page.ld_addresses(soup)[0]["city"], "Brno")
        text = page.page_text(page.soup_of(self.HTML))
        emails = page.emails_in(page.soup_of(self.HTML), text)
        self.assertIn("info@brnovision.cz", emails)
        self.assertIn("jobs@brnovision.cz", emails)
        self.assertFalse(any(e.endswith(".png") or e.endswith(".js") for e in emails))
        self.assertIn("+420 541 123 456", page.phones_in(page.soup_of(self.HTML), text))
        self.assertTrue(any("616 00 Brno" in a for a in page.address_lines(text)))

    def test_refuses_private_addresses(self):
        import page
        for url in ("http://127.0.0.1/", "http://localhost/", "file:///etc/passwd", "http://169.254.169.254/latest"):
            with self.assertRaises(page.FetchError):
                page.check_public(url)


class TestPageSeveralUrls(unittest.TestCase):
    """Agents may not write shell loops, so page.py reads several URLs in one call."""

    def run_page(self, *argv, budget=None):
        import contextlib
        import io
        from unittest import mock
        import page

        def fake_fetch(url):
            if "down" in url:
                raise page.FetchError("connection refused")
            name = url.split("//")[1].split(".")[0]
            return url, f"<html><head><title>{name}</title></head><body><p>{name} " .encode() + b"x" * 5000 + b"</p></body></html>", "text/html"

        out = io.StringIO()
        with mock.patch.object(page, "fetch", fake_fetch), mock.patch.object(sys, "argv", ["page.py", *argv]), \
                mock.patch.object(page, "MULTI_BUDGET", page.MULTI_BUDGET if budget is None else budget), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = page.main()
        return code, out.getvalue()

    def test_several_urls_in_one_call(self):
        code, out = self.run_page("https://alpha.example", "https://down.example", "beta.example")
        self.assertEqual(code, 0, "one page failing must not fail the whole call")
        self.assertIn("=== https://alpha.example", out)
        self.assertIn("=== https://down.example\nFETCH FAILED: connection refused", out)
        self.assertIn("=== https://beta.example", out)
        self.assertIn("Title: beta", out)
        self.assertIn("[truncated:", out, "several pages are cut to 2,500 characters each")
        part = out.split("=== https://alpha.example")[1].split("=== ")[0]
        self.assertLess(len(part), 3000)

    def test_one_url_works_as_before(self):
        code, out = self.run_page("https://alpha.example")
        self.assertEqual(code, 0)
        self.assertNotIn("===", out)
        self.assertGreater(len(out), 5000)
        self.assertEqual(self.run_page("https://down.example")[0], 3)

    def test_limits(self):
        self.assertEqual(self.run_page("https://down.example", "https://down2.example")[0], 3)
        with self.assertRaises(SystemExit):
            self.run_page(*[f"https://s{i}.example" for i in range(6)])
        code, out = self.run_page("https://alpha.example", "https://beta.example", budget=-1)
        self.assertEqual(code, 0)
        self.assertIn("Title: alpha", out)
        self.assertIn("=== https://beta.example\nNOT READ (time limit)", out)


class TestHarvestHelpers(unittest.TestCase):
    def test_name_from_generic_link(self):
        import harvest
        self.assertEqual(harvest.name_from("Read more", "https://park.cz/companies/acme-robotics/"), "Acme Robotics")
        self.assertEqual(harvest.name_from("Acme Robotics s.r.o.", "https://park.cz/x"), "Acme Robotics s.r.o.")

    def test_best_website_prefers_company_domain(self):
        import harvest
        html = b"""<a href="https://facebook.com/acme">fb</a><a href="https://partner.com">Partner</a>
                   <a href="https://www.acme-robotics.cz/">www.acme-robotics.cz</a>"""
        site = harvest.best_website("https://park.cz/companies/acme", html, "Acme Robotics", {"park.cz"})
        self.assertEqual(site, "https://www.acme-robotics.cz/")


class TestPrepareRun(unittest.TestCase):
    def test_agents_and_prompt(self):
        e = Env()
        try:
            e.run("prepare_run.py")
            agents = json.loads((e.work / "agents.json").read_text())
            self.assertEqual(sorted(agents), ["checker", "enricher", "fixer", "harvester", "scout"])
            self.assertIn("Write", agents["fixer"]["tools"])
            self.assertIn("Write", agents["scout"]["tools"])
            for a in agents.values():
                self.assertEqual(a["permissionMode"], "dontAsk")
                self.assertTrue(a["prompt"])
            prompt = (e.work / "prompt.md").read_text()
            self.assertNotIn("{{", prompt)
            # no company in Spain, Italy, France or Ireland yet: the first three priority countries,
            # then the first low-coverage country
            self.assertIn("Focus countries for this run: Spain, Italy, France, Czechia\n", prompt)
            self.assertIn("Country with few companies in this run's focus: Czechia\n", prompt)
            self.assertIn("Focus field this run makes sure has sources: ARCHITECTURE\n", prompt)
            self.assertIn("- Czechia has no `todo` or `partial` source: ask for 2 sources there", prompt)
            self.assertIn("Focus fields: ARCHITECTURE, DESIGN, CREATIVE, MEDIA", prompt)
            self.assertIn("Fields the site already has plenty of: SOFTWARE", prompt)
            self.assertIn("fix-queue-N.jsonl", prompt)
            self.assertIn("BOT_MAX_TURNS", (e.work / "run.env").read_text())
        finally:
            e.close()


class TestImportArtifact(unittest.TestCase):
    def test_only_known_files_are_imported(self):
        e = Env()
        try:
            art = Path(e.tmp.name) / "artifact"
            (art / "work" / "enriched").mkdir(parents=True)
            (art / "state").mkdir()
            (art / "work" / "enriched" / "batch-1.json").write_text("[]")
            (art / "work" / "agents_meta.json").write_text('{"minutes": 4.7}')
            (art / "work" / "evil.sh").write_text("rm -rf /")
            (art / "state" / "backlog.jsonl").write_text('{"company": "X", "website": "https://x.cz", "extra": 1}\nnot json\n')
            (art / "state" / "sources.yaml").write_text("sources:\n- url: https://a.cz\n  name: A\n  status: todo\n  injected: yes\n")
            e.run("import_artifact.py", str(art))
            self.assertTrue((e.work / "enriched" / "batch-1.json").exists())
            self.assertTrue((e.work / "agents_meta.json").exists())
            self.assertFalse((e.work / "evil.sh").exists())
            backlog = [json.loads(x) for x in (e.state / "backlog.jsonl").read_text().splitlines()]
            self.assertEqual(backlog, [{"company": "X", "website": "https://x.cz", "profile_url": "", "source_url": "",
                                        "country_hint": "", "added": ""}])
            self.assertNotIn("injected", (e.state / "sources.yaml").read_text())
        finally:
            e.close()



class TestSourcesImport(unittest.TestCase):
    """The scout adds sources from a JSON file, so free text never goes through the shell."""

    def setUp(self):
        self.e = Env()

    def tearDown(self):
        self.e.close()

    def test_import_adds_new_sources(self):
        e = self.e
        items = [
            {"url": "https://park.example/companies", "name": 'Park "A" & Co; $(x)', "country": "Spain",
             "sector": "Technology", "est": "120", "notes": "links /companies/<slug>/; ?page=2 | JS: no"},
            {"url": "https://techpark.example/companies/", "name": "Tech Park", "country": "Czechia",
             "sector": "Technology"},
            {"url": "https://x.example", "name": "", "country": "Spain", "sector": "Tech"},
            "not an object",
        ]
        path = e.work / "new-sources.json"
        path.write_text(json.dumps(items), encoding="utf-8")
        out = e.run("sources.py", "import", str(path)).stdout
        self.assertIn('added: Park "A" & Co; $(x) https://park.example/companies', out)
        self.assertIn("already listed: https://techpark.example/companies/", out)
        self.assertIn("item 3: missing name, skipped", out)
        self.assertIn("item 4: not a JSON object, skipped", out)
        self.assertIn("1 new source(s) saved", out)
        import yaml
        sources = yaml.safe_load((e.state / "sources.yaml").read_text(encoding="utf-8"))["sources"]
        self.assertEqual(len(sources), 2)
        self.assertEqual(sources[1]["status"], "todo")
        self.assertEqual(sources[1]["estimated_companies"], 120)
        self.assertEqual(sources[1]["notes"], "links /companies/<slug>/; ?page=2 | JS: no")

    def test_import_refuses_files_outside_work(self):
        outside = Path(self.e.tmp.name) / "elsewhere.json"
        outside.write_text("[]", encoding="utf-8")
        res = self.e.run("sources.py", "import", str(outside), check=False)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("refusing path outside", res.stdout + res.stderr)


class TestAgentLog(unittest.TestCase):
    def test_clock_minutes_and_refused_calls(self):
        e = Env()
        try:
            events = [
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {
                    "command": "python3 bot/scripts/sources.py add --url https://a.example --notes \"x | y\""}}]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": True,
                                                          "content": "Permission to use Bash has been denied."}]}},
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t2", "name": "Bash",
                                                               "input": {"command": "python3 bot/scripts/page.py 'https://b.example'"}}]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t2", "is_error": True,
                                                          "content": [{"type": "text", "text": "HTTP 404 for https://b.example"}]}]}},
                {"type": "result", "subtype": "success", "num_turns": 10, "total_cost_usd": 0.76, "duration_ms": 30000,
                 "result": "4 companies accepted\n::error::text from the agent",
                 "permission_denials": [{"tool_name": "Bash", "tool_use_id": "t1", "tool_input": {"command": "same call"}},
                                        {"tool_name": "WebFetch", "tool_use_id": "t3", "tool_input": {"url": "https://c.example"}}]},
            ]
            (e.work / "transcript.jsonl").write_text("\n".join(json.dumps(ev) for ev in events) + "\nnot json\n")
            out = e.run("agent_log.py", "1000", "1282").stdout
            meta = json.loads((e.work / "agents_meta.json").read_text())
            self.assertEqual((meta["minutes"], meta["turns"], meta["cost_usd"]), (4.7, 10, 0.76))
            self.assertEqual([(r["tool"], r["call"]) for r in meta["refused"]], [
                ("Bash", 'python3 bot/scripts/sources.py add --url https://a.example --notes "x | y"'),
                ("WebFetch", "https://c.example")])
            self.assertIn("result: success, turns 10, cost $0.76, 4.7 min", out)
            self.assertIn("::warning::2 tool call(s) were refused", out)
            self.assertNotIn("\n::error::", out)  # agent text cannot become a workflow command
        finally:
            e.close()


class TestCollection(unittest.TestCase):
    """Runs in a row until the Claude usage limit (Run workflow with "rounds" above 1)."""

    def meta_for(self, result, stderr="", exit_code=None):
        e = Env()
        try:
            (e.work / "transcript.jsonl").write_text(json.dumps(dict(type="result", **result)) + "\n")
            (e.work / "claude-stderr.log").write_text(stderr)
            e.run("agent_log.py", "1000", "1100", *([] if exit_code is None else [str(exit_code)]))
            meta = json.loads((e.work / "agents_meta.json").read_text())
            outputs = e.run("agent_log.py", "--outputs").stdout
            return meta, outputs
        finally:
            e.close()

    def test_usage_limit_is_recognised(self):
        meta, outputs = self.meta_for({"subtype": "success", "is_error": True,
                                       "result": "Claude AI usage limit reached|1766400000"})
        self.assertEqual((meta["limited"], meta["weekly_limit"]), (True, False))
        self.assertEqual(outputs.split(), ["limited=true", "weekly=false"])
        meta, outputs = self.meta_for({"subtype": "error_during_execution", "is_error": True, "result": ""},
                                      stderr="Weekly limit reached - resets Dec 28, 9am")
        self.assertEqual((meta["limited"], meta["weekly_limit"]), (True, True))
        self.assertEqual(outputs.split(), ["limited=true", "weekly=true"])

    def test_current_limit_messages_are_recognised(self):
        # what Claude Code said when the 5-hour limit stopped a run on 2026-12-22
        five_hours = "You've hit your 5-hour limit · resets 2:20pm (UTC)"
        meta, outputs = self.meta_for({"subtype": "success", "is_error": True, "result": five_hours}, exit_code=1)
        self.assertEqual((meta["limited"], meta["weekly_limit"]), (True, False))
        self.assertEqual(outputs.split(), ["limited=true", "weekly=false"])
        meta, _ = self.meta_for({"subtype": "success", "is_error": True,
                                 "result": "You've hit your weekly limit · resets Dec 29, 9am (UTC)"}, exit_code=1)
        self.assertEqual((meta["limited"], meta["weekly_limit"]), (True, True))
        meta, _ = self.meta_for({"subtype": "success", "is_error": True, "result": "5-hour limit reached ∙ resets 2pm"})
        self.assertTrue(meta["limited"])
        # Claude Code exited with an error although the result event does not say so
        meta, _ = self.meta_for({"subtype": "success", "is_error": False, "result": five_hours}, exit_code=1)
        self.assertTrue(meta["limited"], "a non-zero exit code means the run did not end normally")
        meta, _ = self.meta_for({"subtype": "success", "is_error": False, "result": five_hours}, exit_code=0)
        self.assertFalse(meta["limited"], "a run that ended normally is never limited")

    def test_normal_run_is_not_limited(self):
        meta, outputs = self.meta_for({"subtype": "success", "is_error": False,
                                       "result": "2 rows were over the per-run limit; usage limit not reached"})
        self.assertFalse(meta["limited"])
        self.assertEqual(outputs.split(), ["limited=false", "weekly=false"])
        meta, _ = self.meta_for({"subtype": "error_max_turns", "is_error": True, "result": "max turns"})
        self.assertFalse(meta["limited"], "another failure is not a usage limit")
        meta, _ = self.meta_for({"subtype": "success", "is_error": False,
                                 "result": "Stopped when the queue hit your per-run limit of 30 companies"}, exit_code=0)
        self.assertFalse(meta["limited"])

    def test_outputs_without_a_run(self):
        e = Env()
        try:
            self.assertEqual(e.run("agent_log.py", "--outputs").stdout.split(), ["limited=false", "weekly=false"])
        finally:
            e.close()

    def test_found_companies_are_listed_for_the_excel_file(self):
        e = Env()
        try:
            (e.work / "validated.jsonl").write_text(json.dumps(dict(GOOD, location="Brno, Czechia")) + "\n")
            (e.work / "publish_result.json").write_text(json.dumps(
                {"ok": True, "mode": "review", "added": ["Brno Vision Systems"], "skipped": []}))
            (e.state / "seen.jsonl").write_text(
                json.dumps({"company": "Studio Norte", "link": "https://studionorte.pt", "status": "live",
                            "run_id": "1", "date": "2026-12-21"}) + "\n" +
                json.dumps({"company": "Acme Labs", "link": "x", "status": "rejected", "run_id": "1"}) + "\n")
            out = e.run("export_rows.py").stdout
            rows = [json.loads(line[len("excel-row "):]) for line in out.splitlines() if line.startswith("excel-row ")]
            self.assertEqual([(r["kind"], r["company"]) for r in rows],
                             [("new", "Brno Vision Systems"), ("site", "Studio Norte")])
            self.assertEqual(rows[0]["contacts"], GOOD["contacts"])
            self.assertEqual((rows[1]["site_id"], rows[1]["date"], rows[1]["location"]), ("3", "2026-12-21", "Porto, Portugal"))
            self.assertIn("::group::", out)
            (e.work / "publish_result.json").write_text(json.dumps({"ok": True, "dry_run": True, "added": ["Brno Vision Systems"]}))
            self.assertNotIn("excel-row", e.run("export_rows.py").stdout)
        finally:
            e.close()

    def next_run(self, tmp, **env):
        """Run bot/next_run.sh with fake gh and claude commands; return (dispatched inputs, output)."""
        bin_dir = Path(tmp) / "bin"
        bin_dir.mkdir(exist_ok=True)
        (bin_dir / "gh").write_text('#!/bin/sh\n'
                                    'case "$*" in *contents/bot/config.yaml*)\n'
                                    '  if [ -n "$FAKE_CONFIG_FILE" ]; then cat "$FAKE_CONFIG_FILE"; else printf "%b" "$FAKE_CONFIG"; fi\n'
                                    '  exit 0 ;;\nesac\n'
                                    'echo "$@" >> "$FAKE_DIR/gh.log"\n'
                                    'case "$*" in *contents/*) [ -n "$MAIN_HAS_ROUNDS" ] && echo "      rounds:" ;; esac\n'
                                    'exit 0\n')
        (bin_dir / "claude").write_text('#!/bin/sh\ncat "$FAKE_DIR/probe.json"\nexit "${PROBE_EXIT:-0}"\n')
        for f in bin_dir.iterdir():
            f.chmod(0o755)
        (Path(tmp) / "gh.log").write_text("")
        base = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_DIR": tmp, "REPO": "owner/repo", "WAIT_SECONDS": "0",
                "CHECKS": "2", "AGENTS_RESULT": "success", "PUBLISH_RESULT": "success", "LIMITED": "false",
                "WEEKLY": "false", "MAX_NEW": "", "FAKE_CONFIG": "collection_stop_at_limit: false\n"}
        res = subprocess.run(["bash", str(ROOT / "bot" / "next_run.sh")], env=dict(base, **env),
                             capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr)
        return (Path(tmp) / "gh.log").read_text(), res.stdout

    def test_next_run_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp) / "probe.json"
            probe.write_text('{"type": "result", "is_error": false, "result": "OK"}')
            gh, _ = self.next_run(tmp, ROUNDS="5")
            self.assertIn("inputs[rounds]=4", gh)
            self.assertIn("internerasmus-bot.yml/dispatches -f ref=main", gh)
            # started from a branch before the merge: stay on the branch; after the merge: main
            gh, _ = self.next_run(tmp, ROUNDS="5", REF="claude/x")
            self.assertIn("-f ref=claude/x", gh)
            gh, _ = self.next_run(tmp, ROUNDS="5", REF="claude/x", MAIN_HAS_ROUNDS="1")
            self.assertIn("dispatches -f ref=main", gh)
            gh, out = self.next_run(tmp, ROUNDS="1")
            self.assertEqual(gh, "", "the last run starts nothing")
            gh, out = self.next_run(tmp, ROUNDS="5", AGENTS_RESULT="failure")
            self.assertEqual(gh, "", "a failed run ends the collection")
            self.assertIn("::warning::", out)
            gh, out = self.next_run(tmp, ROUNDS="5", PUBLISH_RESULT="failure")
            self.assertEqual(gh, "")
            gh, out = self.next_run(tmp, ROUNDS="5", LIMITED="true", WEEKLY="true")
            self.assertEqual(gh, "", "the weekly limit ends the collection")
            # the usage limit: wait, check, then go on once it has reset (even if the agents job failed)
            gh, out = self.next_run(tmp, ROUNDS="3", LIMITED="true", AGENTS_RESULT="failure")
            self.assertIn("inputs[rounds]=2", gh)
            probe.write_text('{"type": "result", "is_error": true, "result": "Claude AI usage limit reached|1766400000"}')
            gh, out = self.next_run(tmp, ROUNDS="3", LIMITED="true")
            self.assertEqual(gh, "", "still limited after every check")
            self.assertIn("has not reset after 2 checks", out)
            probe.write_text('{"type": "result", "is_error": true, "result": "Weekly limit reached"}')
            gh, out = self.next_run(tmp, ROUNDS="3", LIMITED="true")
            self.assertEqual(gh, "")
            self.assertIn("weekly", out)
            # the check's reply looks normal but Claude Code exited with an error: not reset yet
            probe.write_text('{"type": "result", "is_error": false, "result": "You\'ve hit your 5-hour limit"}')
            gh, out = self.next_run(tmp, ROUNDS="3", LIMITED="true", PROBE_EXIT="1")
            self.assertEqual(gh, "", "an error exit is not a reset")
            probe.write_text('{"type": "result", "is_error": false, "result": "OK"}')
            gh, out = self.next_run(tmp, ROUNDS="3", LIMITED="true", PROBE_EXIT="0")
            self.assertIn("inputs[rounds]=2", gh)

    def test_next_run_can_end_the_collection_at_the_first_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "probe.json").write_text('{"type": "result", "is_error": false, "result": "OK"}')
            stop = "max_new_companies_per_run: 30\ncollection_stop_at_limit: true  # owner\n"
            gh, out = self.next_run(tmp, ROUNDS="5", LIMITED="true", AGENTS_RESULT="failure", FAKE_CONFIG=stop)
            self.assertEqual(gh, "", "the limit ends the collection, nothing waits for the reset")
            self.assertIn("collection_stop_at_limit", out)
            self.assertNotIn("Check 1 of", out)
            # without a limit the collection goes on
            gh, _ = self.next_run(tmp, ROUNDS="5", FAKE_CONFIG=stop)
            self.assertIn("inputs[rounds]=4", gh)
            # changed on main while a run waits for the reset: it ends after the wait, before the check
            (Path(tmp) / "bin" / "sleep").write_text(
                '#!/bin/sh\nprintf "collection_stop_at_limit: true\\n" > "$FAKE_DIR/config.yaml"\n')
            (Path(tmp) / "bin" / "sleep").chmod(0o755)
            (Path(tmp) / "config.yaml").write_text("collection_stop_at_limit: false\n")
            gh, out = self.next_run(tmp, ROUNDS="5", LIMITED="true", FAKE_CONFIG_FILE=str(Path(tmp) / "config.yaml"))
            self.assertEqual(gh, "")
            self.assertIn("Check 1 of 2", out)
            self.assertIn("collection_stop_at_limit", out)
        # the owner's setting is in the config file
        self.assertRegex((ROOT / "bot" / "config.yaml").read_text(), r"(?m)^collection_stop_at_limit: (true|false)$")

    def test_workflow_runs_a_collection(self):
        import yaml
        wf = yaml.safe_load((ROOT / ".github" / "workflows" / "internerasmus-bot.yml").read_text())
        on = wf.get("on", wf.get(True))
        self.assertEqual(on["workflow_dispatch"]["inputs"]["rounds"]["type"], "number")
        jobs = wf["jobs"]
        self.assertEqual(jobs["agents"]["outputs"]["limited"], "${{ steps.meta.outputs.limited }}")
        run_step = next(s for s in jobs["agents"]["steps"] if s.get("run") == "bash bot/run_agents.sh")
        self.assertIn("inputs.rounds > 0", run_step["env"]["BOT_UPKEEP"])
        nxt = jobs["next"]
        self.assertEqual(nxt["needs"], ["agents", "publish"])
        for part in ("!cancelled()", "!inputs.dry_run", "inputs.rounds > 1"):
            self.assertIn(part, nxt["if"], "a cancelled run or a test run must not start another")
        self.assertEqual(nxt["permissions"], {"actions": "write", "contents": "read"})
        self.assertEqual(nxt["steps"][-1]["run"], "bash bot/next_run.sh")
        export = [s for s in jobs["publish"]["steps"] if s.get("run") == "python3 bot/scripts/export_rows.py"]
        self.assertEqual(len(export), 1)
        self.assertIn('BOT_UPKEEP:-1}" = "0"', (ROOT / "bot" / "run_agents.sh").read_text())
        # a collection run only collects: nothing new goes to the site
        append = next(s for s in jobs["publish"]["steps"] if s.get("run") == "python3 bot/scripts/publish.py append")
        self.assertEqual(append["env"]["BOT_COLLECT_ONLY"], "${{ inputs.rounds > 0 && '1' || '0' }}")
        # collection runs do not stop the weekly run
        self.assertIn("deneme|toplama", jobs["guard"]["steps"][0]["run"])
        # a run that started on the pull request branch saves its memory to main once the branch is merged
        save = next(s for s in jobs["publish"]["steps"] if s.get("name") == "Save the bot's memory to the repository")
        self.assertIn('grep -q "rounds:"', save["run"])
        self.assertIn('git push origin "HEAD:$target"', save["run"])

    def test_service_account_key_only_reaches_the_publish_steps(self):
        import yaml
        text = (ROOT / ".github" / "workflows" / "internerasmus-bot.yml").read_text()
        wf = yaml.safe_load(text)
        holders = []
        for name, job in wf["jobs"].items():
            for step in job.get("steps", []):
                if "GOOGLE_SERVICE_ACCOUNT_JSON" in json.dumps(step):
                    holders.append((name, step.get("run")))
        self.assertEqual(holders, [("publish", "python3 bot/scripts/publish.py append"),
                                   ("publish", "python3 bot/scripts/publish.py update")])
        self.assertNotIn("GOOGLE_SERVICE_ACCOUNT_JSON", json.dumps(wf["jobs"]["agents"]))

    def test_pages_are_not_rebuilt_after_a_collection_run(self):
        import yaml
        wf = yaml.safe_load((ROOT / ".github" / "workflows" / "internerasmus-pages.yml").read_text())
        self.assertIn("(toplama", wf["jobs"]["pages"]["if"])
        group = wf["concurrency"]["group"]
        self.assertIn("(toplama", group)
        self.assertIn("'internerasmus-bot'", group, "other runs still wait for the bot")
        self.assertIn("github.run_id", group, "an idle run must not cancel the collection's next run")


class TestCommandSandbox(unittest.TestCase):
    """The agents must never run on GitHub Actions without Claude Code's command sandbox."""

    def test_workflow_installs_bubblewrap_and_socat(self):
        import yaml
        wf = yaml.safe_load((ROOT / ".github" / "workflows" / "internerasmus-bot.yml").read_text())
        runs = " ".join(step.get("run", "") for step in wf["jobs"]["agents"]["steps"])
        self.assertRegex(runs, r"apt-get install[^\n]*\bbubblewrap\b")
        self.assertRegex(runs, r"apt-get install[^\n]*\bsocat\b")

    def test_late_scheduled_run_does_not_run_twice(self):
        import yaml
        wf = yaml.safe_load((ROOT / ".github" / "workflows" / "internerasmus-bot.yml").read_text())
        jobs = wf["jobs"]
        self.assertEqual(jobs["agents"]["needs"], "guard")
        self.assertIn("needs.guard.outputs.skip != 'true'", jobs["agents"]["if"])
        self.assertIn("needs.agents.result != 'skipped'", jobs["publish"]["if"])
        guard = jobs["guard"]["steps"][0]["run"]
        self.assertIn('[ "$EVENT" = "schedule" ]', guard)
        self.assertIn("|| others=0", guard, "a failed check must not stop the weekly run")
        self.assertIn("deneme", wf["run-name"], "test runs must be recognisable in the run list")

    def test_agents_may_call_helper_scripts_by_absolute_path(self):
        script = (ROOT / "bot" / "run_agents.sh").read_text()
        self.assertIn('"Bash(python3 bot/scripts/$script.py *)" "Bash(python3 $PWD/bot/scripts/$script.py *)"', script)
        for name in ("page", "harvest", "sources", "backlog", "stats", "validate", "upkeep"):
            self.assertTrue((ROOT / "bot" / "scripts" / f"{name}.py").exists(), name)

    def test_run_agents_stops_on_ci_without_sandbox(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            # A PATH with only what the script needs before its sandbox check: no bwrap, no socat.
            for tool in ("bash", "dirname", "python3"):
                os.symlink(shutil.which(tool), Path(tmp) / tool)
            env = {"PATH": tmp, "HOME": tmp, "GITHUB_ACTIONS": "true",
                   "CLAUDE_CODE_OAUTH_TOKEN": "test-token-not-real", "BOT_MAX_NEW": "1"}
            res = subprocess.run([str(Path(tmp) / "bash"), str(ROOT / "bot" / "run_agents.sh")],
                                 cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("command sandbox is not usable", res.stdout)
        self.assertNotIn("Starting agents", res.stdout)


if __name__ == "__main__":
    unittest.main()
