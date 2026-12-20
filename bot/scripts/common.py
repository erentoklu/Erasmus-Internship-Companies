"""Shared helpers for the internErasmus bot scripts.

Everything here is deterministic and has no side effects except reading
config files and the files under bot/work and bot/state.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import yaml

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bot"
# The three folders can be moved with environment variables (used by the tests).
WORK = Path(os.environ.get("BOT_WORK_DIR") or BOT / "work")
STATE = Path(os.environ.get("BOT_STATE_DIR") or BOT / "state")
RUNS = Path(os.environ.get("BOT_RUNS_DIR") or BOT / "runs")

USER_AGENT = "internErasmusBot/1.0 (+https://internerasmus.com)"

# Legal-form words that are stripped before comparing company names.
LEGAL_SUFFIXES = {
    "gmbh", "mbh", "ag", "kg", "ug", "ohg", "gbr", "ev", "co", "cokg",
    "bv", "nv", "vof", "sa", "sas", "sarl", "sasu", "eurl", "srl", "spa", "sl", "slu",
    "sp", "z", "oo", "zoo", "ltd", "limited", "llc", "inc", "corp", "corporation",
    "plc", "llp", "lp", "company", "incorporated", "oy", "oyj", "ab", "as", "asa",
    "aps", "kft", "zrt", "nyrt", "bt", "doo", "dd", "sro", "spol", "ou", "sia", "uab",
    "ad", "ood", "eood", "ehf", "hf", "sc", "scs", "sprl", "bvba", "cvba", "lda",
    "sti", "ltdsti", "the", "group", "holding", "international",
    # single letters left over from forms like s.r.o., a.s., d.o.o., e.V.
    "a", "s", "o", "r", "d", "e", "v",
}

ROLE_EMAIL_WORDS = (
    "info", "contact", "kontakt", "hello", "hallo", "hi", "hey", "office", "mail", "post",
    "team", "hr", "jobs", "job", "career", "careers", "karriere", "recruit", "talent",
    "bewerbung", "apply", "application", "intern", "praktik", "stage", "stagi",
    "welcome", "general", "enquir", "inquir", "admin", "secretar", "reception",
    "people", "work", "join", "vacatures", "werk", "empleo", "trabaj", "lavora",
    "kariera", "praca", "rekrut", "personal", "staff", "studio", "sales", "press",
    "media", "support", "service", "biuro", "kancelaria", "toimisto", "kontor",
    "rh", "emploi", "candidat", "zentrale", "central", "headoffice", "bureau",
    "hola", "ciao", "bonjour", "hej", "ahoj", "moi", "hei", "contatt", "oficina", "ufficio",
    "segreter", "geral", "kancelar", "comercial", "kontor", "ured", "iroda",
)


# ---------------------------------------------------------------- files

def load_yaml(path: Path):
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_config() -> dict:
    return load_yaml(BOT / "config.yaml")


def load_taxonomy() -> dict:
    return load_yaml(BOT / "taxonomy.yaml")


def max_new(cfg: dict | None = None) -> int:
    """Companies per run: BOT_MAX_NEW (manual run input) wins over config.yaml."""
    env = os.environ.get("BOT_MAX_NEW", "").strip()
    if env.isdigit() and int(env) > 0:
        return min(int(env), 200)
    return int((cfg or load_config()).get("max_new_companies_per_run", 30))


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def append_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


def inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def bot_path(arg: str, must_be_under: Path = BOT) -> Path:
    """Resolve a path given on the command line and refuse anything outside bot/."""
    p = Path(arg)
    if not p.is_absolute():
        p = ROOT / p
    if not inside(p, must_be_under):
        die(f"refusing path outside {rel(must_be_under)}: {arg}")
    return p


def rel(path: Path) -> str:
    """Path for messages: relative to the repository when possible."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def die(msg: str, code: int = 2):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def today() -> str:
    return _dt.date.today().isoformat()


def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def run_id() -> str:
    return os.environ.get("BOT_RUN_ID") or _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%d-%H%M")


# ---------------------------------------------------------------- sheet url

def sheet_url() -> str:
    env = os.environ.get("SHEET_WEBAPP_URL", "").strip()
    if env:
        return env
    script = (ROOT / "script.js").read_text(encoding="utf-8", errors="replace")
    m = re.search(r"SHEET_URL\s*=\s*[\"'](https://script\.google\.com/[^\"']+)[\"']", script)
    if not m:
        die("SHEET_URL not found in script.js and SHEET_WEBAPP_URL is not set")
    return m.group(1)


# ---------------------------------------------------------------- normalisation

def strip_accents(text: str) -> str:
    text = text.replace("ß", "ss").replace("ı", "i").replace("ł", "l").replace("Ł", "L")
    text = text.replace("ø", "o").replace("Ø", "O").replace("æ", "ae").replace("Æ", "AE")
    text = text.replace("đ", "d").replace("Đ", "D")
    norm = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in norm if not unicodedata.combining(ch))


