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
        self.env.pop("SHEET_BOT_TOKEN", None)
        self.env.pop("BOT_MAX_NEW", None)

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

    def test_low_confidence_only_in_review_mode(self):
        self.assertEqual(self.check(dict(GOOD, confidence="low"), mode="review").errors, [])
        self.assertTrue(self.check(dict(GOOD, confidence="low"), mode="live").errors)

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
            # no company in Spain, Italy, France or Ireland yet: the first three priority countries
            self.assertIn("Focus countries for this run: Spain, Italy, France", prompt)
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
