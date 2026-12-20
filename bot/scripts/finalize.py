#!/usr/bin/env python3
"""End of run bookkeeping.

- adds this run's companies to bot/state/seen.jsonl so they are never suggested twice
- removes processed companies from bot/state/backlog.jsonl
- writes the run report bot/runs/YYYY-MM-DD.md (and the GitHub Actions job summary)
"""
from __future__ import annotations

import json
import os
import sys

from common import (RUNS, STATE, WORK, append_jsonl, known_index, load_config, name_key, now_iso,
                    read_jsonl, registrable_domain, run_id, today, write_jsonl)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}


def agent_stats() -> dict:
    """Turns, cost, minutes and refused tool calls of the agents run.

    bot/work/agents_meta.json (written by agent_log.py) is preferred. Without it, fall back to
    the transcript's final 'result' event, whose duration can be much shorter than the run.
    """
    meta = load_json(WORK / "agents_meta.json")
    if isinstance(meta, dict) and meta:
        return meta
    stats = {}
    path = WORK / "transcript.jsonl"
    if not path.exists():
        return stats
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"type":"result"' not in line.replace(" ", ""):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "result":
                stats = {
                    "cost_usd": ev.get("total_cost_usd"),
                    "turns": ev.get("num_turns"),
                    "minutes": round((ev.get("duration_ms") or 0) / 60000, 1),
                    "status": ev.get("subtype"),
                    "is_error": ev.get("is_error"),
                }
    return stats


def md_cell(value: str) -> str:
    return str(value or "").replace("|", "/").replace("\n", " ")


def md_code(value: str) -> str:
    """Inline code for a list item: one line, no backticks."""
    return "`" + " ".join(str(value or "").split()).replace("`", "'")[:300] + "`"


def main():
    cfg = load_config()
    rid = run_id()
    mode = cfg.get("publish_mode", "review")
    validated = read_jsonl(WORK / "validated.jsonl")
    rejected = read_jsonl(WORK / "rejected.jsonl")
    publish = load_json(WORK / "publish_result.json")
    approved = load_json(WORK / "approved_result.json")
    summary = load_json(WORK / "validation_summary.json")
    stats = agent_stats()
    dry_run = bool(publish.get("dry_run")) or not publish

    # ---- seen.jsonl
    added_names = {name_key(n) for n in publish.get("added", [])} if publish.get("ok") else set()
    seen_rows = []
    if not dry_run:
        for v in validated:
            if name_key(v["company"]) in added_names:
                seen_rows.append({"company": v["company"], "link": v["link"], "status": mode,
                                  "run_id": rid, "date": today()})
        for r in rejected:
            errs = "; ".join(r.get("errors", []))
            if "over the per-run limit" in errs or "already known" in errs:
                continue
            seen_rows.append({"company": r.get("company", ""), "link": r.get("link", ""),
                              "status": "rejected", "reason": errs[:200], "run_id": rid, "date": today()})
    for p in approved.get("published", []) or []:
        seen_rows.append({"company": p.get("company", ""), "link": p.get("link", ""), "status": "published",
                          "id": p.get("id"), "run_id": rid, "date": today()})
    append_jsonl(STATE / "seen.jsonl", seen_rows)

    # ---- backlog.jsonl
    processed = set()
    if not dry_run:
        processed |= {name_key(v["company"]) for v in validated}
        processed |= {name_key(r.get("company", "")) for r in rejected
                      if "over the per-run limit" not in "; ".join(r.get("errors", []))}
    idx = known_index()
    backlog = read_jsonl(STATE / "backlog.jsonl")
    kept = []
    for b in backlog:
        key = name_key(b.get("company", ""))
        dom = registrable_domain(b.get("website", ""))
        if key in processed or key in idx["names"] or (dom and dom in idx["domains"]):
            continue
        kept.append(b)
    write_jsonl(STATE / "backlog.jsonl", kept)

    # ---- report
    RUNS.mkdir(parents=True, exist_ok=True)
    report_path = RUNS / f"{today()}.md"
    lines = [f"# Bot çalışması {today()} (run {rid})", ""]
    lines.append(f"- Yayın modu: {'inceleme (önce sen onaylarsın)' if mode == 'review' else 'doğrudan yayın'}")
    if dry_run:
        lines.append("- Deneme modu: Google Sheets'e hiçbir şey yazılmadı (SHEET_BOT_TOKEN yok ya da dry run).")
    target = "inceleme sayfasına" if mode == "review" else "siteye"
    verb = "yazılacaktı (deneme olduğu için yazılmadı)" if dry_run else "yazıldı"
    lines.append(f"- Yeni şirket: {len(publish.get('added', []) or validated)} tanesi {target} {verb}"
                 f" ({len(validated)} doğrulamadan geçti, {len(rejected)} reddedildi)")
    if publish.get("skipped"):
        lines.append(f"- Zaten tabloda olduğu için atlanan: {len(publish['skipped'])}")
    if approved.get("published"):
        lines.append(f"- Onayladığın {len(approved['published'])} şirket siteye taşındı")
    if approved and not approved.get("ok", True):
        lines.append(f"- Onaylananları taşırken hata: {approved.get('error')}")
    if publish and not publish.get("ok", True):
        lines.append(f"- Tabloya yazarken hata: {publish.get('error')}")
    if publish.get("review_url"):
        lines.append(f"- İnceleme sayfası: {publish['review_url']}")
    if stats:
        cost = f"~{stats['cost_usd']:.2f} $" if isinstance(stats.get("cost_usd"), (int, float)) else "?"
        lines.append(f"- Ajanlar: {stats.get('turns', '?')} tur, {stats.get('minutes', '?')} dk, maliyet {cost}"
                     f" ({stats.get('status', '')})")
    lines.append(f"- Kuyrukta bekleyen şirket: {len(kept)}")
    lines.append("")
    if validated:
        lines += ["## Yeni şirketler", "", "| Şirket | Konum | Kategori | İletişim | Güven |", "|---|---|---|---|---|"]
        for v in validated:
            lines.append(f"| [{md_cell(v['company'])}]({v['link']}) | {md_cell(v['location'])} | "
                         f"{md_cell(v['category'])} | {'var' if v['contacts'] else '-'} | {v['confidence']} |")
        lines.append("")
    if rejected:
        lines += ["## Reddedilenler", ""]
        for r in rejected[:60]:
            lines.append(f"- {md_cell(r.get('company', '?'))}: {md_cell('; '.join(r.get('errors', [])))}")
        lines.append("")
    refused = [r for r in (stats.get("refused") or []) if isinstance(r, dict)]
    if refused:
        lines += ["## İzin verilmeyen komutlar", "",
                  "Ajanlar bu araç çağrılarını çalıştıramadı. Çoğu zaman komutun yazılışından olur; "
                  "her hafta tekrar ederse bot ayarlarına bakmak gerekir.", ""]
        for r in refused:
            lines.append(f"- {md_cell(r.get('tool'))}: {md_code(r.get('call'))}")
        total = stats.get("refused_total")
        if isinstance(total, int) and total > len(refused):
            lines.append(f"- ... ve {total - len(refused)} tane daha")
        lines.append("")
    agent_note = WORK / "summary.md"
    if agent_note.exists():
        lines += ["## Ajanların notu", "", agent_note.read_text(encoding="utf-8", errors="replace").strip()[:4000], ""]
    lines.append(f"_Oluşturuldu: {now_iso()}_")
    report = "\n".join(lines) + "\n"
    report_path.write_text(report, encoding="utf-8")
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    print(report)
    print(json.dumps({"seen_added": len(seen_rows), "backlog": len(kept), "summary": summary}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
