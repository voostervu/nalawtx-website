#!/usr/bin/env python3
"""Tell Bing (and other IndexNow search engines) about new or changed pages.

Usage: python .github/scripts/indexnow.py                      # submit every URL in sitemap.xml
       python .github/scripts/indexnow.py <url> ...            # submit specific URLs
       python .github/scripts/indexnow.py --changed <old> <new>  # submit pages changed between two commits

Add --dry-run to print the URLs without sending them, and --strict to exit with an
error when the submission is rejected (the default is to never fail a publish).

ChatGPT and Copilot draw on Bing's index, so this gets new posts in front of them
sooner. The key below is public by design: it matches the key file at the site root.
"""
import json
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

HOST = "nalawtx.com"
SITE = f"https://{HOST}"
KEY = "ff14c766c093599c747b6ad069948ad8"
ROOT = pathlib.Path(__file__).resolve().parents[2]
ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 10000  # IndexNow accepts up to 10,000 URLs per request
SKIP_FILES = {"404.html"}


def clean_url(rel):
    """Map a file path to the address the site serves it at (no .html, folders end in /)."""
    if rel == "index.html":
        return f"{SITE}/"
    if rel.endswith("/index.html"):
        return f"{SITE}/{rel[:-len('index.html')]}"
    return f"{SITE}/{rel[:-len('.html')]}"


def page_url(rel):
    """URL for one .html file, or None when the page should not be submitted."""
    if rel.startswith(".") or rel in SKIP_FILES or not rel.endswith(".html"):
        return None
    path = ROOT / rel
    if not path.exists():  # deleted page: tell the search engine the old address changed
        return clean_url(rel)
    text = path.read_text(encoding="utf-8", errors="replace")
    if re.search(r'<meta[^>]+name="robots"[^>]*noindex', text, re.I):
        return None
    canonical = re.search(r'<link\s+rel="canonical"\s+href="([^"]+)"', text, re.I)
    if canonical and canonical.group(1).startswith(SITE + "/"):
        return canonical.group(1)
    return clean_url(rel)


def changed_urls(old, new):
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", old, new, "--", "*.html"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    urls = []
    for rel in out.splitlines():
        url = page_url(rel.strip())
        if url and url not in urls:
            urls.append(url)
    return urls


def sitemap_urls():
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))


def submit(urls):
    """POST one batch. Returns True when IndexNow accepted it."""
    body = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"{SITE}/{KEY}.txt",
        "urlList": urls,
    }).encode()
    req = urllib.request.Request(
        ENDPOINT, data=body, headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(f"[indexnow] submitted {len(urls)} URL(s): HTTP {resp.status}")
            return True
    except urllib.error.HTTPError as exc:
        print(f"[indexnow] rejected: HTTP {exc.code} {exc.read().decode(errors='replace')[:300]}")
    except Exception as exc:
        print(f"[indexnow] could not submit: {exc}")
    return False


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    strict = "--strict" in args
    args = [a for a in args if a not in ("--dry-run", "--strict")]

    if args[:1] == ["--changed"]:
        if len(args) != 3:
            sys.exit("usage: indexnow.py --changed <old-commit> <new-commit>")
        urls = changed_urls(args[1], args[2])
    else:
        urls = [a for a in args if a.startswith("https://")] or sitemap_urls()

    if not urls:
        print("[indexnow] no pages to submit")
        return
    for url in urls:
        print(f"  {url}")
    if dry:
        print(f"[indexnow] dry run: {len(urls)} URL(s) not sent")
        return
    ok = all([submit(urls[i:i + BATCH]) for i in range(0, len(urls), BATCH)])
    if strict and not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
