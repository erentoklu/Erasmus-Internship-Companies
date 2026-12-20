#!/usr/bin/env python3
"""Send rows to Google Sheets through the Apps Script web app (doPost in BotWebhook.gs).

  publish.py ping        check that the web app answers and the token is right
  publish.py approved    move rows you ticked in the review sheet to the main sheet (the website)
  publish.py append      write bot/work/validated.jsonl to the review sheet
                         (or straight to the main sheet when publish_mode is live)
  publish.py update      fix companies already on the site from bot/work/updates_validated.jsonl
                         (publish_mode live: change the main sheet; review: only list the fixes
                         in the "Bot Güncellemeler" sheet). Fixes the web app cannot take yet
                         (old Apps Script version) wait in bot/state/pending_updates.jsonl.

Needs the SHEET_BOT_TOKEN environment variable. Without it the script only
prints what it would do. The web app URL is read from script.js (SHEET_URL)
unless SHEET_WEBAPP_URL is set.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import requests

from common import STATE, WORK, USER_AGENT, load_config, read_jsonl, run_id, sheet_url, write_json, write_jsonl

SHEET_FIELDS = ["company", "location", "category", "subcategory", "subcategory2", "description",
                "requirements", "contacts", "link"]
REVIEW_EXTRA = ["careers_url", "source_url", "evidence_url", "confidence", "notes"]
UPDATE_FIELDS = ["id", "company", "old_link", "link", "contacts", "evidence_url", "careers_url", "confidence",
                 "method", "notes"]
PENDING = STATE / "pending_updates.jsonl"
CHUNK = 150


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


def cmd_append(_args):
    cfg = load_config()
    mode = cfg.get("publish_mode", "review")
    rows = read_jsonl(WORK / "validated.jsonl")
    if not rows:
        print("nothing to publish")
        write_json(WORK / "publish_result.json", {"ok": True, "mode": mode, "added": [], "skipped": []})
        return 0
    fields = SHEET_FIELDS + (REVIEW_EXTRA if mode == "review" else [])
    payload_rows = [{k: r.get(k, "") for k in fields} for r in rows]
    action = "append_live" if mode == "live" else "append_review"
    if not require_token(action):
        write_json(WORK / "publish_result.json", {"ok": True, "dry_run": True, "mode": mode,
                                                 "added": [r["company"] for r in payload_rows], "skipped": []})
        return 0
    data = call(action, {"rows": payload_rows})
    data["mode"] = mode
    write_json(WORK / "publish_result.json", data)
    if not data.get("ok"):
        print(f"{action} failed: {data.get('error')}")
        return 1
    print(f"{action}: added {len(data.get('added', []))}, skipped {len(data.get('skipped', []))}")
    if data.get("review_url"):
        print(f"review sheet: {data['review_url']}")
    return 0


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
        print("::warning::The Apps Script web app does not know 'update_live' yet. Copy the new "
              "bot/apps_script/BotWebhook.gs into Apps Script and deploy a new version (bot/README.md). "
              f"{len(waiting)} fixes wait in bot/state/pending_updates.jsonl.")
        return 0
    if errors:
        print(f"{action} failed: {errors[0]} ({len(waiting)} fixes kept for the next run)")
        return 1
    fields = {}
    for u in result["updated"]:
        fields[u.get("field")] = fields.get(u.get("field"), 0) + 1
    print(f"{action}: {fields.get('link', 0)} links, {fields.get('contacts', 0)} contacts; "
          f"skipped {len(result['skipped'])} (changed on the sheet or not found)")
    if result.get("log_url"):
        print(f"change log: {result['log_url']}")
    return 0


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