def name_key(name: str) -> str:
    """Comparable key for a company name: lowercase, no accents, no legal form."""
    if not name:
        return ""
    text = strip_accents(str(name)).lower()
    text = text.replace("&", " and ").replace("+", " and ")
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    words = [w for w in text.split() if w]
    while len(words) > 1 and (words[-1] in LEGAL_SUFFIXES or len(words[-1]) == 1 or words[-1] == "and"):
        words.pop()
    core = [w for w in words if w not in {"and", "the"}]
    if not core:
        core = words
    return "".join(core)


_TWO_LEVEL = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "ltd.uk", "plc.uk", "me.uk",
    "com.tr", "org.tr", "net.tr", "gen.tr", "edu.tr", "av.tr",
    "com.pl", "net.pl", "org.pl", "waw.pl", "biz.pl",
    "co.at", "or.at", "ac.at", "gv.at",
    "com.pt", "org.pt", "com.es", "org.es", "nom.es",
    "com.gr", "org.gr", "com.cy", "org.cy", "com.mt", "org.mt",
    "co.rs", "org.rs", "in.rs", "com.ua", "org.ua", "in.ua", "kiev.ua",
    "com.hr", "com.mk", "org.mk", "com.ro", "org.ro", "co.it",
    "co.hu", "com.lv", "com.de", "co.nl", "co.no", "com.ee",
    "co.il", "com.au", "co.jp", "com.cn", "com.tw", "co.za", "com.br",
}


def host_of(url: str) -> str:
    if not url:
        return ""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return ""
    host = host.lower().strip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def registrable_domain(url: str) -> str:
    host = host_of(url)
    if not host or re.fullmatch(r"[0-9.]+", host):
        return host
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def domain_matches(domain: str, blocked: str) -> bool:
    domain = domain.lower()
    blocked = blocked.lower()
    return domain == blocked or domain.endswith("." + blocked)


def is_blocked_link(url: str, blocked) -> bool:
    """True when a link points to a blocked site: a directory, social network or job board.

    Compares the full host as well as the registrable domain, so an entry such as
    uptec.up.pt blocks https://uptec.up.pt/... without blocking every site under up.pt.
    """
    host = host_of(url)
    dom = registrable_domain(url)
    return any(domain_matches(host, b) or domain_matches(dom, b) for b in blocked if b)


# ---------------------------------------------------------------- live data

def load_live() -> list[dict]:
    path = WORK / "live.json"
    if not path.exists():
        die("bot/work/live.json missing: run python3 bot/scripts/fetch_live.py first")
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return [r for r in data if isinstance(r, dict) and str(r.get("company", "")).strip()]


def known_index(include_backlog: bool = False) -> dict:
    """Names and domains we already have (site + earlier bot runs)."""
    names: dict[str, str] = {}
    domains: dict[str, str] = {}
    blocked = set(load_taxonomy().get("blocked_link_domains", []))
    for src in source_domains():
        blocked.add(src)

    def add(name, link, origin):
        key = name_key(name)
        if key and key not in names:
            names[key] = origin
        dom = registrable_domain(link or "")
        if dom and not is_blocked_link(link or "", blocked) and dom not in domains:
            domains[dom] = origin

    if (WORK / "live.json").exists():
        for r in load_live():
            add(r.get("company", ""), r.get("link", ""), f"site id {r.get('id', '?')}")
    for r in read_jsonl(STATE / "seen.jsonl"):
        add(r.get("company", ""), r.get("link", "") or r.get("website", ""), f"bot {r.get('status', 'seen')} {r.get('run_id', '')}".strip())
    if include_backlog:
        for r in read_jsonl(STATE / "backlog.jsonl"):
            add(r.get("company", ""), r.get("website", ""), "backlog")
    return {"names": names, "domains": domains}


def source_domains() -> set[str]:
    path = STATE / "sources.yaml"
    if not path.exists():
        return set()
    data = load_yaml(path)
    out = set()
    for s in data.get("sources", []) or []:
        dom = registrable_domain(s.get("url", ""))
        if dom:
            out.add(dom)
    return out


def blocked_domains() -> set[str]:
    blocked = set(d.lower() for d in load_taxonomy().get("blocked_link_domains", []))
    return blocked | source_domains()


def is_role_email(email: str) -> bool:
    """True for shared mailboxes such as info@ or jobs@, false for personal ones."""
    local = email.split("@", 1)[0].lower()
    tokens = [t for t in re.split(r"[._+\-]+", local) if t] or [local]
    for tok in tokens:
        for word in ROLE_EMAIL_WORDS:
            if len(word) <= 3:
                if tok == word:
                    return True
            elif tok.startswith(word):
                return True
    return False
