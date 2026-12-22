"""Tests for writing to the sheet with a Google service account (bot/scripts/sheets_api.py) and for the
collection layer in publish.py. No network: a fake spreadsheet and a fake Apps Script stand in for Google.

Run from the repository root:  python3 -m unittest discover -s bot/tests -v
"""
from __future__ import annotations

import importlib
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "bot" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sheets_api  # noqa: E402

MAIN_ID = "1MainSpreadsheetIdAAAAAAAAAAAAAAAAAAAAAAA"
REVIEW_ID = "1ReviewSpreadsheetIdBBBBBBBBBBBBBBBBBBBBBB"
REVIEW_HEADERS = ["onay", "durum", "company", "location", "category", "subcategory", "subcategory2",
                  "description", "requirements", "contacts", "link", "careers_url", "source_url", "evidence_url",
                  "confidence", "notes", "run_id", "added_at", "site_id"]
MAIN_HEADERS = ["id", "company", "location", "category", "subcategory", "subcategory2", "tab", "description",
                "requirements", "contacts", "link"]
ENV_KEYS = ("BOT_WORK_DIR", "BOT_STATE_DIR", "BOT_RUNS_DIR", "BOT_RUN_ID", "SHEET_BOT_TOKEN",
            "GOOGLE_SERVICE_ACCOUNT_JSON", "SHEET_SPREADSHEET_URL", "BOT_COLLECT_ONLY")


def main_rows():
    return [
        MAIN_HEADERS,
        [1, "Beeliners", "Eindhoven, Netherlands", "ENGINEERING", "", "", "cold", "", "", "",
         "https://hightechcampus.com/companies/beeliners/"],
        [2, "Studio Norte", "Porto, Portugal", "DESIGN", "", "", "cold", "", "", "", "https://studionorte.pt"],
        [3, "Azitek", "Porto, Portugal", "ENGINEERING", "", "", "cold", "", "", "office@azitek.io",
         "https://uptec.up.pt/en/community/companies/azitek"],
    ]


class FakeBook:
    """Spreadsheets in memory: {spreadsheet id: {title: {"id": sheetId, "rows": [[...], ...]}}}."""

    def __init__(self, review_separate=True):
        self.files = {MAIN_ID: {"Companies": {"id": 0, "rows": main_rows()},
                                "Notes": {"id": 7, "rows": [["just", "a", "note"]]}}}
        review = {"id": 855, "rows": [REVIEW_HEADERS]}
        if review_separate:
            self.files[REVIEW_ID] = {"Bot İnceleme": review}
        else:
            self.files[MAIN_ID]["Bot İnceleme"] = review
        self.review_id = REVIEW_ID if review_separate else MAIN_ID

    def rows(self, ss, title):
        return self.files[ss][title]["rows"]

    def review(self):
        rows = self.rows(self.review_id, "Bot İnceleme")
        return [dict(zip(rows[0], r + [""] * (len(rows[0]) - len(r)))) for r in rows[1:]]

    def main(self):
        rows = self.rows(MAIN_ID, "Companies")
        return [dict(zip(rows[0], r + [""] * (len(rows[0]) - len(r)))) for r in rows[1:]]


def parse_a1(rng):
    m = re.fullmatch(r"'((?:[^']|'')*)'(?:!([A-Z]+)(\d*)(?::([A-Z]+))?)?", rng)
    assert m, rng
    title = m.group(1).replace("''", "'")
    col = None
    if m.group(2):
        col = 0
        for ch in m.group(2):
            col = col * 26 + ord(ch) - 64
        col -= 1
    return title, col, int(m.group(3)) if m.group(3) else None


