"""Tests for the upkeep of companies already on the site (bot/scripts/upkeep.py). No network, no AI.

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "bot" / "scripts"
sys.path.insert(0, str(SCRIPTS))

LIVE = [
    {"id": 1, "company": "Beeliners", "location": "Eindhoven, Netherlands",
     "link": "https://hightechcampus.com/companies/beeliners/"},
    {"id": 2, "company": "Fresk Digital", "location": "Utrecht, Netherlands",
     "link": "https://dutchdigitalagencies.com/leden/fresk-digital/"},
    {"id": 3, "company": "Syntplant Sp Z O O", "location": "Poznań, Poland",
     "link": "https://ppnt.poznan.pl/en/strefa-firm/syntplant-sp-z-o-o/"},
    {"id": 4, "company": "A-Switch GmbH", "location": "Germany", "link": "[Link Not Found]"},
    {"id": 5, "company": "Studio Norte", "location": "Porto, Portugal", "link": "https://studionorte.pt"},
    {"id": 6, "company": "Phoenix Contact", "location": "Blomberg, Germany", "link": "https://www.phoenixcontact.com",
     "contacts": "info@phoenixcontact.com, +49 5235 300"},
    {"id": 7, "company": "Azitek", "location": "Porto, Portugal",
     "link": "https://uptec.up.pt/en/community/companies/azitek"},
    {"id": 8, "company": "Metric4", "location": "Porto, Portugal", "link": "https://www.metric4.io"},
] + [{"id": 100 + i, "company": f"Filler {i}", "location": "Berlin, Germany", "link": f"https://filler{i}.de",
      "contacts": f"info@filler{i}.de"} for i in range(110)]

PROFILES = {
    # High Tech Campus: "Learn more" next to the company's site
    "https://hightechcampus.com/companies/beeliners/": b"""<html><head><title>Beeliners</title></head><body>
        <header><a href="https://www.linkedin.com/company/htc">LinkedIn</a></header>
        <main><h1>Beeliners</h1><a href="https://beeliners.nl/">Learn more</a>
        <a href="mailto:info@hightechcampus.com">info@hightechcampus.com</a></main>
        <footer><a href="https://www.eitdigital.eu/">Partner</a></footer></body></html>""",
    # Poznan park: only the park's own contacts and footer links
    "https://ppnt.poznan.pl/en/strefa-firm/syntplant-sp-z-o-o/": b"""<html><body><main><h1>SyntPlant sp. z o.o.</h1>
        <a href="mailto:ppnt@ppnt.poznan.pl">ppnt@ppnt.poznan.pl</a>
        <a href="https://european-union.europa.eu/index_pl">European Union</a></main>
        <footer><a href="https://two-colours.com/?utm_source=x">Made by</a></footer></body></html>""",
    # UPTEC: the link text is the domain; the web agency's credit sits in the footer
    "https://uptec.up.pt/en/community/companies/azitek": b"""<html><body><main><h1>Azitek</h1>
        <a href="https://azitek.io">azitek.io</a></main>
        <footer><a href="https://v-a.studio/">V-A Studio</a></footer></body></html>""",
}
SITES = {
    "https://beeliners.nl/": b"<html><head><title>Beeliners | Smart beehives</title></head><body>Welcome</body></html>",
    "https://azitek.io/": b"<html><head><title>Home</title></head><body><h1>AZITEK</h1>Asset tracking.</body></html>",
}
CONTACTS = {
    "https://beeliners.nl/": {
        "url": "https://beeliners.nl/",
        "emails": [
            {"email": "privacy@beeliners.nl", "role_mailbox": True, "same_domain": True, "source": "https://beeliners.nl/privacy"},
            {"email": "info@beeliners.nl", "role_mailbox": True, "same_domain": True, "source": "https://beeliners.nl/contact"},
            {"email": "jobs@beeliners.nl", "role_mailbox": True, "same_domain": True, "source": "https://beeliners.nl/careers"},
            {"email": "jan.devries@beeliners.nl", "role_mailbox": False, "same_domain": True, "source": "https://beeliners.nl/contact"},
            {"email": "info@hightechcampus.com", "role_mailbox": True, "same_domain": False, "source": "https://beeliners.nl/"},
        ],
        "phones": [{"phone": "+31 40 123 4567", "source": "https://beeliners.nl/careers", "tel_link": True},
                   {"phone": "+31 40 765 4321", "source": "https://beeliners.nl/contact", "tel_link": False}],
        "careers_links": [{"text": "Careers", "url": "https://beeliners.nl/careers"}],
        "errors": [],
    },
    "https://studionorte.pt": {
        "url": "https://studionorte.pt/",
        "emails": [{"email": "hello@studionorte.pt", "role_mailbox": True, "same_domain": True,
                    "source": "https://studionorte.pt/contact"}],
        "phones": [], "careers_links": [], "errors": [],
    },
    "https://azitek.io/": {"url": "https://azitek.io/", "emails": [], "phones": [], "careers_links": [], "errors": []},
}


class Env:
    """Temporary work/state/runs folders, and the bot modules reloaded to use them."""

    def __init__(self, live=LIVE):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.work, self.state, self.runs = base / "work", base / "state", base / "runs"
        for p in (self.work, self.state, self.runs):
            p.mkdir()
        (self.work / "live.json").write_text(json.dumps(live), encoding="utf-8")
        (self.state / "sources.yaml").write_text("sources: []\n", encoding="utf-8")
        self.saved = {k: os.environ.get(k) for k in ("BOT_WORK_DIR", "BOT_STATE_DIR", "BOT_RUNS_DIR",
                                                     "BOT_RUN_ID", "SHEET_BOT_TOKEN", "GITHUB_RUN_NUMBER")}
        os.environ.update(BOT_WORK_DIR=str(self.work), BOT_STATE_DIR=str(self.state), BOT_RUNS_DIR=str(self.runs),
                          BOT_RUN_ID="test-run")
        os.environ.pop("SHEET_BOT_TOKEN", None)
        os.environ.pop("GITHUB_RUN_NUMBER", None)
        self.m = {}
        for name in ("common", "page", "validate", "stats", "upkeep", "publish", "finalize"):
            self.m[name] = importlib.reload(importlib.import_module(name))

    def close(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for name in self.m:  # back to the default folders for other tests
            importlib.reload(self.m[name])
        self.tmp.cleanup()


def fake_fetch(page):
    def fetch(url):
        if url in PROFILES:
            return url, PROFILES[url], "text/html"
        if url in SITES:
            return url, SITES[url], "text/html; charset=utf-8"
        raise page.FetchError(f"robots.txt does not allow {url}")
    return fetch


def fake_contact_info(page):
    def contact_info(url, max_pages=4, first=None):
        if url in CONTACTS:
            return CONTACTS[url]
        raise page.FetchError(f"HTTP 403 for {url}")
    return contact_info


class UpkeepCase(unittest.TestCase):
    def setUp(self):
        self.e = Env()
        self.u = self.e.m["upkeep"]
        self.page = self.e.m["page"]

    def tearDown(self):
        self.e.close()

    def run_auto(self):
        self.page.fetch = fake_fetch(self.page)
        self.page.contact_info = fake_contact_info(self.page)
        self.u.cmd_auto(argparse.Namespace(max_minutes=5, workers=2, force=False))
        return json.loads((self.e.work / "updates" / "auto.json").read_text())


class TestBlockedLinks(UpkeepCase):
    def test_host_entries_block_only_that_host(self):
        blocked = {"uptec.up.pt", "hightechcampus.com", "linkedin.com"}
        is_blocked = self.e.m["common"].is_blocked_link
        self.assertTrue(is_blocked("https://uptec.up.pt/en/community/companies/azitek", blocked))
        self.assertTrue(is_blocked("https://www.hightechcampus.com/companies/x/", blocked))
        self.assertTrue(is_blocked("https://nl.linkedin.com/company/x", blocked))
        self.assertFalse(is_blocked("https://www.fe.up.pt/", blocked))
        self.assertFalse(is_blocked("https://beeliners.nl/", blocked))

    def test_validate_rejects_park_subdomain_links(self):
        v = self.e.m["validate"]
        row = {"company": "Azitek", "location": "Porto, Portugal", "category": "ENGINEERING",
               "description": "Develops indoor asset tracking systems for hospitals and factories.",
               "link": "https://uptec.up.pt/en/community/companies/azitek", "confidence": "high"}
        res = v.check_row(row, self.e.m["common"].load_taxonomy(), {}, self.e.m["common"].blocked_domains())
        self.assertTrue(any("directory" in err for err in res.errors), res.errors)


class TestPlan(UpkeepCase):
    def test_rows_are_split_by_what_they_need(self):
        cfg = {"upkeep_links_per_run": 80, "upkeep_contacts_per_run": 80}
        plan = self.u.plan(self.e.m["common"].load_live(), cfg, self.e.m["common"].blocked_domains())
        self.assertEqual([r["id"] for r in plan["links"]], [1, 2, 3, 7])
        self.assertEqual([r["id"] for r in plan["contacts"]], [5, 8])
        self.assertEqual([r["id"] for r in plan["agent"]], [4])

    def test_log_and_pending_decide_what_is_tried_again(self):
        common = self.e.m["common"]
        old = "2020-01-01"
        common.write_jsonl(self.e.state / "upkeep.jsonl", [
            {"id": 1, "field": "link", "result": "updated", "date": common.today()},
            {"id": 2, "field": "link", "result": "auto_failed", "date": common.today()},
            {"id": 3, "field": "link", "result": "not_found", "date": old},
            {"id": 5, "field": "contacts", "result": "not_found", "date": common.today()},
            {"id": 8, "field": "contacts", "result": "conflict", "date": old},
        ])
        common.write_jsonl(self.e.state / "pending_updates.jsonl", [{"id": 7, "link": "https://azitek.io/"}])
        cfg = {"upkeep_links_per_run": 1, "upkeep_contacts_per_run": 80}
        plan = self.u.plan(common.load_live(), cfg, common.blocked_domains())
        self.assertEqual([r["id"] for r in plan["links"]], [3])  # 1 done, 2 waits for the agent, 7 pending
        self.assertEqual([r["id"] for r in plan["agent"]], [4, 2])
        self.assertEqual(plan["contacts"], [])  # 5 tried recently, 8 changed by hand


class TestFindingWebsites(UpkeepCase):
    def test_profile_pages(self):
        blocked = self.e.m["common"].blocked_domains()
        cands = self.u.website_candidates
        best = cands("https://hightechcampus.com/companies/beeliners/",
                     PROFILES["https://hightechcampus.com/companies/beeliners/"], "Beeliners", blocked)
        self.assertEqual(best[0]["url"], "https://beeliners.nl/")
        self.assertNotIn("https://www.eitdigital.eu/", [c["url"] for c in best])  # footer link
        dda = b"""<main><a href="https://www.white.nl/nl/?utm_source=dda&utm_medium=website">Ga naar website</a>
                  <a href="https://white.nl/nl/projecten/tefaf/">Lees meer op onze site</a>
                  <a href="https://www.datocms-assets.com/1/privacy.pdf">Privacy beleid</a></main>"""
        best = cands("https://dutchdigitalagencies.com/leden/white/", dda, "WHITE Digital Agency", blocked)
        self.assertEqual(best[0]["url"], "https://www.white.nl/nl/")
        photo = b"""<main><a href="https://www.polkagalerie.com/">Website</a><a href="http://@ambidexter.xyz">Instagram</a>
                    <a href="http://ArtnSoul%20ArtnSoul">Facebook</a></main>"""
        best = [c for c in cands("https://photolondon.org/exhibitors/2026-2/polka-galerie/", photo, "POLKA GALERIE", blocked)
                if c["score"] >= 2]
        self.assertEqual([c["url"] for c in best], ["https://www.polkagalerie.com/"])
        uptec = cands("https://uptec.up.pt/en/community/companies/azitek",
                      PROFILES["https://uptec.up.pt/en/community/companies/azitek"], "Azitek", blocked)
        self.assertEqual([c["url"] for c in uptec], ["https://azitek.io/"])
        ppnt = cands("https://ppnt.poznan.pl/en/strefa-firm/syntplant-sp-z-o-o/",
                     PROFILES["https://ppnt.poznan.pl/en/strefa-firm/syntplant-sp-z-o-o/"], "Syntplant Sp Z O O", blocked)
        self.assertEqual([c for c in ppnt if c["score"] >= 2], [])

    def test_site_must_name_the_company(self):
        names = self.u.site_names_company
        self.assertTrue(names("Beeliners", "https://beeliners.nl/", SITES["https://beeliners.nl/"])[0])
        self.assertTrue(names("Azitek", "https://azitek.io/", SITES["https://azitek.io/"])[0])
        parked = b"<html><head><title>beeliners.nl</title></head><body>This domain is for sale!</body></html>"
        self.assertFalse(names("Beeliners", "https://beeliners.nl/", parked)[0])
        other = b"<html><head><title>EIT Digital</title></head><body>Europe's innovation network</body></html>"
        self.assertFalse(names("28DIGITAL", "https://www.eitdigital.eu/", other)[0])

    def test_find_website_checks_the_site(self):
        page = self.page
        fetch = fake_fetch(page)
        blocked = self.e.m["common"].blocked_domains()
        found, reason, first = self.u.find_website(LIVE[0], fetch, blocked)
        self.assertEqual(found["link"], "https://beeliners.nl/")
        self.assertEqual(found["confidence"], "high")
        self.assertEqual(first[0], "https://beeliners.nl/")
        found, reason, _ = self.u.find_website(LIVE[2], fetch, blocked)
        self.assertIsNone(found)
        self.assertIn("no website", reason)
        found, reason, _ = self.u.find_website(LIVE[1], fetch, blocked)
        self.assertIsNone(found)
        self.assertIn("could not be read", reason)

        def redirecting(url):
            if url in PROFILES:
                return url, PROFILES[url], "text/html"
            return "https://www.bigcorp-group.com/", b"<title>Beeliners is now part of BigCorp</title>", "text/html"
        found, reason, _ = self.u.find_website(LIVE[0], redirecting, blocked)
        self.assertIsNone(found)
        self.assertIn("redirects to bigcorp-group.com", reason)


class TestContacts(UpkeepCase):
    def test_careers_mailbox_first_and_only_on_own_domain(self):
        picked = self.u.pick_contacts(CONTACTS["https://beeliners.nl/"], "https://beeliners.nl/")
        self.assertEqual(picked["contacts"], "jobs@beeliners.nl, info@beeliners.nl, +31 40 123 4567")
        self.assertEqual(picked["evidence_url"], "https://beeliners.nl/careers")
        self.assertEqual(picked["careers_url"], "https://beeliners.nl/careers")

    def test_mailbox_rank(self):
        rank = self.u.mailbox_rank
        self.assertEqual(rank("jobs@x.nl"), 0)
        self.assertEqual(rank("hr@x.nl"), 0)
        self.assertEqual(rank("karriere@x.de"), 0)
        self.assertEqual(rank("info@x.nl"), 1)
        self.assertEqual(rank("kontakt@x.pl"), 1)
        for bad in ("privacy@x.nl", "datenschutz@x.de", "sales@x.nl", "support@x.nl", "postmaster@x.nl", "webshop@x.nl"):
            self.assertIsNone(rank(bad), bad)

    def test_nothing_usable(self):
        info = {"emails": [{"email": "info@other.com", "source": "https://x.nl/"}], "phones": [], "careers_links": []}
        self.assertIsNone(self.u.pick_contacts(info, "https://x.nl/"))


class TestAuto(UpkeepCase):
    def test_auto_run(self):
        updates = self.run_auto()
        by_id = {u["id"]: u for u in updates}
        self.assertEqual(sorted(by_id), [1, 5, 7])
        self.assertEqual(by_id[1]["link"], "https://beeliners.nl/")
        self.assertEqual(by_id[1]["contacts"], "jobs@beeliners.nl, info@beeliners.nl, +31 40 123 4567")
        self.assertEqual(by_id[5]["contacts"], "hello@studionorte.pt")
        self.assertNotIn("link", by_id[5])
        self.assertEqual(by_id[7]["link"], "https://azitek.io/")
        self.assertNotIn("contacts", by_id[7])
        misses = {(m["id"], m["field"]) for m in self.e.m["common"].read_jsonl(self.e.work / "upkeep_misses.jsonl")}
        self.assertEqual(misses, {(2, "link"), (3, "link"), (7, "contacts"), (8, "contacts")})
        queue = self.e.m["common"].read_jsonl(self.e.work / "fix-queue-1.jsonl")
        self.assertEqual([q["id"] for q in queue], [4, 2, 3])
        self.assertEqual(queue[0]["needs"], ["link", "contacts"])
        summary = json.loads((self.e.work / "upkeep_summary.json").read_text())
        self.assertEqual((summary["links_found"], summary["contacts_found"]), (2, 2))
        self.assertEqual(summary["fix_queues"][0].split("/")[-1], "fix-queue-1.jsonl")
        # a second call in the same run does nothing
        self.page.fetch = None
        self.assertEqual(self.u.cmd_auto(argparse.Namespace(max_minutes=5, workers=2, force=False)), 0)


class TestGate(UpkeepCase):
    def check(self, raw):
        return self.u.Checker().check(raw)

    def test_rules(self):
        out, errors, _ = self.check({"id": 1, "company": "Beeliners BV", "link": "https://beeliners.nl/?ref=htc",
                                     "contacts": "jobs@beeliners.nl", "evidence_url": "https://beeliners.nl/careers",
                                     "confidence": "high"})
        self.assertEqual(errors, [])
        self.assertEqual((out["link"], out["contacts"]), ("https://beeliners.nl/", "jobs@beeliners.nl"))
        self.assertEqual(out["old_link"], "https://hightechcampus.com/companies/beeliners/")
        self.assertEqual(out["company"], "Beeliners")
        cases = [
            ({"id": 999, "company": "X", "link": "https://x.nl", "confidence": "high"}, "not on the site"),
            ({"id": 1, "company": "Other Company", "link": "https://x.nl", "confidence": "high"}, "does not match"),
            ({"id": 1, "company": "Beeliners", "skip": True, "notes": "no website"}, "not found"),
            ({"id": 1, "company": "Beeliners", "link": "https://www.linkedin.com/company/beeliners", "confidence": "high"},
             "directory or social"),
            ({"id": 1, "company": "Beeliners", "link": "https://studionorte.pt/", "confidence": "high"},
             "another company"),
            ({"id": 1, "company": "Beeliners", "link": "https://beeliners.nl/", "confidence": "low"}, "confidence low"),
            ({"id": 6, "company": "Phoenix Contact", "contacts": "jobs@phoenixcontact.com",
              "evidence_url": "https://www.phoenixcontact.com/jobs", "confidence": "high"}, "nothing to change"),
            ({"id": 5, "company": "Studio Norte", "link": "https://studio-norte.com", "confidence": "high"},
             "nothing to change"),
        ]
        for raw, expected in cases:
            with self.subTest(expected=expected):
                _, errors, _ = self.check(raw)
                self.assertTrue(any(expected in e for e in errors), errors)

    def test_contacts_are_cleaned(self):
        out, errors, warnings = self.check({
            "id": 5, "company": "Studio Norte", "contacts": "hello@studionorte.pt, ana.silva@studionorte.pt, "
            "info@gmail.com, +351 22 000 0000", "evidence_url": "https://studionorte.pt/contact", "confidence": "medium"})
        self.assertEqual(errors, [])
        self.assertEqual(out["contacts"], "hello@studionorte.pt, +351 22 000 0000")
        self.assertEqual(len(warnings), 2)
        out, errors, warnings = self.check({"id": 5, "company": "Studio Norte", "contacts": "hello@studionorte.pt",
                                            "evidence_url": "https://www.facebook.com/studionorte", "confidence": "high"})
        self.assertIn("nothing to change", errors[0])
        # contacts are never written next to a directory link
        out, errors, warnings = self.check({"id": 2, "company": "Fresk Digital", "contacts": "info@fresk.digital",
                                            "evidence_url": "https://fresk.digital/contact", "confidence": "high"})
        self.assertIn("nothing to change", errors[0])

    def test_gate_merges_files_and_pending(self):
        common = self.e.m["common"]
        self.run_auto()
        (self.e.work / "updates" / "batch-1.json").write_text(json.dumps([
            {"id": 2, "company": "Fresk Digital", "link": "https://fresk.digital/", "contacts": "info@fresk.digital",
             "evidence_url": "https://fresk.digital/contact", "confidence": "high", "notes": "From the DDA page."},
            {"id": 3, "company": "Syntplant Sp Z O O", "skip": True, "notes": "No website found"},
            {"id": 4, "company": "A-Switch GmbH", "link": "https://www.a-switch.de", "contacts": "max.mustermann@a-switch.de",
             "evidence_url": "https://www.a-switch.de/impressum", "confidence": "medium"},
        ]))
        common.write_jsonl(self.e.state / "pending_updates.jsonl", [
            {"id": 8, "company": "Metric4", "contacts": "info@metric4.io", "evidence_url": "https://www.metric4.io/contact",
             "confidence": "high", "method": "auto"}])
        self.u.cmd_gate(None)
        valid = {v["id"]: v for v in common.read_jsonl(self.e.work / "updates_validated.jsonl")}
        self.assertEqual(sorted(valid), [1, 2, 4, 5, 7, 8])
        self.assertEqual(valid[4]["contacts"], "")
        self.assertEqual(valid[4]["link"], "https://www.a-switch.de/")
        rejected = common.read_jsonl(self.e.work / "updates_rejected.jsonl")
        self.assertEqual([(r["id"], r.get("kind")) for r in rejected], [(3, "not_found")])

    def test_same_new_website_for_two_companies(self):
        common = self.e.m["common"]
        (self.e.work / "updates").mkdir()
        (self.e.work / "updates" / "batch-1.json").write_text(json.dumps([
            {"id": 2, "company": "Fresk Digital", "link": "https://bigagency.nl/", "confidence": "high"},
            {"id": 3, "company": "Syntplant", "link": "https://www.bigagency.nl/", "confidence": "high"}]))
        self.u.cmd_gate(None)
        self.assertEqual(common.read_jsonl(self.e.work / "updates_validated.jsonl"), [])
        self.assertEqual(len(common.read_jsonl(self.e.work / "updates_rejected.jsonl")), 2)


class TestPublishAndReport(UpkeepCase):
    def prepare(self):
        self.run_auto()
        self.u.cmd_gate(None)
        return self.e.m["common"].read_jsonl(self.e.work / "updates_validated.jsonl")

    def test_old_apps_script_keeps_fixes_waiting(self):
        validated = self.prepare()
        publish = self.e.m["publish"]
        os.environ["SHEET_BOT_TOKEN"] = "t"
        publish.call = lambda action, payload=None, attempts=3: {"ok": False, "error": "unknown action"}
        self.assertEqual(publish.cmd_update(None), 0)
        result = json.loads((self.e.work / "update_result.json").read_text())
        self.assertTrue(result["needs_script_update"])
        pending = self.e.m["common"].read_jsonl(self.e.state / "pending_updates.jsonl")
        self.assertEqual([p["id"] for p in pending], [v["id"] for v in validated])
        # the next run's plan leaves them alone, and the gate sends them again
        plan = self.u.plan(self.e.m["common"].load_live(), {}, self.e.m["common"].blocked_domains())
        self.assertNotIn(1, [r["id"] for r in plan["links"]])

    def test_waiting_fixes_that_no_longer_pass_are_dropped(self):
        validated = self.prepare()
        publish, common = self.e.m["publish"], self.e.m["common"]
        os.environ["SHEET_BOT_TOKEN"] = "t"
        publish.call = lambda action, payload=None, attempts=3: {"ok": False, "error": "unknown action"}
        publish.cmd_update(None)
        self.assertTrue(common.read_jsonl(self.e.state / "pending_updates.jsonl"))
        # next week: the owner fixed those rows by hand, and the agents found nothing new
        fixed = {v["id"]: v for v in validated}
        live = json.loads((self.e.work / "live.json").read_text())
        for row in live:
            if row["id"] in fixed:
                row["link"] = fixed[row["id"]].get("link") or row["link"]
                row["contacts"] = "office@example.org"
        (self.e.work / "live.json").write_text(json.dumps(live), encoding="utf-8")
        for path in (self.e.work / "updates").glob("*.json"):
            path.unlink()
        self.u.cmd_gate(None)
        self.assertEqual(common.read_jsonl(self.e.work / "updates_validated.jsonl"), [])
        self.assertEqual(publish.cmd_update(None), 0)
        self.assertEqual(common.read_jsonl(self.e.state / "pending_updates.jsonl"), [])

    def test_written_fixes_are_logged_and_reported(self):
        validated = self.prepare()
        publish, finalize, common = self.e.m["publish"], self.e.m["finalize"], self.e.m["common"]
        os.environ["SHEET_BOT_TOKEN"] = "t"
        live_config = dict(common.load_config(), publish_mode="live")  # whatever bot/config.yaml says now
        publish.load_config = finalize.load_config = lambda: live_config
        sent = []

        def call(action, payload=None, attempts=3):
            sent.append((action, payload["rows"]))
            updated, skipped = [], []
            for r in payload["rows"]:
                if r["id"] == 5:
                    skipped.append({"id": "5", "field": "contacts", "reason": "changed"})
                    continue
                for f in ("link", "contacts"):
                    if r[f]:
                        updated.append({"id": str(r["id"]), "field": f, "old": r["old_link"] if f == "link" else "",
                                        "value": r[f]})
            return {"ok": True, "updated": updated, "skipped": skipped, "log_url": "https://docs.google.com/x#gid=1"}

        publish.call = call
        self.assertEqual(publish.cmd_update(None), 0)
        self.assertEqual(sent[0][0], "update_live")
        self.assertEqual(sent[0][1][0]["old_link"], "https://hightechcampus.com/companies/beeliners/")
        self.assertEqual(common.read_jsonl(self.e.state / "pending_updates.jsonl"), [])
        # a normal (not dry) run of the new-company step
        common.write_json(self.e.work / "publish_result.json", {"ok": True, "mode": "live", "added": [], "skipped": []})
        finalize.main()
        log = common.read_jsonl(self.e.state / "upkeep.jsonl")
        latest = {(r["id"], r["field"]): r["result"] for r in log}
        self.assertEqual(latest[(1, "link")], "updated")
        self.assertEqual(latest[(1, "contacts")], "updated")
        self.assertEqual(latest[(5, "contacts")], "conflict")
        self.assertEqual(latest[(2, "link")], "auto_failed")
        self.assertEqual(latest[(7, "contacts")], "not_found")
        report = next(self.e.runs.glob("*.md")).read_text()
        self.assertIn("## Mevcut şirketlerin bakımı", report)
        self.assertIn("şirketin kendi sitesi: 2 şirket düzeltildi (2 otomatik, 0 ajanla)", report)
        self.assertIn("| Beeliners (id 1) | link | beeliners.nl |", report)
        self.assertIn("Tabloya yazılmayan 1 düzeltme: tabloda bu arada değiştirilmiş", report)
        self.assertIn("Değişiklik kaydı", report)
        self.assertEqual([v["id"] for v in validated], [1, 5, 7])

    def test_dry_run_records_nothing(self):
        self.prepare()
        publish, finalize, common = self.e.m["publish"], self.e.m["finalize"], self.e.m["common"]
        publish.cmd_update(None)  # no token: dry run
        self.assertTrue(json.loads((self.e.work / "update_result.json").read_text())["dry_run"])
        finalize.main()
        self.assertEqual(common.read_jsonl(self.e.state / "upkeep.jsonl"), [])
        self.assertIn("Deneme: 2 link ve 2 iletişim düzeltmesi hazırlandı", next(self.e.runs.glob("*.md")).read_text())


class TestImport(UpkeepCase):
    def test_artifact_brings_the_fixes(self):
        import subprocess
        art = Path(self.e.tmp.name) / "artifact"
        (art / "work" / "updates").mkdir(parents=True)
        (art / "work" / "updates" / "auto.json").write_text("[]")
        (art / "work" / "updates" / "batch-1.json").write_text("[]")
        (art / "work" / "updates" / "bad name!.json").write_text("[]")
        (art / "work" / "upkeep_misses.jsonl").write_text("")
        (art / "work" / "upkeep_summary.json").write_text("{}")
        res = subprocess.run([sys.executable, str(SCRIPTS / "import_artifact.py"), str(art)], env=os.environ.copy(),
                             cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertIn("updates/batch-1.json", res.stdout)
        self.assertTrue((self.e.work / "updates" / "auto.json").exists())
        self.assertTrue((self.e.work / "upkeep_summary.json").exists())
        self.assertFalse((self.e.work / "updates" / "bad name!.json").exists())


class TestCountries(UpkeepCase):
    def test_focus_is_priority_countries_with_fewest_companies(self):
        stats = self.e.m["stats"]
        tax = self.e.m["common"].load_taxonomy()
        cfg = {"target_countries_priority": ["Germany", "Portugal", "Netherlands", "Spain"], "focus_countries_per_run": 2}
        # counts in LIVE: Germany 112, Portugal 3, Netherlands 2, Spain 0
        self.assertEqual(stats.focus_countries(cfg, tax), ["Spain", "Netherlands"])
        self.assertEqual(stats.focus_countries({}, tax), [])

    def test_focus_counts_the_collection_and_adds_a_low_coverage_country(self):
        stats = self.e.m["stats"]
        tax = self.e.m["common"].load_taxonomy()
        # waiting in the collection, not on the site yet
        (self.e.state / "collection.json").write_text(json.dumps({"countries": {"Spain": 5, "Czechia": 3}}))
        cfg = {"target_countries_priority": ["Germany", "Portugal", "Netherlands", "Spain"], "focus_countries_per_run": 2,
               "low_coverage_countries": ["Czechia", "Sweden", "Italy"]}
        # Netherlands 2, Portugal 3, Spain 0 + 5; then Sweden and Italy have none, Czechia 3
        self.assertEqual(stats.focus_countries(cfg, tax), ["Netherlands", "Portugal", "Sweden"])
        self.assertEqual(stats.focus_countries(dict(cfg, low_coverage_countries_per_run=2), tax),
                         ["Netherlands", "Portugal", "Sweden", "Italy"])
        self.assertEqual(stats.focus_countries(dict(cfg, low_coverage_countries_per_run=0), tax), ["Netherlands", "Portugal"])
        self.assertEqual(stats.focus_countries(dict(cfg, excluded_countries=["Sweden"]), tax),
                         ["Netherlands", "Portugal", "Italy"])
        # a broken file counts as an empty collection
        (self.e.state / "collection.json").write_text("not json")
        self.assertEqual(stats.focus_countries(cfg, tax), ["Spain", "Netherlands", "Czechia"])

    def test_low_coverage_countries_and_focus_fields_take_turns(self):
        stats = self.e.m["stats"]
        tax = self.e.m["common"].load_taxonomy()
        (self.e.state / "collection.json").write_text(json.dumps({"countries": {"Czechia": 3}}))
        cfg = {"target_countries_priority": ["Germany"], "focus_countries_per_run": 1,
               "low_coverage_countries": ["Czechia", "Sweden", "Italy", "Malta", "Cyprus", "Latvia"],
               "target_fields_priority": ["ARCHITECTURE", "DESIGN", "MEDIA"]}
        picks, fields = [], []
        for number in range(1, 6):
            os.environ["GITHUB_RUN_NUMBER"] = str(number)
            picks.append(stats.focus_countries(cfg, tax))
            fields.append(stats.focus_field(cfg))
        # the four with the fewest companies take turns: Czechia has three waiting, Latvia is fifth
        self.assertEqual([p[-1] for p in picks], ["Italy", "Malta", "Cyprus", "Sweden", "Italy"])
        self.assertEqual({p[0] for p in picks}, {"Germany"})
        self.assertEqual(fields, ["DESIGN", "MEDIA", "ARCHITECTURE", "DESIGN", "MEDIA"])
        self.assertEqual(stats.focus_field({}), "")

    def test_country_spellings(self):
        stats = self.e.m["stats"]
        tax = self.e.m["common"].load_taxonomy()
        countries, aliases = tax["countries"], tax["country_aliases"]
        self.assertEqual(stats.country_of("London, UK", countries, aliases), "United Kingdom")
        self.assertEqual(stats.country_of("Zurich, Switzerland", countries, aliases), "Switzerland")
        self.assertEqual(stats.country_of("Kyiv, Ukraine", countries, aliases), "Ukraine")
        self.assertIsNone(stats.country_of("Bukarest", countries, aliases))


if __name__ == "__main__":
    unittest.main()
