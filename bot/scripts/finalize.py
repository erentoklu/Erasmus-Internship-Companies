#!/usr/bin/env python3
"""End of run bookkeeping.

- adds this run's companies to bot/state/seen.jsonl so they are never suggested twice
- removes processed companies from bot/state/backlog.jsonl
- records the fixes to existing companies (links, contacts) in bot/state/upkeep.jsonl
- writes the run report to the GitHub Actions job summary and to bot/runs/ (not committed)
"""
from __future__ import annotations

import json
import os
import sys

from agent_log import log_safe
from common import (RUNS, STATE, WORK, append_jsonl, blocked_domains, host_of, known_index, load_config,
                    load_live, name_key, now_iso, read_jsonl, registrable_domain, run_id, today, write_jsonl)
from upkeep import contacts_of, link_problem

# Why the Apps Script did not write a fix (reason codes from BotWebhook.gs), for the report.
SKIP_REASONS = {
    "changed": "tabloda bu arada değiştirilmiş, dokunulmadı",
    "company changed": "satırdaki şirket adı değişmiş, dokunulmadı",
    "id not found": "satır tabloda bulunamadı (silinmiş olabilir)",
    "no contacts column": "satırın bulunduğu sayfada iletişim (contacts) sütunu yok",
    "bad link": "link geçersiz",
}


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


def upkeep_records(rid: str) -> list[dict]:
    """bot/state/upkeep.jsonl lines for this run: misses first, so the final outcome comes last."""
    records = []

    def add(item_id, company, field, result, **extra):
        rec = {"id": item_id, "company": company, "field": field, "result": result, "date": today(), "run_id": rid}
        rec.update({k: v for k, v in extra.items() if v not in (None, "")})
        records.append(rec)

    for m in read_jsonl(WORK / "upkeep_misses.jsonl"):
        add(m.get("id"), m.get("company", ""), m.get("field"),
            "auto_failed" if m.get("field") == "link" else "not_found", reason=str(m.get("reason", ""))[:200])
    for r in read_jsonl(WORK / "updates_rejected.jsonl"):
        result = "not_found" if r.get("kind") == "not_found" else "rejected"
        for field in r.get("attempted") or ["link"]:
            add(r.get("id"), r.get("company", ""), field, result, reason="; ".join(r.get("errors", []))[:200])
    res = load_json(WORK / "update_result.json")
    if res and not res.get("dry_run"):
        companies = {str(v.get("id")): v.get("company", "") for v in read_jsonl(WORK / "updates_validated.jsonl")}
        done = "updated" if res.get("mode", "live") == "live" else "suggested"
        for u in res.get("updated") or []:
            add(int(u["id"]) if str(u.get("id", "")).isdigit() else u.get("id"), companies.get(str(u.get("id")), ""),
                u.get("field"), done, old=str(u.get("old", ""))[:300], new=str(u.get("value", ""))[:300])
        validated = {str(v.get("id")): v for v in read_jsonl(WORK / "updates_validated.jsonl")}
        for sk in res.get("skipped") or []:
            v = validated.get(str(sk.get("id")), {})
            fields = [sk["field"]] if sk.get("field") else [f for f in ("link", "contacts") if v.get(f)]
            for field in fields:
                add(int(sk["id"]) if str(sk.get("id", "")).isdigit() else sk.get("id"), v.get("company", ""),
                    field, "conflict", reason=str(sk.get("reason", "")))
    return records