class FakeApi:
    """The Sheets methods sheets_api uses, on a FakeBook. before_verify runs before the second read."""

    def __init__(self, book, email="internerasmus-bot@demo.iam.gserviceaccount.com"):
        self.book, self.email = book, email
        self.before_verify = None
        self.fail = {}
        self.calls = []

    def _check(self, name, ss):
        self.calls.append((name, ss))
        if name in self.fail:
            raise self.fail[name]
        if ss not in self.book.files:
            raise sheets_api.SheetsError("HTTP 404 NOT_FOUND: Requested entity was not found.", 404)

    def sheets(self, ss):
        self._check("sheets", ss)
        return [{"title": t, "sheetId": s["id"]} for t, s in self.book.files[ss].items()]

    def values(self, ss, title):
        self._check("values", ss)
        rows = self.book.files[ss][title]["rows"]
        out = [[v for v in r] for r in rows]
        while out and not out[-1]:
            out.pop()
        return out

    def batch_values(self, ss, ranges):
        self._check("batch_values", ss)
        if self.before_verify:
            hook, self.before_verify = self.before_verify, None
            hook()
        out = []
        for rng in ranges:
            title, col, _ = parse_a1(rng)
            rows = self.book.files[ss][title]["rows"]
            out.append([[r[col]] if col < len(r) and r[col] not in (None, "") else [] for r in rows])
        return out

    def write_cells(self, ss, cells):
        self._check("write_cells", ss)
        for rng, value in cells:
            title, col, row = parse_a1(rng)
            rows = self.book.files[ss][title]["rows"]
            while len(rows) < row:
                rows.append([])
            line = rows[row - 1]
            while len(line) <= col:
                line.append("")
            line[col] = value

    def append_rows(self, ss, title, rows):
        self._check("append_rows", ss)
        self.book.files[ss][title]["rows"].extend([list(r) for r in rows])

    def add_sheet(self, ss, title, headers):
        self._check("add_sheet", ss)
        sheet_id = 1000 + len(self.book.files[ss])
        self.book.files[ss][title] = {"id": sheet_id, "rows": [list(headers)]}
        return sheet_id


class FakeAppsScript:
    """The deployed Apps Script (version 1): ping, append_review, append_live, publish_approved."""

    def __init__(self, book):
        self.book = book
        self.actions = []

    def known(self, sheets):
        names, domains = set(), set()
        for rows in sheets:
            hdr = {h: i for i, h in enumerate(rows[0])}
            for r in rows[1:]:
                names.add(sheets_api.name_key(r[hdr["company"]]))
                m = re.match(r"^https?://(?:www\.)?([^/:?#]+)", str(r[hdr["link"]]).lower())
                if m:
                    domains.add(m.group(1))
        return names, domains

    def is_known(self, known, r):
        m = re.match(r"^https?://(?:www\.)?([^/:?#]+)", r["link"].lower())
        return sheets_api.name_key(r["company"]) in known[0] or (m and m.group(1) in known[1])

    def remember(self, known, r):
        known[0].add(sheets_api.name_key(r["company"]))
        m = re.match(r"^https?://(?:www\.)?([^/:?#]+)", r["link"].lower())
        if m:
            known[1].add(m.group(1))

    def review_line(self, r, approved, status, run_id, site_id=""):
        values = dict({k: sheets_api.clean(r.get(k, "")) for k in REVIEW_HEADERS}, onay=approved, durum=status,
                      run_id=run_id, added_at="2026-12-22 10:00", site_id=site_id)
        return [values[h] for h in REVIEW_HEADERS]

    def append_main(self, rows):
        main = self.book.rows(MAIN_ID, "Companies")
        top = max(int(r[0]) for r in main[1:])
        ids = []
        for k, r in enumerate(rows):
            line = dict({k2: r.get(k2, "") for k2 in MAIN_HEADERS}, id=top + 1 + k, tab="cold")
            main.append([line[h] for h in MAIN_HEADERS])
            ids.append(top + 1 + k)
        return ids

    def __call__(self, action, payload=None, attempts=3):
        payload = payload or {}
        self.actions.append(action)
        review = self.book.rows(self.book.review_id, "Bot İnceleme")
        main = self.book.rows(MAIN_ID, "Companies")
        review_url = f"https://docs.google.com/spreadsheets/d/{self.book.review_id}/edit#gid=855"
        if action == "ping":
            return {"ok": True, "main_sheet": "Companies", "main_rows": len(main) - 1, "review_url": review_url}
        if action in ("append_review", "append_live"):
            known = self.known([main, review])
            fresh, skipped = [], []
            for r in payload.get("rows", []):
                if self.is_known(known, r):
                    skipped.append(r["company"])
                    continue
                self.remember(known, r)
                fresh.append(r)
            if action == "append_review":
                review.extend(self.review_line(r, False, "bekliyor", "test-run") for r in fresh)
                return {"ok": True, "added": [r["company"] for r in fresh], "skipped": skipped, "review_url": review_url}
            ids = self.append_main(fresh)
            review.extend(self.review_line(r, True, "yayında", "test-run", i) for r, i in zip(fresh, ids))
            return {"ok": True, "added": [r["company"] for r in fresh], "skipped": skipped, "ids": ids,
                    "review_url": review_url}
        if action == "publish_approved":
            hdr = {h: i for i, h in enumerate(review[0])}
            known = self.known([main])
            todo = []
            for line in review[1:]:
                if line[hdr["onay"]] is not True or line[hdr["durum"]] in ("yayında", "zaten sitede"):
                    continue
                r = {k: line[hdr[k]] for k in ("company", "location", "category", "description", "link")}
                if self.is_known(known, r):
                    line[hdr["durum"]] = "zaten sitede"
                    continue
                self.remember(known, r)
                todo.append((line, r))
            ids = self.append_main([r for _, r in todo])
            for (line, r), i in zip(todo, ids):
                line[hdr["durum"]], line[hdr["site_id"]] = "yayında", i
            return {"ok": True, "published": [{"id": i, "company": r["company"], "link": r["link"]}
                                              for (_, r), i in zip(todo, ids)]}
        return {"ok": False, "error": "unknown action"}


