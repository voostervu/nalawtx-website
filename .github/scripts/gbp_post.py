#!/usr/bin/env python3
"""
Post the newest blog article to the firm's Google Business Profile.

One post per run. Picks the most recent English post in blog/ (by its
article:published_time) that has not been posted yet, turns its headline
and opening paragraph into a Google post with a "Learn more" button that
links to the article, and records the slug in .github/gbp_posted.json so
it is never posted twice.

Only text that already passed the blog pipeline (compliance, sensitivity,
fact check) is used. Nothing new is written by AI here.

Environment:
    GBP_CLIENT_SECRET, GBP_REFRESH_TOKEN   required (see gbp_setup.py)
    GBP_CLIENT_ID, GBP_ACCOUNT_ID, GBP_LOCATION_ID   optional; a default and a lookup are used when unset
    GBP_IMAGE_URL     optional public photo URL to attach to every post
    DRY_RUN=1         print the post instead of publishing it
    CHECK_AUTH=1      test the Google sign-in and profile access; post nothing

Usage:
    python .github/scripts/gbp_post.py [--dry-run] [--check-auth] [--slug SLUG]
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rebuild_blog_index import extract_h1, extract_lede  # noqa: E402

SITE = "https://nalawtx.com"
RAW = "https://raw.githubusercontent.com/voostervu/nalawtx-website/main"
ROOT = Path(__file__).resolve().parents[2]
BLOG = ROOT / "blog"
STATE = ROOT / ".github" / "gbp_posted.json"
MAX_SUMMARY = 1500  # Google's limit for a post's text
FOOTER = "Nguyen & Associates Injury Law Firm · Houston, Texas · Responsible attorney: Vu Nguyen"
# Google rejects posts that contain phone numbers.
PHONE = re.compile(r"\(?\b\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b")


def published(doc: str) -> str:
    m = re.search(r'article:published_time"\s+content="([^"]+)"', doc)
    return m.group(1) if m else ""


def load_state() -> list:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return []


def pick_post(done: set, slug: str = ""):
    posts = []
    for path in BLOG.glob("*.html"):
        if path.name == "index.html":
            continue
        doc = path.read_text(encoding="utf-8")
        posts.append((published(doc), path.stem, doc))
    if slug:
        posts = [p for p in posts if p[1] == slug]
    posts = [p for p in posts if p[1] not in done and p[0]]
    if not posts:
        return None
    return max(posts)  # newest by published date


def build_summary(doc: str, slug: str) -> str:
    title = extract_h1(doc, slug.replace("-", " ").title())
    lede = PHONE.sub("", extract_lede(doc)).strip()
    room = MAX_SUMMARY - len(title) - len(FOOTER) - 6
    if len(lede) > room:
        lede = lede[: room - 3].rsplit(" ", 1)[0] + "..."
    return f"{title}\n\n{lede}\n\n{FOOTER}"


# Only these two are secret. The client ID is public, and the account and location
# numbers are looked up from Google when they are not set.
SECRETS = ("GBP_CLIENT_SECRET", "GBP_REFRESH_TOKEN")
CLIENT_ID = "594166128877-osqctkgndo3av030i49k948sni003l8e.apps.googleusercontent.com"


def client_id() -> str:
    return os.environ.get("GBP_CLIENT_ID", "").strip() or CLIENT_ID


def location_path(token: str) -> str:
    """accounts/<id>/locations/<id> for the firm's profile."""
    acct, loc = (os.environ.get(k, "").strip() for k in ("GBP_ACCOUNT_ID", "GBP_LOCATION_ID"))
    if acct and loc:
        return f"accounts/{acct}/locations/{loc}"

    def get(url):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            sys.exit(f"[gbp] Signed in, but Google refused to list the profile ({exc.code}): {exc.read().decode()[:600]}")

    found = []
    for a in get("https://mybusinessaccountmanagement.googleapis.com/v1/accounts").get("accounts", []):
        locs = get(f"https://mybusinessbusinessinformation.googleapis.com/v1/{a['name']}/locations"
                   "?readMask=name,title&pageSize=100")
        for l in locs.get("locations", []):
            found.append((f"{a['name']}/{l['name']}", l.get("title", "")))
    firm = [f for f in found if "nguyen" in f[1].lower()]
    if len(firm) == 1 or len(found) == 1:
        path, title = (firm or found)[0]
        print(f"[gbp] Profile: {title}")
        return path
    sys.exit(f"[gbp] Could not tell which profile to post to ({len(found)} found). "
             "Set GBP_ACCOUNT_ID and GBP_LOCATION_ID.")


