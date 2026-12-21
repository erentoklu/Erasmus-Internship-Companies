"""Runs the Apps Script webhook (bot/apps_script/BotWebhook.gs) in Node against a fake spreadsheet.

Run: python3 -m unittest discover -s bot/tests
"""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HARNESS = Path(__file__).resolve().parent / "apps_script_harness.js"
NODE = shutil.which("node")
TOKEN = "secret-token"
HEADER = ["id", "company", "location", "category", "subcategory", "subcategory2", "tab",
          "description", "requirements", "contacts", "link"]
OLD = "https://www.hightechcampus.com/companies/beeliners/"


def line(id_, company, link, contacts="", header=HEADER):
    values = {"id": id_, "company": company, "location": "Eindhoven, Netherlands", "category": "Engineering",
              "tab": "cold", "contacts": contacts, "link": link}
    return [values.get(h, "") for h in header]


MAIN = [
    HEADER,
    line(1, "Beeliners", OLD),
    line(2, "Acme BV", "https://www.hightechcampus.com/companies/acme/"),
    line(3, "Filled Co", "https://filled.example/", "hr@filled.example"),
    line(4, "New Name GmbH", "https://www.hightechcampus.com/companies/old-name/"),
    line(5, "Ftp Ltd", "https://dutchdigitalagencies.com/leden/ftp-ltd/"),
]
# A second, smaller sheet without a contacts column (the site may read several sheets).
NO_CONTACTS = [c for c in HEADER if c != "contacts"]
OTHER = [
    NO_CONTACTS,
    line(50, "Porto Labs", "https://uptec.up.pt/en/community/companies/porto-labs", header=NO_CONTACTS),
]

FIXES = [
    {"id": 1, "company": "Beeliners", "old_link": OLD, "link": "https://beeliners.nl/",
     "contacts": " info@beeliners.nl ", "evidence_url": "https://beeliners.nl/contact", "confidence": "high",
     "notes": "auto"},
    {"id": 2, "company": "Acme BV", "old_link": "https://www.hightechcampus.com/companies/acme-old/",
     "link": "https://acme.example/"},
    {"id": 3, "company": "Filled Co", "contacts": "info@filled.example"},
    {"id": 999, "company": "Ghost", "old_link": "", "link": "https://ghost.example/"},
    {"id": 4, "company": "Old Name", "old_link": "https://www.hightechcampus.com/companies/old-name/",
     "link": "https://oldname.example/"},
    {"id": 5, "company": "FTP Ltd", "old_link": "https://dutchdigitalagencies.com/leden/ftp-ltd/",
     "link": "ftp://files.ftp-ltd.example/"},
]


def run(requests, sheets=None, properties=None):
    if sheets is None:
        sheets = [["Companies", MAIN]]
    payload = {"sheets": copy.deepcopy(sheets), "requests": requests, "properties": properties or {}}
    proc = subprocess.run([NODE, str(HARNESS)], input=json.dumps(payload), capture_output=True, text=True,
                          timeout=60, check=False)
    if proc.returncode:
        raise AssertionError(proc.stderr)
    return json.loads(proc.stdout)


def request(action, rows=None, token=TOKEN):
    return {"token": token, "action": action, "run_id": "run-1", "rows": rows or []}