def layout(book):
    return sheets_api.Layout(main_id=MAIN_ID, main_title="Companies", review_id=book.review_id)


def fix(**kw):
    base = {"id": 1, "company": "Beeliners", "old_link": "https://hightechcampus.com/companies/beeliners/",
            "link": "https://beeliners.nl/", "contacts": "", "evidence_url": "https://beeliners.nl/contact",
            "careers_url": "", "confidence": "high", "method": "auto", "notes": ""}
    base.update(kw)
    return base


class TestApplyFixes(unittest.TestCase):
    """Same rule as update_live in BotWebhook.gs: never overwrite a value the owner typed."""

    def setUp(self):
        self.book = FakeBook()
        self.api = FakeApi(self.book)

    def run_fixes(self, fixes, apply=True):
        return sheets_api.apply_fixes(self.api, layout(self.book), fixes, "run-9", apply=apply, now="2026-12-22 13:00")

    def test_link_and_empty_contacts_are_written_and_logged(self):
        res = self.run_fixes([fix(contacts="info@beeliners.nl"),
                              fix(id=2, company="Studio Norte", old_link="", link="", contacts="hello@studionorte.pt")])
        main = {r["id"]: r for r in self.book.main()}
        self.assertEqual(main[1]["link"], "https://beeliners.nl/")
        self.assertEqual(main[1]["contacts"], "info@beeliners.nl")
        self.assertEqual(main[2]["contacts"], "hello@studionorte.pt")
        self.assertEqual(main[2]["link"], "https://studionorte.pt")
        self.assertEqual(res["skipped"], [])
        self.assertEqual([(u["id"], u["field"], u["old"]) for u in res["updated"]],
                         [("1", "link", "https://hightechcampus.com/companies/beeliners/"), ("1", "contacts", ""),
                          ("2", "contacts", "")])
        # the change log is made next to the review sheet, with the old values
        log = self.book.rows(REVIEW_ID, "Bot Güncellemeler")
        self.assertEqual(log[0], sheets_api.UPDATE_HEADERS)
        self.assertEqual(log[1], ["2026-12-22 13:00", "güncellendi", "1", "Beeliners", "link",
                                  "https://hightechcampus.com/companies/beeliners/", "https://beeliners.nl/",
                                  "https://beeliners.nl/contact", "high", "", "run-9"])
        self.assertEqual(len(log), 4)
        self.assertTrue(res["log_url"].startswith(f"https://docs.google.com/spreadsheets/d/{REVIEW_ID}/edit#gid="))
        # one write for all cells, nothing else in the main spreadsheet
        self.assertEqual([c for c in self.api.calls if c[0] in ("write_cells", "append_rows", "add_sheet")],
                         [("write_cells", MAIN_ID), ("add_sheet", REVIEW_ID), ("append_rows", REVIEW_ID)])

    def test_owner_values_are_never_overwritten(self):
        res = self.run_fixes([
            fix(old_link="https://hightechcampus.com/old/"),                                    # link changed since
            fix(id=3, company="Azitek", old_link="https://uptec.up.pt/en/community/companies/azitek", link="",
                contacts="info@azitek.io"),                                                       # contacts filled
            fix(id=99, company="Gone"),                                                           # row deleted
            fix(id=2, company="Someone Else", old_link="https://studionorte.pt"),                 # other company
            fix(id=2, company="Studio Norte", old_link="https://studionorte.pt", link="studionorte.pt/new"),
            fix(id=2, company="Studio Norte", old_link="https://studionorte.pt", link="javascript:alert(1)"),  # emptied
        ])
        self.assertEqual(res["updated"], [])
        self.assertEqual([(s["id"], s["field"], s["reason"]) for s in res["skipped"]],
                         [("1", "link", "changed"), ("3", "contacts", "changed"), ("99", "", "id not found"),
                          ("2", "", "company changed"), ("2", "link", "bad link")])
        self.assertEqual([r[1:] for r in self.book.rows(MAIN_ID, "Companies")], [r[1:] for r in main_rows()])
        self.assertNotIn("Bot Güncellemeler", self.book.files[REVIEW_ID], "no log sheet without changes")
        self.assertNotIn("write_cells", [c[0] for c in self.api.calls])

    def test_cells_are_read_again_right_before_writing(self):
        def owner_edits():
            rows = self.book.rows(MAIN_ID, "Companies")
            rows[1][10] = "https://beeliners.com/"           # the owner fixed the link a moment ago
            rows[3][9] = ""                                   # and emptied another cell (no fix there)
        self.api.before_verify = owner_edits
        res = self.run_fixes([fix(), fix(id=2, company="Studio Norte", old_link="", link="", contacts="hi@studionorte.pt")])
        main = {r["id"]: r for r in self.book.main()}
        self.assertEqual(main[1]["link"], "https://beeliners.com/")
        self.assertEqual(main[2]["contacts"], "hi@studionorte.pt")
        self.assertEqual([(s["id"], s["field"], s["reason"]) for s in res["skipped"]], [("1", "link", "changed")])
        self.assertEqual([u["id"] for u in res["updated"]], ["2"])

    def test_a_row_inserted_meanwhile_stops_the_write(self):
        def owner_inserts_row():
            self.book.rows(MAIN_ID, "Companies").insert(1, [50, "New First", "", "", "", "", "", "", "", "", "https://x.eu"])
        self.api.before_verify = owner_inserts_row
        res = self.run_fixes([fix(contacts="info@beeliners.nl")])
        self.assertEqual(res["updated"], [])
        self.assertEqual({s["reason"] for s in res["skipped"]}, {"changed"})
        self.assertEqual(self.book.rows(MAIN_ID, "Companies")[2][10], "https://hightechcampus.com/companies/beeliners/")
        self.assertEqual(self.book.rows(MAIN_ID, "Companies")[1][10], "https://x.eu")

    def test_the_same_cell_is_changed_once(self):
        res = self.run_fixes([fix(), fix(link="https://beeliners.eu/")])
        self.assertEqual(self.book.main()[0]["link"], "https://beeliners.nl/")
        self.assertEqual([(s["field"], s["reason"]) for s in res["skipped"]], [("link", "changed")])

    def test_review_mode_only_suggests(self):
        res = self.run_fixes([fix()], apply=False)
        self.assertEqual(self.book.main()[0]["link"], "https://hightechcampus.com/companies/beeliners/")
        self.assertEqual(self.book.rows(REVIEW_ID, "Bot Güncellemeler")[1][1], "öneri")
        self.assertFalse(res["applied"])

    def test_other_data_sheets_and_missing_contacts_column(self):
        self.book.files[MAIN_ID]["Old"] = {"id": 3, "rows": [["ID", "Company", "Link"],
                                                              [40, "Retro Labs", "https://dir.example/retro"]]}
        res = self.run_fixes([fix(id=40, company="Retro Labs", old_link="https://dir.example/retro",
                                  link="https://retrolabs.eu/", contacts="info@retrolabs.eu")])
        self.assertEqual(self.book.rows(MAIN_ID, "Old")[1][2], "https://retrolabs.eu/")
        self.assertEqual([(s["field"], s["reason"]) for s in res["skipped"]], [("contacts", "no contacts column")])

    def test_text_is_written_as_typed_not_as_a_formula(self):
        self.run_fixes([fix(id=2, company="Studio Norte", old_link="", link="", contacts='=IMPORTXML("x") <b>hi</b>')])
        self.assertEqual(self.book.main()[1]["contacts"], "IMPORTXML('x') hi")

    def test_main_sheet_is_found_without_its_name(self):
        lay = layout(self.book)
        lay.main_title = ""
        tables = sheets_api.data_tables(self.api, lay)
        self.assertEqual([t.title for t in tables], ["Companies"], "notes and bot sheets are not data sheets")