def access_token() -> str:
    missing = [name for name in SECRETS if not os.environ.get(name, "").strip()]
    if missing:
        sys.exit(f"[gbp] These repo secrets are empty or not set: {', '.join(missing)}. "
                 "Run .github/scripts/gbp_setup.py to save them.")
    data = urllib.parse.urlencode({
        "client_id": client_id(),
        "client_secret": os.environ["GBP_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["GBP_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }).encode()
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=30) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as exc:
        # Google's reply here is an error code and a short reason; it never contains the secrets.
        try:
            detail = json.loads(exc.read().decode())
            reason = f"{detail.get('error', '')}: {detail.get('error_description', '')}"
        except ValueError:
            reason = "no details returned"
        sys.exit(f"[gbp] Google refused the sign-in ({exc.code}) - {reason}")


def check_auth() -> int:
    """Sign in and read the profile's posts. Publishes nothing."""
    token = access_token()
    print("[gbp] Sign-in works.")
    url = f"https://mybusiness.googleapis.com/v4/{location_path(token)}/localPosts?pageSize=1"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            json.load(r)
    except urllib.error.HTTPError as exc:
        sys.exit(f"[gbp] Signed in, but Google refused access to the profile's posts ({exc.code}): "
                 f"{exc.read().decode()[:600]}")
    print("[gbp] Access to the profile's posts works. The poster is ready.")
    return 0


def create_post(body: dict) -> dict:
    token = access_token()
    url = f"https://mybusiness.googleapis.com/v4/{location_path(token)}/localPosts"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        sys.exit(f"[gbp] Google rejected the post ({exc.code}): {exc.read().decode()[:800]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--slug", default="", help="post this article instead of the newest")
    ap.add_argument("--pick", action="store_true", help="print the slug that would be posted and stop")
    ap.add_argument("--check-auth", action="store_true", help="test the Google sign-in; post nothing")
    args = ap.parse_args()
    if args.check_auth or os.environ.get("CHECK_AUTH", "") in ("1", "true", "yes"):
        return check_auth()
    dry = args.dry_run or os.environ.get("DRY_RUN", "") in ("1", "true", "yes")

    state = load_state()
    choice = pick_post({s["slug"] for s in state}, args.slug)
    if not choice:
        if args.pick:
            return 0
        print("[gbp] Nothing new to post.")
        return 0
    date, slug, doc = choice
    if args.pick:
        print(slug)
        return 0

    # Until the Google sign-in is set up there is nothing to post with. Skip quietly
    # (with a notice on the run) instead of failing every week; --check-auth still reports it as an error.
    missing = [name for name in SECRETS if not os.environ.get(name, "").strip()]
    if missing and not dry:
        print(f"::warning::Google Business Profile post skipped: the sign-in is not set up yet "
              f"(repo secrets missing: {', '.join(missing)}). Article waiting: {slug}")
        return 0

    body = {
        "languageCode": "en-US",
        "topicType": "STANDARD",
        "summary": build_summary(doc, slug),
        "callToAction": {"actionType": "LEARN_MORE", "url": f"{SITE}/blog/{slug}"},
    }
    # Every post carries an image: the one made for this article, or the fallback set in GBP_IMAGE_URL.
    image = os.environ.get("GBP_IMAGE_URL", "").strip()
    if (ROOT / "assets" / "posts" / f"{slug}.jpg").exists():
        image = f"{RAW}/assets/posts/{slug}.jpg"
    if image:
        body["media"] = [{"mediaFormat": "PHOTO", "sourceUrl": image}]
    elif not dry:
        sys.exit(f"[gbp] No image for this post (assets/posts/{slug}.jpg is missing). Nothing was posted.")

    print(f"[gbp] Article: blog/{slug}.html (published {date})")
    print(json.dumps(body, indent=2, ensure_ascii=False))
    if dry:
        print("[gbp] Dry run: nothing was posted.")
        return 0

    result = create_post(body)
    state.append({"slug": slug, "post": result.get("name", ""), "url": result.get("searchUrl", "")})
    STATE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print(f"[gbp] Posted: {result.get('searchUrl') or result.get('name')}")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(f"posted={slug}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