@unittest.skipUnless(NODE, "node is not installed")
class TestAppsScriptUpdates(unittest.TestCase):
    def test_wrong_token_changes_nothing(self):
        out = run([request("update_live", FIXES, token="wrong")])
        self.assertEqual(out["responses"], [{"ok": False, "error": "unauthorized"}])
        self.assertEqual(out["sheets"]["Companies"], MAIN)
        self.assertEqual(out["order"], ["Companies"])

    def test_ping_reports_version_2(self):
        res = run([request("ping")])["responses"][0]
        self.assertTrue(res["ok"])
        self.assertEqual(res["version"], 2)
        self.assertIn("update_live", res["actions"])
        self.assertIn("update_review", res["actions"])
        self.assertEqual(res["main_sheet"], "Companies")
        self.assertEqual(res["main_rows"], 5)

    def test_update_live_writes_only_safe_fixes(self):
        out = run([request("update_live", FIXES)])
        res = out["responses"][0]
        self.assertTrue(res["ok"])
        self.assertTrue(res["applied"])
        self.assertEqual(res["updated"], [
            {"id": "1", "field": "link", "old": OLD, "value": "https://beeliners.nl/"},
            {"id": "1", "field": "contacts", "old": "", "value": "info@beeliners.nl"},
        ])
        self.assertEqual(res["skipped"], [
            {"id": "2", "field": "link", "reason": "changed"},
            {"id": "3", "field": "contacts", "reason": "changed"},
            {"id": "999", "field": "", "reason": "id not found"},
            {"id": "4", "field": "", "reason": "company changed"},
            {"id": "5", "field": "link", "reason": "bad link"},
        ])
        main = out["sheets"]["Companies"]
        expected = copy.deepcopy(MAIN)
        expected[1][HEADER.index("link")] = "https://beeliners.nl/"
        expected[1][HEADER.index("contacts")] = "info@beeliners.nl"
        self.assertEqual(main, expected)

        log = out["sheets"]["Bot Güncellemeler"]
        self.assertEqual(log[0], ["tarih", "durum", "site_id", "company", "alan", "eski", "yeni", "kanit", "guven",
                                  "notlar", "run_id"])
        self.assertEqual(log[1:], [
            ["2026-12-21 07:30", "güncellendi", "1", "Beeliners", "link", OLD, "https://beeliners.nl/",
             "https://beeliners.nl/contact", "high", "auto", "run-1"],
            ["2026-12-21 07:30", "güncellendi", "1", "Beeliners", "contacts", "", "info@beeliners.nl",
             "https://beeliners.nl/contact", "high", "auto", "run-1"],
        ])
        self.assertIn("#gid=", res["log_url"])

    def test_same_cell_is_not_written_twice_in_one_call(self):
        fixes = [{"id": 1, "company": "Beeliners", "old_link": OLD, "link": "https://beeliners.nl/"},
                 {"id": 1, "company": "Beeliners", "old_link": OLD, "link": "https://other.example/"}]
        out = run([request("update_live", fixes)])
        res = out["responses"][0]
        self.assertEqual([u["value"] for u in res["updated"]], ["https://beeliners.nl/"])
        self.assertEqual(res["skipped"], [{"id": "1", "field": "link", "reason": "changed"}])
        self.assertEqual(out["sheets"]["Companies"][1][HEADER.index("link")], "https://beeliners.nl/")

    def test_update_review_only_logs(self):
        out = run([request("update_review", FIXES)])
        res = out["responses"][0]
        self.assertTrue(res["ok"])
        self.assertFalse(res["applied"])
        self.assertEqual(len(res["updated"]), 2)
        self.assertEqual(out["sheets"]["Companies"], MAIN)
        self.assertEqual({row[1] for row in out["sheets"]["Bot Güncellemeler"][1:]}, {"öneri"})

    def test_nothing_to_write_creates_no_log_sheet(self):
        out = run([request("update_live", FIXES[1:])])
        self.assertEqual(out["responses"][0]["updated"], [])
        self.assertEqual(out["responses"][0]["log_url"], "")
        self.assertNotIn("Bot Güncellemeler", out["sheets"])

    def test_rows_in_other_sheets_are_found(self):
        fixes = [{"id": 50, "company": "Porto Labs", "old_link": OTHER[1][NO_CONTACTS.index("link")],
                  "link": "https://portolabs.pt/", "contacts": "info@portolabs.pt"}]
        out = run([request("update_live", fixes)], sheets=[["Companies", MAIN], ["Portugal", OTHER]])
        res = out["responses"][0]
        self.assertEqual(res["updated"], [{"id": "50", "field": "link",
                                           "old": OTHER[1][NO_CONTACTS.index("link")],
                                           "value": "https://portolabs.pt/"}])
        self.assertEqual(res["skipped"], [{"id": "50", "field": "contacts", "reason": "no contacts column"}])
        self.assertEqual(out["sheets"]["Portugal"][1][NO_CONTACTS.index("link")], "https://portolabs.pt/")
        self.assertEqual(out["sheets"]["Companies"], MAIN)

    def test_new_companies_still_go_to_the_main_sheet(self):
        new = {"company": "Newco", "location": "Madrid, Spain", "category": "Software",
               "description": "Builds apps.", "link": "https://newco.example/"}
        out = run([request("update_live", FIXES[:1]), request("append_live", [new])])
        added = out["responses"][1]
        self.assertTrue(added["ok"])
        self.assertEqual(added["ids"], [6])
        main = out["sheets"]["Companies"]
        self.assertEqual(main[-1][HEADER.index("company")], "Newco")
        self.assertEqual(main[-1][HEADER.index("id")], 6)
        self.assertEqual(len(out["sheets"]["Bot Güncellemeler"]), 3)


if __name__ == "__main__":
    unittest.main()