class TestApprove(unittest.TestCase):
    def setUp(self):
        self.book = FakeBook()
        self.api = FakeApi(self.book)
        script = FakeAppsScript(self.book)
        rows = [{"company": n, "link": f"https://{n.lower().replace(' ', '')}.es", "confidence": c}
                for n, c in (("Alfa Robotics", "high"), ("Beta Labs", "low"), ("Gamma Design", "medium"))]
        script("append_review", {"rows": rows})
        review = self.book.rows(REVIEW_ID, "Bot İnceleme")
        # a row of an earlier collection run with the same name must stay as it is
        review.append(script.review_line({"company": "Old Collected", "link": "https://oldc.es"}, False, "bekliyor", "run-1"))

    def test_ticks_only_this_runs_waiting_rows(self):
        ticked = sheets_api.approve(self.api, layout(self.book), "test-run", ["Alfa Robotics", "Gamma Design",
                                                                            "Old Collected"])
        self.assertEqual(ticked, ["Alfa Robotics", "Gamma Design"])
        onay = {r["company"]: r["onay"] for r in self.book.review()}
        self.assertEqual(onay, {"Alfa Robotics": True, "Beta Labs": False, "Gamma Design": True, "Old Collected": False})

    def test_a_row_that_moved_is_not_ticked(self):
        def owner_sorts():
            review = self.book.rows(REVIEW_ID, "Bot İnceleme")
            review[1], review[2] = review[2], review[1]
        self.api.before_verify = owner_sorts
        ticked = sheets_api.approve(self.api, layout(self.book), "test-run", ["Alfa Robotics"])
        self.assertEqual(ticked, [])
        self.assertEqual({r["company"]: r["onay"] for r in self.book.review()}["Beta Labs"], False)


