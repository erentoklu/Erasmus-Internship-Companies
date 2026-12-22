#!/usr/bin/env python3
"""Send rows to Google Sheets through the Apps Script web app (doPost in BotWebhook.gs).

  publish.py ping        check that the web app answers and the token is right
  publish.py approved    move rows you ticked in the review sheet to the main sheet (the website)
  publish.py append      write bot/work/validated.jsonl to the collection ("Bot İnceleme"). In
                         publish_mode live the rows with high or medium confidence then go from
                         the collection to the main sheet (the website). A collection run
                         (BOT_COLLECT_ONLY=1) and publish_mode review never touch the main sheet.
  publish.py update      fix companies already on the site from bot/work/updates_validated.jsonl
                         (publish_mode live: change the main sheet; review: only list the fixes
                         in the "Bot Güncellemeler" sheet). Fixes that cannot be written yet wait
                         in bot/state/pending_updates.jsonl.

Needs the SHEET_BOT_TOKEN environment variable. Without it the script only
prints what it would do. The web app URL is read from script.js (SHEET_URL)
unless SHEET_WEBAPP_URL is set.

With a Google service account (GOOGLE_SERVICE_ACCOUNT_JSON, and SHEET_SPREADSHEET_URL for the
site's spreadsheet) the bot ticks its own rows in the collection and writes the fixes itself
(sheets_api.py), so no Apps Script update is needed. Without it the Apps Script does the same
work in one step each (append_live for the rows to publish, update_live for the fixes).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import time

import requests

import sheets_api
from common import (STATE, WORK, USER_AGENT, load_config, load_taxonomy, name_key, read_jsonl, run_id, sheet_url,
                    today, write_json, write_jsonl)
from stats import country_of

SHEET_FIELDS = ["company", "location", "category", "subcategory", "subcategory2", "description",
                "requirements", "contacts", "link"]
REVIEW_EXTRA = ["careers_url", "source_url", "evidence_url", "confidence", "notes"]
UPDATE_FIELDS = ["id", "company", "old_link", "link", "contacts", "evidence_url", "careers_url", "confidence",
                 "method", "notes"]
PENDING = STATE / "pending_updates.jsonl"
CHUNK = 150
# Rows the bot may move from the collection to the site by itself.
AUTO_CONFIDENCE = ("high", "medium")


def call(action: str, payload: dict | None = None, attempts: int = 3) -> dict:
    token = os.environ.get("SHEET_BOT_TOKEN", "").strip()
    body = {"token": token, "action": action, "run_id": run_id()}
    body.update(payload or {})
    last = None
    for i in range(attempts):
        try:
            resp = requests.post(sheet_url(), data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
                                 timeout=180, allow_redirects=True)
            if resp.status_code >= 500:
                raise RuntimeError(f"HTTP {resp.status_code}")
            try:
                data = resp.json()
            except ValueError:
                snippet = resp.text[:300].replace("\n", " ")
                raise RuntimeError(f"web app did not return JSON (is doPost deployed?): {snippet}")
            return data
        except (requests.RequestException, RuntimeError) as exc:
            last = exc
            # append is idempotent on the Apps Script side, so a retry cannot duplicate rows
            time.sleep(10 * (i + 1))
    return {"ok": False, "error": f"request failed: {last}"}


def require_token(action: str) -> bool:
    if os.environ.get("SHEET_BOT_TOKEN", "").strip():
        return True
    print(f"SHEET_BOT_TOKEN is not set: skipping '{action}' (dry run).")
    return False


def cmd_ping(_args):
    if not require_token("ping"):
        return 0
    data = call("ping")
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if data.get("ok") else 1


def cmd_approved(_args):
    if not require_token("publish_approved"):
        write_json(WORK / "approved_result.json", {"ok": True, "dry_run": True, "published": []})
        return 0
    data = call("publish_approved")
    write_json(WORK / "approved_result.json", data)
    if not data.get("ok"):
        print(f"publish_approved failed: {data.get('error')}")
        return 1
    published = data.get("published", [])
    print(f"published {len(published)} approved rows to the main sheet")
    for p in published[:50]:
        print(f"  id {p.get('id')}: {p.get('company')}")
    return 0


def collect_only() -> bool:
    """A collection run (several runs in a row) only collects: nothing new goes to the site."""
    return os.environ.get("BOT_COLLECT_ONLY", "").strip() == "1"


def service_account(purpose: str):
    """(Sheets client, Layout) or (None, None) when the service account is missing or cannot be used."""
    api, problem = sheets_api.from_env()
    if problem:
        print(f"::warning::Google service account: {problem}. {purpose} goes through the Apps Script.")
    if api is None:
        return None, None
    ping = call("ping") if os.environ.get("SHEET_BOT_TOKEN", "").strip() else {}
    try:
        layout = sheets_api.find_layout(api, os.environ.get("SHEET_SPREADSHEET_URL", ""), ping if ping.get("ok") else {})
    except sheets_api.SheetsError as exc:
        print(f"::warning::Google service account: {share_hint(api, exc)} {purpose} goes through the Apps Script.")
        return None, None
    return api, layout


def share_hint(api, exc: Exception) -> str:
    text = str(exc)
    if re.search(r"has not been used|SERVICE_DISABLED|API .*disabled", text, re.I):
        return ("the Google Sheets API is not enabled in the service account's Google Cloud project "
                "(enable it at https://console.cloud.google.com/apis/library/sheets.googleapis.com).")
    if isinstance(exc, sheets_api.SheetsError) and exc.no_access and api is not None and api.email:
        return (f"no access ({text}). Share the spreadsheet (and the 'Bot İnceleme' file, if separate) "
                f"with {api.email} as Editor.")
    return text


def cmd_append(_args):
    cfg = load_config()
    mode = cfg.get("publish_mode", "review")
    publish = mode == "live" and not collect_only()
    rows = read_jsonl(WORK / "validated.jsonl")
    base = {"ok": True, "mode": "live" if publish else "review", "collect_only": collect_only(),
            "added": [], "skipped": [], "published": []}
    if not rows:
        print("nothing to publish")
        write_json(WORK / "publish_result.json", base)
        return 0
    fields = SHEET_FIELDS + REVIEW_EXTRA
    payload_rows = [{k: r.get(k, "") for k in fields} for r in rows]
    auto = {name_key(r["company"]) for r in payload_rows
            if publish and str(r.get("confidence", "")).lower() in AUTO_CONFIDENCE}
    if not require_token("append_review"):
        base.update({"dry_run": True, "added": [r["company"] for r in payload_rows],
                     "published": [r["company"] for r in payload_rows if name_key(r["company"]) in auto]})
        write_json(WORK / "publish_result.json", base)
        return 0

    api = layout = None
    if auto:
        api, layout = service_account("Publishing")
        if api is not None:
            try:
                sheets_api.check_review(api, layout)
            except sheets_api.SheetsError as exc:
                print(f"::warning::Google service account cannot use the collection: {share_hint(api, exc)} "
                      "Publishing goes through the Apps Script.")
                api = layout = None

    if auto and api is None:
        # Without the service account the Apps Script writes the rows to publish to the site and logs
        # them in the collection in one step (append_live); the others go to the collection only.
        result = append_in_one_step(base, payload_rows, auto)
    else:
        result = append_to_collection(base, payload_rows, auto, api, layout)
    write_json(WORK / "publish_result.json", result)
    if not result.get("ok"):
        print(f"writing new rows failed: {result.get('error')}")
        return 1
    print(f"collection: added {len(result['added'])}, skipped {len(result['skipped'])}; "
          f"on the site now: {len(result['published'])}"
          + (" (collection run: nothing goes to the site)" if result["collect_only"] else ""))
    if result.get("review_url"):
        print(f"collection sheet: {result['review_url']}")
    # a service account that could not be used for publishing is not asked again
    record_collection(api, layout, connect=not auto)
    return 0


def record_collection(api, layout, connect: bool = True) -> None:
    """Count the companies waiting in the collection per country and field (bot/state/collection.json).
    The next run's focus adds them to the site's counts: none of them is on the site yet."""
    if api is None:
        if not connect:
            return
        api, layout = service_account("Counting the collection")
        if api is None:
            return
    try:
        rows = sheets_api.waiting_rows(api, layout)
    except sheets_api.SheetsError as exc:
        print(f"::warning::Could not count the companies in the collection: {share_hint(api, exc)}")
        return
    tax = load_taxonomy()
    known = tax["countries"] + tax.get("extra_countries", [])
    countries, fields = collections.Counter(), collections.Counter()
    for r in rows:
        country = country_of(r["location"], known, tax.get("country_aliases", {}))
        if country:
            countries[country] += 1
        for f in r["category"].split(","):
            if f.strip():
                fields[f.strip().upper()] += 1
    write_json(STATE / "collection.json", {"date": today(), "waiting": len(rows),
                                           "countries": dict(sorted(countries.items())),
                                           "categories": dict(sorted(fields.items()))})
    print(f"collection: {len(rows)} companies wait for the owner")


def append_to_collection(base: dict, payload_rows: list[dict], auto: set, api, layout) -> dict:
    """Every row goes to the collection; the ones to publish are ticked there and moved to the site."""
    result = dict(base, via="service_account" if api is not None else "apps_script")
    data = call("append_review", {"rows": payload_rows})
    if not data.get("ok"):
        return dict(result, ok=False, error=data.get("error"))
    result.update(added=data.get("added", []), skipped=data.get("skipped", []), review_url=data.get("review_url", ""))
    wanted = [n for n in result["added"] if name_key(n) in auto]
    if not wanted:
        return result
    try:
        ticked = sheets_api.approve(api, layout, run_id(), wanted)
    except sheets_api.SheetsError as exc:
        result["approve_error"] = share_hint(api, exc)
        print(f"::warning::Could not tick the new rows in the collection: {result['approve_error']}")
        return result
    if len(ticked) < len(wanted):
        result["approve_missing"] = sorted(set(wanted) - set(ticked))
    if not ticked:
        return result
    pub = call("publish_approved")
    if not pub.get("ok"):
        # The rows stay ticked, so the next run's "publish approved" step moves them.
        result["publish_error"] = pub.get("error")
        print(f"::warning::publish_approved failed: {pub.get('error')} (the ticked rows go to the site next run)")
        return result
    mine = {name_key(n) for n in ticked}
    published = pub.get("published", []) or []
    result["published"] = [p.get("company", "") for p in published if name_key(p.get("company", "")) in mine]
    result["published_ids"] = {p.get("company", ""): p.get("id") for p in published
                               if name_key(p.get("company", "")) in mine}
    # Rows the owner ticked a moment ago go along; the report names them too.
    result["also_published"] = [{"company": p.get("company", ""), "id": p.get("id"), "link": p.get("link", "")}
                                for p in published if name_key(p.get("company", "")) not in mine]
    return result


def append_in_one_step(base: dict, payload_rows: list[dict], auto: set) -> dict:
    result = dict(base, via="apps_script")
    live_rows = [r for r in payload_rows if name_key(r["company"]) in auto]
    other_rows = [r for r in payload_rows if name_key(r["company"]) not in auto]
    data = call("append_live", {"rows": live_rows})
    if not data.get("ok"):
        return dict(result, ok=False, error=data.get("error"))
    result.update(added=list(data.get("added", [])), skipped=list(data.get("skipped", [])),
                  published=list(data.get("added", [])), review_url=data.get("review_url", ""),
                  published_ids=dict(zip(data.get("added", []), data.get("ids", []))))
    if other_rows:
        rest = call("append_review", {"rows": other_rows})
        if not rest.get("ok"):
            return dict(result, ok=False, error=rest.get("error"))
        result["added"] += rest.get("added", [])
        result["skipped"] += rest.get("skipped", [])
        result["review_url"] = result["review_url"] or rest.get("review_url", "")
    return result


def cmd_update(_args):
    """Send the checked fixes for existing companies; keep them for later if the web app is too old."""
    mode = load_config().get("publish_mode", "review")
    rows = read_jsonl(WORK / "updates_validated.jsonl")
    result = {"ok": True, "mode": mode, "updated": [], "skipped": [], "sent": len(rows)}
    if not rows:
        print("no fixes to send")
        # The gate already read the waiting fixes; none passed, so none are kept.
        if PENDING.exists():
            write_jsonl(PENDING, [])
        write_json(WORK / "update_result.json", result)
        return 0
    payload = [{k: r.get(k, "") for k in UPDATE_FIELDS} for r in rows]
    action = "update_live" if mode == "live" else "update_review"
    if not require_token(action):
        result["dry_run"] = True
        write_json(WORK / "update_result.json", result)
        return 0
    api, layout = service_account("Fixing companies on the site")
    if api is not None:
        try:
            done = sheets_api.apply_fixes(api, layout, payload, run_id(), apply=mode == "live")
        except sheets_api.SheetsError as exc:
            result["service_account_error"] = share_hint(api, exc)
            print(f"::warning::Google service account could not write the fixes: {result['service_account_error']} "
                  "Trying the Apps Script.")
        else:
            result.update(updated=done["updated"], skipped=done["skipped"], log_url=done["log_url"],
                          via="service_account")
            for note in done.get("notes") or []:
                print(f"note: {note}")
            # Every fix got an answer (written, or left alone because the cell changed): none wait.
            write_jsonl(PENDING, [])
            result["pending"] = 0
            write_json(WORK / "update_result.json", result)
            print_update_summary(action + " (service account)", result)
            return 0
    errors = []
    for start in range(0, len(payload), CHUNK):
        data = call(action, {"rows": payload[start:start + CHUNK]})
        if not data.get("ok"):
            errors.append(str(data.get("error") or "unknown error"))
            break
        result["updated"] += data.get("updated", [])
        result["skipped"] += data.get("skipped", [])
        result["log_url"] = data.get("log_url") or result.get("log_url", "")
    answered = {str(u.get("id")) for u in result["updated"] + result["skipped"]}
    waiting = [r for r in rows if str(r.get("id")) not in answered]
    if errors:
        result["ok"] = False
        result["error"] = errors[0]
        result["needs_script_update"] = errors[0] == "unknown action"
    # Fixes that did not reach the sheet are tried again next week (the gate checks them again).
    write_jsonl(PENDING, waiting)
    result["pending"] = len(waiting)
    write_json(WORK / "update_result.json", result)
    if result.get("needs_script_update"):
        print("::warning::The fixes need the Google service account (secrets GOOGLE_SERVICE_ACCOUNT_JSON and "
              "SHEET_SPREADSHEET_URL), or the new bot/apps_script/BotWebhook.gs deployed in Apps Script. "
              f"{len(waiting)} fixes wait in bot/state/pending_updates.jsonl.")
        return 0
    if errors:
        print(f"{action} failed: {errors[0]} ({len(waiting)} fixes kept for the next run)")
        return 1
    print_update_summary(action, result)
    return 0


def print_update_summary(action: str, result: dict) -> None:
    fields = {}
    for u in result["updated"]:
        fields[u.get("field")] = fields.get(u.get("field"), 0) + 1
    print(f"{action}: {fields.get('link', 0)} links, {fields.get('contacts', 0)} contacts; "
          f"skipped {len(result['skipped'])} (changed on the sheet or not found)")
    if result.get("log_url"):
        print(f"change log: {result['log_url']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ping").set_defaults(fn=cmd_ping)
    sub.add_parser("approved").set_defaults(fn=cmd_approved)
    sub.add_parser("append").set_defaults(fn=cmd_append)
    sub.add_parser("update").set_defaults(fn=cmd_update)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