def upkeep_report(dry_run: bool, records: list[dict]) -> list[str]:
    summary = load_json(WORK / "upkeep_summary.json")
    gate = load_json(WORK / "updates_summary.json")
    res = load_json(WORK / "update_result.json")
    validated = read_jsonl(WORK / "updates_validated.jsonl")
    if not (summary or gate or res or validated):
        return []
    lines = ["## Mevcut şirketlerin bakımı", ""]
    written = [r for r in records if r["result"] in ("updated", "suggested")]
    links = [r for r in written if r["field"] == "link"]
    contacts = [r for r in written if r["field"] == "contacts"]
    if dry_run or not res or res.get("dry_run"):
        lines.append(f"- Deneme: {sum(1 for v in validated if v.get('link'))} link ve "
                     f"{sum(1 for v in validated if v.get('contacts'))} iletişim düzeltmesi hazırlandı, tabloya yazılmadı.")
    else:
        verb = "düzeltildi" if res.get("mode", "live") == "live" else "öneri olarak 'Bot Güncellemeler' sayfasına yazıldı"
        auto = sum(1 for r in links if any(v.get("method") == "auto" and str(v.get("id")) == str(r["id"]) for v in validated))
        lines.append(f"- Dizin sayfasına giden link yerine şirketin kendi sitesi: {len(links)} şirket {verb}"
                     f" ({auto} otomatik, {len(links) - auto} ajanla)")
        lines.append(f"- Boş iletişim bilgisine şirketin genel e-postası: {len(contacts)} şirket {verb}")
        reasons = {}
        for r in records:
            if r["result"] == "conflict":
                reasons[r.get("reason", "")] = reasons.get(r.get("reason", ""), 0) + 1
        for reason, count in sorted(reasons.items(), key=lambda kv: -kv[1]):
            lines.append(f"- Tabloya yazılmayan {count} düzeltme: {SKIP_REASONS.get(reason, reason or 'nedeni bilinmiyor')}")
        if res.get("service_account_error"):
            lines.append(f"- Servis hesabı tabloya yazamadı: {res['service_account_error']}")
        if res.get("needs_script_update"):
            lines.append(f"- **Kurulum gerekiyor:** {res.get('pending', 0)} düzeltme bekliyor. Google servis hesabı "
                         "tabloya erişebildiğinde bir sonraki çalışmada yazılır.")
        elif res and not res.get("ok", True):
            lines.append(f"- Tabloya yazarken hata: {res.get('error')} ({res.get('pending', 0)} düzeltme sonraki çalışmaya kaldı)")
        if res.get("log_url"):
            lines.append(f"- Değişiklik kaydı (eski değerlerle): {res['log_url']}")
    missed_links = sum(1 for r in records if r["field"] == "link" and r["result"] in ("auto_failed", "not_found"))
    missed_contacts = sum(1 for r in records if r["field"] == "contacts" and r["result"] == "not_found")
    if missed_links or missed_contacts:
        lines.append(f"- Bulunamayan: {missed_links} link, {missed_contacts} şirketin sitesinde genel e-posta "
                     "(linkleri sonraki haftalarda ajan dener)")
    rejected = [r for r in records if r["result"] == "rejected"]
    if rejected:
        lines.append(f"- Kontrolden geçmeyen düzeltme: {len(rejected)}")
    try:
        live = load_live()
    except SystemExit:
        live = []
    if live:
        blocked = blocked_domains()
        fixed_links = {str(r["id"]) for r in links}
        fixed_contacts = {str(r["id"]) for r in contacts}
        left_links = sum(1 for r in live if link_problem(r.get("link", ""), blocked) and str(r.get("id")) not in fixed_links)
        left_contacts = sum(1 for r in live if not contacts_of(r) and str(r.get("id")) not in fixed_contacts)
        lines.append(f"- Sitede kalan iş: {left_links} şirketin linki, {left_contacts} şirketin iletişim bilgisi")
    if summary.get("minutes") is not None:
        lines.append(f"- Otomatik adım {summary['minutes']} dk sürdü")
    if written:
        lines += ["", "| Şirket | Alan | Yeni değer |", "|---|---|---|"]
        for r in written[:40]:
            new = r.get("new", "")
            shown = host_of(new) if r["field"] == "link" else new
            lines.append(f"| {md_cell(r['company'])} (id {r['id']}) | {'link' if r['field'] == 'link' else 'iletişim'} | "
                         f"{md_cell(shown)} |")
        if len(written) > 40:
            lines.append(f"| ... ve {len(written) - 40} tane daha | | |")
    lines.append("")
    return lines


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
    if "published" in publish:
        on_site = {name_key(n) for n in publish.get("published") or []}
    else:  # result of an older version: everything went to one place
        on_site = added_names if publish.get("mode", mode) == "live" else set()
    site_ids = {name_key(k): v for k, v in (publish.get("published_ids") or {}).items()}
    seen_rows = []
    if not dry_run:
        for v in validated:
            key = name_key(v["company"])
            if key in added_names:
                row = {"company": v["company"], "link": v["link"], "status": "live" if key in on_site else "review",
                       "run_id": rid, "date": today()}
                if site_ids.get(key) not in (None, ""):
                    row["id"] = site_ids[key]
                seen_rows.append(row)
        for r in rejected:
            errs = "; ".join(r.get("errors", []))
            if "over the per-run limit" in errs or "already known" in errs:
                continue
            seen_rows.append({"company": r.get("company", ""), "link": r.get("link", ""),
                              "status": "rejected", "reason": errs[:200], "run_id": rid, "date": today()})
    owner_approved = list(approved.get("published", []) or []) + list(publish.get("also_published", []) or [])
    for p in owner_approved:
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

    # ---- upkeep.jsonl (fixes to companies already on the site)
    upkeep = [] if dry_run else upkeep_records(rid)
    append_jsonl(STATE / "upkeep.jsonl", upkeep)

    # ---- report
    RUNS.mkdir(parents=True, exist_ok=True)
    report_path = RUNS / f"{today()}.md"
    number = 2
    while report_path.exists():  # a second run on the same day keeps the first report
        report_path = RUNS / f"{today()}-{number}.md"
        number += 1
    lines = [f"# Bot çalışması {today()} (run {rid})", ""]
    collecting = bool(publish.get("collect_only"))
    if collecting:
        lines.append("- Toplama çalışması: yeni şirketler siteye eklenmedi, koleksiyonda (Bot İnceleme) bekliyor")
    elif mode == "review":
        lines.append("- Yayın modu: inceleme (önce sen onaylarsın)")
    else:
        lines.append("- Yayın modu: önce koleksiyon (Bot İnceleme), güveni yüksek ve orta olanlar oradan siteye")
    if dry_run:
        lines.append("- Deneme modu: Google Sheets'e hiçbir şey yazılmadı (SHEET_BOT_TOKEN yok ya da dry run).")
    counts = f"({len(validated)} doğrulamadan geçti, {len(rejected)} reddedildi)"
    collected = len(publish.get("added", []) or validated)
    if dry_run:
        lines.append(f"- Yeni şirket: {collected} tanesi koleksiyona yazılacaktı (deneme olduğu için yazılmadı) {counts}")
    elif collecting or mode == "review" or "published" not in publish:
        lines.append(f"- Yeni şirket: {collected} tanesi koleksiyona yazıldı {counts}")
    else:
        lines.append(f"- Yeni şirket: {collected} tanesi koleksiyona yazıldı, {len(publish.get('published') or [])} "
                     f"tanesi oradan siteye eklendi {counts}")
        waiting = collected - len(publish.get("published") or [])
        if waiting > 0:
            lines.append(f"- Koleksiyonda onayını bekleyen: {waiting} (güveni düşük ya da siteye geçemedi; "
                         "Bot İnceleme'de 'onay' kutusunu işaretlersen bir sonraki çalışmada siteye eklenir)")
    if publish.get("skipped"):
        lines.append(f"- Zaten tabloda olduğu için atlanan: {len(publish['skipped'])}")
    if publish.get("approve_error"):
        lines.append(f"- Servis hesabı koleksiyonda onay kutusunu işaretleyemedi: {publish['approve_error']}")
    if publish.get("publish_error"):
        lines.append(f"- Koleksiyondan siteye taşırken hata: {publish['publish_error']} "
                     "(işaretli satırlar bir sonraki çalışmada taşınır)")
    if owner_approved:
        lines.append(f"- Onayladığın {len(owner_approved)} şirket siteye taşındı")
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
        if stats.get("limited"):
            which = "haftalık kullanım sınırı" if stats.get("weekly_limit") else "kullanım sınırı"
            lines.append(f"- Ajanlar Claude {which} yüzünden durdu; o ana kadar bulunanlar yazıldı.")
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
    lines += upkeep_report(dry_run, upkeep)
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
    print(log_safe(report))
    print(json.dumps({"seen_added": len(seen_rows), "backlog": len(kept), "summary": summary}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