class TestLayout(unittest.TestCase):
    def test_main_from_the_secret_and_review_from_ping(self):
        book = FakeBook()
        lay = sheets_api.find_layout(FakeApi(book), f"https://docs.google.com/spreadsheets/d/{MAIN_ID}/edit#gid=0",
                                     {"main_sheet": "Companies",
                                      "review_url": f"https://docs.google.com/spreadsheets/d/{REVIEW_ID}/edit#gid=855"})
        self.assertEqual((lay.main_id, lay.review_id, lay.main_title, lay.log_id), (MAIN_ID, REVIEW_ID, "Companies", REVIEW_ID))

    def test_review_tab_inside_the_main_spreadsheet(self):
        book = FakeBook(review_separate=False)
        api = FakeApi(book)
        lay = sheets_api.find_layout(api, MAIN_ID, {})
        self.assertEqual((lay.main_id, lay.review_id), (MAIN_ID, MAIN_ID))
        # no secret: the review file is the main file when it holds the main sheet
        lay = sheets_api.find_layout(api, "", {"main_sheet": "Companies",
                                              "review_url": f"https://docs.google.com/spreadsheets/d/{MAIN_ID}/edit"})
        self.assertEqual(lay.main_id, MAIN_ID)

    def test_unknown_main_spreadsheet_is_an_error(self):
        book = FakeBook()
        with self.assertRaises(sheets_api.SheetsError) as ctx:
            sheets_api.find_layout(FakeApi(book), "", {"main_sheet": "Companies",
                                                       "review_url": f"https://docs.google.com/spreadsheets/d/{REVIEW_ID}/edit"})
        self.assertIn("SHEET_SPREADSHEET_URL", str(ctx.exception))

    def test_spreadsheet_id(self):
        self.assertEqual(sheets_api.spreadsheet_id(f"https://docs.google.com/spreadsheets/d/{MAIN_ID}/edit?usp=sharing"), MAIN_ID)
        self.assertEqual(sheets_api.spreadsheet_id(f" {MAIN_ID} "), MAIN_ID)
        self.assertEqual(sheets_api.spreadsheet_id("https://script.google.com/macros/s/x/exec"), "")


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body if body is not None else {}
        self.content = json.dumps(self._body).encode()

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def request(self, method, url, timeout=None, **kw):
        self.requests.append((method, url, kw))
        return self.responses.pop(0)


