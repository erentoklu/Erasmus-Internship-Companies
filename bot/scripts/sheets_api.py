#!/usr/bin/env python3
"""Write to the Google Sheet directly with a Google service account (Google Sheets API).

The publish job uses this when the GOOGLE_SERVICE_ACCOUNT_JSON secret is set and the service
account may edit the spreadsheet (in Google Sheets: "Paylaş" → the service account's address →
"Düzenleyen"). With it the bot needs no new Apps Script version for:

  approve()      ticks "onay" for the bot's own new rows in "Bot İnceleme", so the Apps Script's
                 publish_approved moves them to the site (the collection comes first, the site is
                 filled from it)
  apply_fixes()  fixes companies already on the site with the same rule as update_live in
                 BotWebhook.gs: a link only while the cell still holds the old link, contacts only
                 into an empty cell, the company name in the row must still match, and every change
                 is logged with its old value in "Bot Güncellemeler". Nothing the owner typed is
                 ever overwritten: the cells are read again right before writing.

Only the publish job (no AI) gets the secret. The key is never printed.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from urllib.parse import quote

API = "https://sheets.googleapis.com/v4/spreadsheets"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

REVIEW_SHEET = "Bot İnceleme"
UPDATE_SHEET = "Bot Güncellemeler"
UPDATE_HEADERS = ["tarih", "durum", "site_id", "company", "alan", "eski", "yeni", "kanit", "guven", "notlar", "run_id"]
STATUS_UPDATED = "güncellendi"
STATUS_SUGGESTED = "öneri"
STATUS_WAITING = "bekliyor"

LINK_RE = re.compile(r"^https?://\S+$", re.I)


class SheetsError(RuntimeError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status

    @property
    def no_access(self) -> bool:
        return self.status in (401, 403, 404)


# ---------------------------------------------------------------- setup

def spreadsheet_id(text: str | None) -> str:
    """The id in a Google Sheets link (…/spreadsheets/d/<id>/edit#gid=0), or a bare id."""
    text = (text or "").strip()
    m = re.search(r"/spreadsheets/d/([A-Za-z0-9_-]{20,})", text)
    if m:
        return m.group(1)
    return text if re.fullmatch(r"[A-Za-z0-9_-]{20,}", text) else ""


def from_env() -> tuple["Sheets | None", str]:
    """(client, problem). Without the secret: (None, ""). With a broken secret: (None, why)."""
    raw = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        return None, ""
    try:
        info = json.loads(raw)
    except ValueError:
        return None, "GOOGLE_SERVICE_ACCOUNT_JSON is not valid JSON (paste the whole key file)"
    if not isinstance(info, dict) or info.get("type") != "service_account" or not info.get("private_key"):
        return None, "GOOGLE_SERVICE_ACCOUNT_JSON is not a service account key file"
    try:
        from google.auth.transport.requests import AuthorizedSession
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_info(info, scopes=SCOPES)
    except Exception as exc:  # a bad key; the message never holds the key itself
        return None, f"the service account key could not be read ({type(exc).__name__})"
    return Sheets(AuthorizedSession(creds), email=str(info.get("client_email", ""))), ""


# ---------------------------------------------------------------- REST client

def a1_sheet(title: str) -> str:
    return "'" + title.replace("'", "''") + "'"


def col_letter(index: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    n, out = index + 1, ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


class Sheets:
    """The few Google Sheets API calls the bot needs. Values are read unformatted and written RAW,
    so nothing typed into a cell is ever read as a formula."""

    def __init__(self, session, email: str = "", pause: float = 5.0):
        self.session = session
        self.email = email
        self.pause = pause

    def _request(self, method: str, url: str, **kw) -> dict:
        last: SheetsError | None = None
        for attempt in range(4):
            try:
                resp = self.session.request(method, url, timeout=90, **kw)
            except Exception as exc:  # network trouble: try again
                last = SheetsError(f"request failed ({type(exc).__name__})")
            else:
                if resp.status_code in (429, 500, 502, 503, 504):
                    last = SheetsError(f"HTTP {resp.status_code}", resp.status_code)
                elif resp.status_code >= 400:
                    raise SheetsError(self._message(resp), resp.status_code)
                else:
                    try:
                        return resp.json() if resp.content else {}
                    except ValueError:
                        raise SheetsError("Google Sheets did not answer with JSON", resp.status_code)
            time.sleep(self.pause * (attempt + 1))
        raise last or SheetsError("request failed")

    @staticmethod
    def _message(resp) -> str:
        try:
            err = resp.json().get("error", {})
            text = f"HTTP {resp.status_code} {err.get('status', '')}: {err.get('message', '')}".strip()
        except ValueError:
            text = f"HTTP {resp.status_code}"
        return text[:300]

    def sheets(self, ss: str) -> list[dict]:
        """[{title, sheetId}] of every sheet (tab) in the spreadsheet."""
        data = self._request("GET", f"{API}/{ss}", params={"fields": "sheets.properties(sheetId,title)"})
        return [s.get("properties", {}) for s in data.get("sheets", [])]

    def values(self, ss: str, title: str) -> list[list]:
        """Every row of a sheet from A1 (rows end at their last filled cell)."""
        data = self._request("GET", f"{API}/{ss}/values/{quote(a1_sheet(title), safe='')}",
                             params={"valueRenderOption": "UNFORMATTED_VALUE"})
        return data.get("values", [])

    def batch_values(self, ss: str, ranges: list[str]) -> list[list[list]]:
        data = self._request("GET", f"{API}/{ss}/values:batchGet",
                             params={"ranges": ranges, "valueRenderOption": "UNFORMATTED_VALUE"})
        return [vr.get("values", []) for vr in data.get("valueRanges", [])]

    def write_cells(self, ss: str, cells: list[tuple[str, object]]) -> None:
        """cells: [(A1 range of one cell, value)], all in one request."""
        if not cells:
            return
        self._request("POST", f"{API}/{ss}/values:batchUpdate",
                      json={"valueInputOption": "RAW",
                            "data": [{"range": rng, "values": [[value]]} for rng, value in cells]})

    def append_rows(self, ss: str, title: str, rows: list[list]) -> None:
        if not rows:
            return
        self._request("POST", f"{API}/{ss}/values/{quote(a1_sheet(title) + '!A1', safe='')}:append",
                      params={"valueInputOption": "RAW", "insertDataOption": "INSERT_ROWS"},
                      json={"values": rows})

    def add_sheet(self, ss: str, title: str, headers: list[str]) -> int:
        data = self._request("POST", f"{API}/{ss}:batchUpdate", json={"requests": [
            {"addSheet": {"properties": {"title": title, "gridProperties": {"frozenRowCount": 1}}}}]})
        sheet_id = data["replies"][0]["addSheet"]["properties"]["sheetId"]
        self._request("POST", f"{API}/{ss}:batchUpdate", json={"requests": [
            {"updateCells": {"rows": [{"values": [
                {"userEnteredValue": {"stringValue": h}, "userEnteredFormat": {"textFormat": {"bold": True}}}
                for h in headers]}],
                "fields": "userEnteredValue,userEnteredFormat.textFormat.bold",
                "start": {"sheetId": sheet_id, "rowIndex": 0, "columnIndex": 0}}}]})
        return sheet_id


# ---------------------------------------------------------------- the same data rules as BotWebhook.gs

def trim(value) -> str:
    if value is None:
        return ""
    if value is True or value is False:
        return "true" if value else "false"
    return str(value).strip()


def clean(value) -> str:
    """ieBot_clean_ in BotWebhook.gs: plain text only."""
    s = trim(value) if isinstance(value, bool) else ("" if value is None else str(value))
    s = re.sub(r"<[^>]*>", " ", s)
    s = re.sub(r"[<>`]", " ", s).replace('"', "'")
    s = re.sub(r"[\u0000-\u001f\u007f\u200b-\u200f\u2028\u2029\ufeff]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"^=+", "", s)
    if re.match(r"^\s*(javascript|vbscript|data)\s*:", s, re.I):
        s = ""
    return s[:1000]


def name_key(name) -> str:
    """ieBot_nameKey_ in BotWebhook.gs."""
    return re.sub(r"[^a-z0-9]+", "", str(name or "").lower())


def header_map(row: list) -> dict[str, int]:
    out: dict[str, int] = {}
    for i, h in enumerate(row or []):
        key = trim(h).lower()
        if key and key not in out:
            out[key] = i
    if "contacts" not in out and "contact" in out:
        out["contacts"] = out["contact"]
    return out


def cell(row: list, index: int | None):
    if index is None or index >= len(row):
        return None
    return row[index]


def is_bot_sheet(title: str) -> bool:
    return title.startswith(REVIEW_SHEET) or title == UPDATE_SHEET


@dataclass
class Table:
    title: str
    hdr: dict
    data: list  # rows below the header; data[i] is sheet row i + 2


@dataclass
class Layout:
    main_id: str
    main_title: str = ""
    review_id: str = ""
    notes: list = field(default_factory=list)

    @property
    def log_id(self) -> str:
        # The change log sits next to the review sheet, like in BotWebhook.gs.
        return self.review_id or self.main_id


def find_layout(api: Sheets, main_url: str, ping: dict | None) -> Layout:
    """Where the site's data and "Bot İnceleme" are. The Apps Script's ping (any version) names the
    main sheet and links the review sheet; SHEET_SPREADSHEET_URL names the main spreadsheet."""
    ping = ping or {}
    main_id = spreadsheet_id(main_url)
    review_id = spreadsheet_id(str(ping.get("review_url", "")))
    main_title = str(ping.get("main_sheet", "") or "")
    layout = Layout(main_id=main_id, main_title=main_title, review_id=review_id)
    if not main_id and review_id:
        # No link to the main spreadsheet: it is the review file if that holds the main sheet.
        titles = [s.get("title", "") for s in api.sheets(review_id)]
        if main_title and main_title in titles:
            layout.main_id = review_id
    if not layout.main_id:
        raise SheetsError("the main spreadsheet is unknown: add the GitHub secret SHEET_SPREADSHEET_URL")
    if not layout.review_id:
        titles = [s.get("title", "") for s in api.sheets(layout.main_id)]
        if REVIEW_SHEET in titles:
            layout.review_id = layout.main_id
    return layout


def data_tables(api: Sheets, layout: Layout) -> list[Table]:
    """The main sheet first, then every other sheet with id, company and link columns."""
    tables = []
    for props in api.sheets(layout.main_id):
        title = props.get("title", "")
        if is_bot_sheet(title):
            continue
        values = api.values(layout.main_id, title)
        if not values:
            continue
        hdr = header_map(values[0])
        if not all(k in hdr for k in ("id", "company", "link")):
            continue
        tables.append(Table(title=title, hdr=hdr, data=values[1:]))
    if not tables:
        raise SheetsError("no sheet with id, company and link columns in the main spreadsheet "
                          "(is SHEET_SPREADSHEET_URL the site's spreadsheet?)")
    main = next((t for t in tables if t.title == layout.main_title), None)
    if main is None:
        if layout.main_title:
            layout.notes.append(f"main sheet '{layout.main_title}' not found; using the biggest data sheet")
        main = max(tables, key=lambda t: len(t.data))
    return [main] + [t for t in tables if t is not main]


def _verify_ranges(table: Table, cols: list[int]) -> list[str]:
    return [f"{a1_sheet(table.title)}!{col_letter(c)}:{col_letter(c)}" for c in cols]


def _fresh_columns(api: Sheets, ss: str, table: Table, cols: list[int]) -> dict[int, list]:
    """Read whole columns again: {col: [value of sheet row 1, row 2, ...]}."""
    got = api.batch_values(ss, _verify_ranges(table, cols))
    out = {}
    for col, values in zip(cols, got):
        out[col] = [r[0] if r else None for r in values]
    return out


def _at(column: list, data_index: int):
    i = data_index + 1  # column lists start at the header row
    return column[i] if i < len(column) else None


# ---------------------------------------------------------------- fixes (update_live)

@dataclass
class Change:
    table: Table
    index: int
    field: str
    col: int
    value: str
    fix: dict
    old: object
    row_id: object
    company: object


def apply_fixes(api: Sheets, layout: Layout, fixes: list[dict], run_id: str, apply: bool = True,
                now: str | None = None) -> dict:
    """update_live / update_review of BotWebhook.gs, with the cells read again right before writing."""
    now = now or time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 3 * 3600))  # Türkiye time
    tables = data_tables(api, layout)
    by_id: dict[str, list] = {}
    for t in tables:
        for i, row in enumerate(t.data):
            key = trim(cell(row, t.hdr["id"]))
            if key:
                by_id.setdefault(key, []).append((t, i))
    skipped: list[dict] = []
    changes: list[Change] = []
    for u in fixes:
        u = u or {}
        uid = trim(u.get("id"))
        hits = by_id.get(uid, []) if uid else []
        if not hits:
            skipped.append({"id": uid, "field": "", "reason": "id not found"})
            continue
        want = name_key(u.get("company"))
        hit = next(((t, i) for t, i in hits if want and name_key(cell(t.data[i], t.hdr["company"])) == want), None)
        if hit is None:
            skipped.append({"id": uid, "field": "", "reason": "company changed"})
            continue
        t, i = hit
        row = t.data[i]
        wanted = []
        link = clean(u.get("link"))
        if link:
            if not LINK_RE.match(link):
                skipped.append({"id": uid, "field": "link", "reason": "bad link"})
            elif trim(cell(row, t.hdr["link"])) != trim(u.get("old_link")):
                skipped.append({"id": uid, "field": "link", "reason": "changed"})
            else:
                wanted.append(("link", t.hdr["link"], link))
        contacts = clean(u.get("contacts"))
        if contacts:
            if "contacts" not in t.hdr:
                skipped.append({"id": uid, "field": "contacts", "reason": "no contacts column"})
            elif trim(cell(row, t.hdr["contacts"])) != "":
                skipped.append({"id": uid, "field": "contacts", "reason": "changed"})
            else:
                wanted.append(("contacts", t.hdr["contacts"], contacts))
        for fld, col, value in wanted:
            changes.append(Change(t, i, fld, col, value, u, old=cell(row, col),
                                  row_id=cell(row, t.hdr["id"]), company=cell(row, t.hdr["company"])))
            while len(row) <= col:
                row.append("")
            row[col] = value  # a second fix for the same cell now sees the new value

    if apply and changes:
        # Read the cells again: a row the owner moved, renamed or filled in the meantime is left alone.
        fresh: dict[str, dict[int, list]] = {}
        for t in {id(c.table): c.table for c in changes}.values():
            cols = sorted({t.hdr["id"], t.hdr["company"]} | {c.col for c in changes if c.table is t})
            fresh[t.title] = _fresh_columns(api, layout.main_id, t, cols)
        kept = []
        for c in changes:
            f = fresh[c.table.title]
            same = (trim(_at(f[c.table.hdr["id"]], c.index)) == trim(c.row_id)
                    and trim(_at(f[c.table.hdr["company"]], c.index)) == trim(c.company)
                    and trim(_at(f[c.col], c.index)) == trim(c.old))
            if same:
                kept.append(c)
            else:
                skipped.append({"id": trim(c.fix.get("id")), "field": c.field, "reason": "changed"})
        changes = kept
        api.write_cells(layout.main_id, [(f"{a1_sheet(c.table.title)}!{col_letter(c.col)}{c.index + 2}", c.value)
                                         for c in changes])

    updated, log = [], []
    for c in changes:
        old = "" if c.old is None else (trim(c.old) if isinstance(c.old, bool) else str(c.old))
        uid = trim(c.fix.get("id"))
        updated.append({"id": uid, "field": c.field, "old": old, "value": c.value})
        log.append([now, STATUS_UPDATED if apply else STATUS_SUGGESTED, uid, clean(c.company), c.field, old, c.value,
                    clean(c.fix.get("evidence_url")), clean(c.fix.get("confidence")), clean(c.fix.get("notes")),
                    run_id])
    log_url = write_log(api, layout.log_id, log)
    return {"ok": True, "applied": apply, "updated": updated, "skipped": skipped, "log_url": log_url,
            "via": "service_account", "notes": list(layout.notes)}


def sheet_url(ss: str, sheet_id) -> str:
    return f"https://docs.google.com/spreadsheets/d/{ss}/edit#gid={sheet_id}"


def write_log(api: Sheets, ss: str, rows: list[list]) -> str:
    """Add rows to "Bot Güncellemeler" (made on first use) and return its link."""
    props = next((s for s in api.sheets(ss) if s.get("title") == UPDATE_SHEET), None)
    if props is None:
        if not rows:
            return ""
        sheet_id = api.add_sheet(ss, UPDATE_SHEET, UPDATE_HEADERS)
    else:
        sheet_id = props.get("sheetId", 0)
    api.append_rows(ss, UPDATE_SHEET, rows)
    return sheet_url(ss, sheet_id)


# ---------------------------------------------------------------- the collection ("Bot İnceleme")

def check_review(api: Sheets, layout: Layout) -> None:
    """Raise SheetsError unless "Bot İnceleme" can be read and has the columns approve() needs."""
    if not layout.review_id:
        raise SheetsError(f'"{REVIEW_SHEET}" not found')
    values = api.values(layout.review_id, REVIEW_SHEET)
    hdr = header_map(values[0] if values else [])
    missing = [k for k in ("onay", "durum", "company", "run_id") if k not in hdr]
    if missing:
        raise SheetsError(f'"{REVIEW_SHEET}" has no column {", ".join(missing)}')


def waiting_rows(api: Sheets, layout: Layout) -> list[dict]:
    """Location and category of every company that waits in the collection (durum "bekliyor")."""
    if not layout.review_id:
        raise SheetsError(f'"{REVIEW_SHEET}" not found')
    values = api.values(layout.review_id, REVIEW_SHEET)
    hdr = header_map(values[0] if values else [])
    missing = [k for k in ("durum", "location", "category") if k not in hdr]
    if missing:
        raise SheetsError(f'"{REVIEW_SHEET}" has no column {", ".join(missing)}')
    return [{"location": trim(cell(row, hdr["location"])), "category": trim(cell(row, hdr["category"]))}
            for row in values[1:] if trim(cell(row, hdr["durum"])).lower() == STATUS_WAITING]


def approve(api: Sheets, layout: Layout, run_id: str, companies: list[str]) -> list[str]:
    """Tick "onay" for this run's waiting rows of these companies. Returns the companies ticked."""
    want = {clean(c) for c in companies if clean(c)}
    if not want:
        return []
    ss = layout.review_id
    values = api.values(ss, REVIEW_SHEET)
    hdr = header_map(values[0] if values else [])
    table = Table(title=REVIEW_SHEET, hdr=hdr, data=values[1:])
    targets = []
    for i, row in enumerate(table.data):
        if (trim(cell(row, hdr["run_id"])) == run_id and trim(cell(row, hdr["durum"])).lower() == STATUS_WAITING
                and trim(cell(row, hdr["company"])) in want and cell(row, hdr["onay"]) is not True):
            targets.append((i, trim(cell(row, hdr["company"]))))
    if not targets:
        return []
    fresh = _fresh_columns(api, ss, table, sorted({hdr["company"], hdr["run_id"], hdr["durum"]}))
    ok = [(i, name) for i, name in targets
          if trim(_at(fresh[hdr["company"]], i)) == name and trim(_at(fresh[hdr["run_id"]], i)) == run_id
          and trim(_at(fresh[hdr["durum"]], i)).lower() == STATUS_WAITING]
    api.write_cells(ss, [(f"{a1_sheet(REVIEW_SHEET)}!{col_letter(hdr['onay'])}{i + 2}", True) for i, _ in ok])
    return [name for _, name in ok]
