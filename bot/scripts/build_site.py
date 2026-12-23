#!/usr/bin/env python3
"""Copy the website's files to _site/, the only folder Netlify publishes.

Published: the web files in the repository root (WEB_TYPES) and the folders in SITE_FOLDERS. Everything
else in the repository (the bot, notes, settings) stays out of the website.

Links to scripts, styles and pictures get a version made from the file's content
(script.js?v=1f0c9a72be), so browsers load a changed file at once instead of keeping the old one.
Write these links without a version in the repository.

Usage: build_site.py      (netlify.toml runs it before every deploy; standard library only)
A page that needs a file which is not published stops the build, and the site stays as it was.
"""
from __future__ import annotations

import hashlib
import html
import posixpath
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = "_site"
SITE_FOLDERS = ("internships", "share")
WEB_TYPES = {".html", ".css", ".js", ".txt", ".xml", ".webmanifest", ".woff2",
             ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".ico"}
VERSIONED = {".css", ".js", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".ico"}
LINK_RE = re.compile(r"""(\s(?:src|href)=)(["'])(.*?)\2""")


def site_files(root: Path) -> list[str]:
    """The files to publish, as paths from the repository root. No hidden files, no symbolic links."""
    paths = list(root.iterdir())
    for folder in SITE_FOLDERS:
        if not (root / folder).is_dir():
            sys.exit(f"the folder {folder}/ is missing")
        paths += (root / folder).rglob("*")
    found = []
    for path in paths:
        name = path.relative_to(root)
        hidden = any(part.startswith(".") for part in name.parts)
        if path.is_file() and not path.is_symlink() and not hidden and path.suffix.lower() in WEB_TYPES:
            found.append(name.as_posix())
    return sorted(found)


def add_versions(page: str, text: str, versions: dict[str, str]) -> str:
    """The page with a version on every link to one of the site's own scripts, styles and pictures."""
    def link(match: re.Match) -> str:
        attribute, quote, url = match.groups()
        target = urlsplit(html.unescape(url))
        suffix = posixpath.splitext(target.path)[1].lower()
        if target.scheme or target.netloc or not suffix:
            return match.group(0)  # another website, or a page such as /internships/germany/
        name = posixpath.normpath(posixpath.join("/", posixpath.dirname(page), unquote(target.path))).lstrip("/")
        if name not in versions:
            sys.exit(f"{page} needs {name}, which is not published (see WEB_TYPES and SITE_FOLDERS)")
        if suffix not in VERSIONED:
            return match.group(0)
        return f"{attribute}{quote}{target.path}?v={versions[name]}{quote}"

    return LINK_RE.sub(link, text)


def build(root: Path, out: Path) -> list[str]:
    """Write the site to the folder `out` and return the published files."""
    files = site_files(root)
    if "index.html" not in files:
        sys.exit("index.html is missing")
    versions = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()[:10] for name in files}
    for name in files:
        data = (root / name).read_bytes()
        if name.endswith(".html"):
            data = add_versions(name, data.decode("utf-8"), versions).encode("utf-8")
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return files


def main() -> int:
    out = ROOT / OUT_DIR
    shutil.rmtree(out, ignore_errors=True)
    files = build(ROOT, out)
    print(f"{OUT_DIR}/: {len(files)} files, {sum(name.endswith('.html') for name in files)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