class TestRestClient(unittest.TestCase):
    def test_requests_and_retries(self):
        session = FakeSession([FakeResponse(429), FakeResponse(200, {"values": [["id"], [1]]}), FakeResponse(200, {})])
        api = sheets_api.Sheets(session, pause=0)
        self.assertEqual(api.values(MAIN_ID, "Bot İnceleme"), [["id"], [1]])
        method, url, kw = session.requests[1]
        self.assertEqual(url, f"{sheets_api.API}/{MAIN_ID}/values/%27Bot%20%C4%B0nceleme%27")
        self.assertEqual(kw["params"]["valueRenderOption"], "UNFORMATTED_VALUE")
        api.write_cells(MAIN_ID, [("'It''s'!K2", "https://a.eu/")])
        method, url, kw = session.requests[2]
        self.assertEqual((method, url), ("POST", f"{sheets_api.API}/{MAIN_ID}/values:batchUpdate"))
        self.assertEqual(kw["json"], {"valueInputOption": "RAW", "data": [{"range": "'It''s'!K2", "values": [["https://a.eu/"]]}]})

    def test_no_access_is_reported_with_googles_reason(self):
        session = FakeSession([FakeResponse(403, {"error": {"status": "PERMISSION_DENIED",
                                                            "message": "The caller does not have permission"}})])
        api = sheets_api.Sheets(session, pause=0)
        with self.assertRaises(sheets_api.SheetsError) as ctx:
            api.sheets(MAIN_ID)
        self.assertTrue(ctx.exception.no_access)
        self.assertIn("PERMISSION_DENIED", str(ctx.exception))
        self.assertEqual(len(session.requests), 1, "an access error is not retried")

    def test_secret_problems(self):
        saved = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
        try:
            os.environ.pop("GOOGLE_SERVICE_ACCOUNT_JSON", None)
            self.assertEqual(sheets_api.from_env(), (None, ""))
            os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"] = "{not json"
            self.assertIn("not valid JSON", sheets_api.from_env()[1])
            os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"] = json.dumps({"type": "authorized_user"})
            self.assertIn("not a service account", sheets_api.from_env()[1])
        finally:
            if saved is None:
                os.environ.pop("GOOGLE_SERVICE_ACCOUNT_JSON", None)
            else:
                os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"] = saved


EMPTY_ROW = {k: "" for k in ("company", "location", "category", "subcategory", "subcategory2", "description",
                              "requirements", "contacts", "link", "careers_url", "source_url", "evidence_url",
                              "confidence", "notes")}
NEW_ROWS = [
    dict(EMPTY_ROW, company="Alfa Robotics", location="Valencia, Spain", category="ENGINEERING", description="Robots.",
         requirements="Suitable for engineering students.", contacts="info@alfarobotics.es",
         link="https://alfarobotics.es", evidence_url="https://alfarobotics.es/contacto", confidence="high"),
    dict(EMPTY_ROW, company="Beta Labs", location="Madrid, Spain", category="SCIENCE", description="Lab services.",
         link="https://betalabs.es", confidence="low"),
    dict(EMPTY_ROW, company="Gamma Design", location="Bilbao, Spain", category="DESIGN", description="Branding.",
         link="https://gammadesign.es", confidence="medium"),
]


class TestCollectionLayer(unittest.TestCase):
    """publish.py append: every row goes to the collection first; only live runs move rows to the site."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.work, self.state, self.runs = base / "work", base / "state", base / "runs"
        for p in (self.work, self.state, self.runs):
            p.mkdir()
        (self.work / "live.json").write_text("[]", encoding="utf-8")
        (self.work / "validated.jsonl").write_text("\n".join(json.dumps(r) for r in NEW_ROWS) + "\n", encoding="utf-8")
        self.saved = {k: os.environ.get(k) for k in ENV_KEYS}
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        os.environ.update(BOT_WORK_DIR=str(self.work), BOT_STATE_DIR=str(self.state), BOT_RUNS_DIR=str(self.runs),
                          BOT_RUN_ID="test-run", SHEET_BOT_TOKEN="t")
        self.m = {n: importlib.reload(importlib.import_module(n))
                  for n in ("common", "sheets_api", "publish", "finalize", "export_rows")}
        self.book = FakeBook()
        self.api = FakeApi(self.book)
        self.script = FakeAppsScript(self.book)
        self.m["publish"].call = self.script
        self.set_mode("live")

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for module in self.m.values():
            importlib.reload(module)
        self.tmp.cleanup()

    def set_mode(self, mode):
        cfg = dict(self.m["common"].load_config(), publish_mode=mode)
        self.m["publish"].load_config = self.m["finalize"].load_config = lambda: cfg

    def with_service_account(self, api=None):
        self.m["sheets_api"].from_env = lambda: (api or self.api, "")
        os.environ["SHEET_SPREADSHEET_URL"] = f"https://docs.google.com/spreadsheets/d/{MAIN_ID}/edit"

    def result(self):
        return json.loads((self.work / "publish_result.json").read_text())

    def test_live_run_collects_everything_and_publishes_from_the_collection(self):
        self.with_service_account()
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        self.assertEqual(self.script.actions, ["ping", "append_review", "publish_approved"])
        review = {r["company"]: r for r in self.book.review()}
        self.assertEqual(set(review), {"Alfa Robotics", "Beta Labs", "Gamma Design"})
        self.assertEqual((review["Alfa Robotics"]["durum"], review["Gamma Design"]["durum"], review["Beta Labs"]["durum"]),
                         ("yayında", "yayında", "bekliyor"))
        self.assertEqual(review["Beta Labs"]["onay"], False, "low confidence waits for the owner")
        self.assertEqual([r["company"] for r in self.book.main()[3:]], ["Alfa Robotics", "Gamma Design"])
        res = self.result()
        self.assertEqual((res["mode"], res["via"], res["collect_only"]), ("live", "service_account", False))
        self.assertEqual(sorted(res["published"]), ["Alfa Robotics", "Gamma Design"])
        self.assertEqual(len(res["added"]), 3)
        counts = json.loads((self.state / "collection.json").read_text())
        self.assertEqual((counts["waiting"], counts["countries"]), (1, {"Spain": 1}), "only what still waits")
        # the report and the Excel lines say where each company is
        self.m["finalize"].main()
        seen = {s["company"]: s for s in self.m["common"].read_jsonl(self.state / "seen.jsonl")}
        self.assertEqual((seen["Alfa Robotics"]["status"], seen["Beta Labs"]["status"]), ("live", "review"))
        self.assertEqual(seen["Alfa Robotics"]["id"], 4)
        report = next(self.runs.glob("*.md")).read_text()
        self.assertIn("3 tanesi koleksiyona yazıldı, 2 tanesi oradan siteye eklendi", report)
        self.assertIn("Koleksiyonda onayını bekleyen: 1", report)
        modes = {r["company"]: r["mode"] for r in self.m["export_rows"].rows() if r["kind"] == "new"}
        self.assertEqual(modes, {"Alfa Robotics": "live", "Beta Labs": "review", "Gamma Design": "live"})

    def test_collection_run_never_touches_the_site(self):
        os.environ["BOT_COLLECT_ONLY"] = "1"
        self.with_service_account()
        before = [list(r) for r in self.book.rows(MAIN_ID, "Companies")]
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        # the ping only finds the collection, to count what waits there
        self.assertEqual(self.script.actions, ["append_review", "ping"])
        self.assertEqual(self.book.rows(MAIN_ID, "Companies"), before)
        counts = json.loads((self.state / "collection.json").read_text())
        self.assertEqual((counts["waiting"], counts["countries"]), (3, {"Spain": 3}))
        self.assertEqual(counts["categories"], {"DESIGN": 1, "ENGINEERING": 1, "SCIENCE": 1})
        self.assertEqual({(r["onay"], r["durum"]) for r in self.book.review()}, {(False, "bekliyor")})
        self.assertNotIn("write_cells", [c[0] for c in self.api.calls])
        res = self.result()
        self.assertEqual((res["mode"], res["published"], res["collect_only"]), ("review", [], True))
        self.m["finalize"].main()
        report = next(self.runs.glob("*.md")).read_text()
        self.assertIn("Toplama çalışması: yeni şirketler siteye eklenmedi", report)
        self.assertEqual({s["status"] for s in self.m["common"].read_jsonl(self.state / "seen.jsonl")}, {"review"})

    def test_review_mode_never_touches_the_site(self):
        self.set_mode("review")
        self.with_service_account()
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        self.assertEqual(self.script.actions, ["append_review", "ping"])
        self.assertEqual(len(self.book.main()), 3)

    def test_without_service_account_the_apps_script_does_it_in_one_step(self):
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        self.assertEqual(self.script.actions, ["append_live", "append_review"])
        review = {r["company"]: (r["onay"], r["durum"]) for r in self.book.review()}
        self.assertEqual(review, {"Alfa Robotics": (True, "yayında"), "Gamma Design": (True, "yayında"),
                                  "Beta Labs": (False, "bekliyor")})
        res = self.result()
        self.assertEqual((sorted(res["published"]), res["via"]), (["Alfa Robotics", "Gamma Design"], "apps_script"))
        self.assertEqual(res["published_ids"], {"Alfa Robotics": 4, "Gamma Design": 5})

    def test_service_account_without_access_falls_back(self):
        self.api.fail["values"] = sheets_api.SheetsError("HTTP 403 PERMISSION_DENIED: no", 403)
        self.with_service_account()
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        self.assertEqual(self.script.actions, ["ping", "append_live", "append_review"])
        self.assertEqual(len(self.book.main()), 5)

    def test_a_failed_tick_leaves_the_rows_waiting(self):
        self.api.fail["write_cells"] = sheets_api.SheetsError("HTTP 503", 503)
        self.with_service_account()
        self.assertEqual(self.m["publish"].cmd_append(None), 0)
        self.assertEqual(self.script.actions, ["ping", "append_review"])
        self.assertEqual(len(self.book.main()), 3)
        res = self.result()
        self.assertEqual(res["published"], [])
        self.assertIn("HTTP 503", res["approve_error"])
        self.m["finalize"].main()
        report = next(self.runs.glob("*.md")).read_text()
        self.assertIn("onay kutusunu işaretleyemedi", report)

    def test_rows_the_owner_ticked_meanwhile_are_reported(self):
        review = self.book.rows(REVIEW_ID, "Bot İnceleme")
        review.append(self.script.review_line({"company": "Owner Pick", "link": "https://ownerpick.ie"}, True,
                                              "bekliyor", "run-1"))
        self.with_service_account()
        self.m["publish"].cmd_append(None)
        res = self.result()
        self.assertEqual([p["company"] for p in res["also_published"]], ["Owner Pick"])
        self.m["finalize"].main()
        seen = {s["company"]: s["status"] for s in self.m["common"].read_jsonl(self.state / "seen.jsonl")}
        self.assertEqual(seen["Owner Pick"], "published")


class TestFixesThroughPublish(unittest.TestCase):
    """publish.py update writes the fixes with the service account; the Apps Script is the fallback."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.work, self.state, self.runs = base / "work", base / "state", base / "runs"
        for p in (self.work, self.state, self.runs):
            p.mkdir()
        (self.work / "updates_validated.jsonl").write_text(
            json.dumps(fix(contacts="info@beeliners.nl")) + "\n", encoding="utf-8")
        (self.state / "pending_updates.jsonl").write_text(json.dumps(fix()) + "\n", encoding="utf-8")
        self.saved = {k: os.environ.get(k) for k in ENV_KEYS}
        for k in ENV_KEYS:
            os.environ.pop(k, None)
        os.environ.update(BOT_WORK_DIR=str(self.work), BOT_STATE_DIR=str(self.state), BOT_RUNS_DIR=str(self.runs),
                          BOT_RUN_ID="test-run", SHEET_BOT_TOKEN="t",
                          SHEET_SPREADSHEET_URL=f"https://docs.google.com/spreadsheets/d/{MAIN_ID}/edit")
        self.m = {n: importlib.reload(importlib.import_module(n)) for n in ("common", "sheets_api", "publish")}
        cfg = dict(self.m["common"].load_config(), publish_mode="live")
        self.m["publish"].load_config = lambda: cfg
        self.book = FakeBook()
        self.api = FakeApi(self.book)
        self.script = FakeAppsScript(self.book)
        self.m["publish"].call = self.script
        self.m["sheets_api"].from_env = lambda: (self.api, "")

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        for module in self.m.values():
            importlib.reload(module)
        self.tmp.cleanup()

    def test_fixes_are_written_and_nothing_waits(self):
        self.assertEqual(self.m["publish"].cmd_update(None), 0)
        self.assertEqual(self.script.actions, ["ping"], "the Apps Script only says where the sheets are")
        self.assertEqual(self.book.main()[0]["link"], "https://beeliners.nl/")
        res = json.loads((self.work / "update_result.json").read_text())
        self.assertEqual((res["via"], res["pending"], len(res["updated"])), ("service_account", 0, 2))
        self.assertEqual(self.m["common"].read_jsonl(self.state / "pending_updates.jsonl"), [])

    def test_a_disabled_api_is_named(self):
        self.api.fail["sheets"] = sheets_api.SheetsError(
            "HTTP 403 PERMISSION_DENIED: Google Sheets API has not been used in project 1 before or it is disabled.", 403)
        self.m["publish"].cmd_update(None)
        res = json.loads((self.work / "update_result.json").read_text())
        self.assertIn("Google Sheets API is not enabled", res["service_account_error"])

    def test_no_access_falls_back_and_says_whom_to_share_with(self):
        self.api.fail["sheets"] = sheets_api.SheetsError("HTTP 403 PERMISSION_DENIED: no", 403)
        self.assertEqual(self.m["publish"].cmd_update(None), 0)
        self.assertEqual(self.script.actions, ["ping", "update_live"])
        res = json.loads((self.work / "update_result.json").read_text())
        self.assertTrue(res["needs_script_update"])
        self.assertIn("internerasmus-bot@demo.iam.gserviceaccount.com", res["service_account_error"])
        self.assertEqual(len(self.m["common"].read_jsonl(self.state / "pending_updates.jsonl")), 1)


if __name__ == "__main__":
    unittest.main()
