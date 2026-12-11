#!/usr/bin/env python3
"""
One-command setup for the automatic Google Business Profile post. Run on your Mac:

    python3 <(curl -s https://raw.githubusercontent.com/voostervu/nalawtx-website/main/.github/scripts/gbp_setup.py)

What it does:
  1. Finds the client secret: the client_secret_*.json file Google let you
     download (it looks in Downloads and Desktop), or asks you to paste it.
  2. Opens your browser so you can sign in and click Allow.
  3. Finds the firm's Business Profile account and location.
  4. Saves the five values as GitHub repo secrets with the GitHub CLI (gh).
     Without gh, it copies them to your clipboard one at a time so you can
     paste them into GitHub. Secret values are never printed on screen.

Standard library only; nothing to install.
"""

import getpass
import glob
import http.server
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser

REPO = "voostervu/nalawtx-website"
CLIENT_ID = "594166128877-osqctkgndo3av030i49k948sni003l8e.apps.googleusercontent.com"  # not a secret
SCOPE = "https://www.googleapis.com/auth/business.manage"
PORT = 8765
REDIRECT = f"http://localhost:{PORT}/"
SECRETS_PAGE = f"https://github.com/{REPO}/settings/secrets/actions/new"
CLIENT_PAGE = ("https://console.cloud.google.com/auth/clients/" + CLIENT_ID + "?project=na-law-business-profile")


def stop(message):
    sys.exit("\nSTOPPED: " + message + "\n")


def find_client():
    """Return (client_id, client_secret) from a downloaded JSON file, or by asking."""
    files = []
    for folder in ("~/Downloads", "~/Desktop", "~/Documents", "."):
        files += glob.glob(os.path.join(os.path.expanduser(folder), "client_secret*.json"))
    for path in sorted(files, key=os.path.getmtime, reverse=True):
        try:
            data = json.load(open(path, encoding="utf-8"))
            block = data.get("installed") or data.get("web") or {}
            if block.get("client_id") == CLIENT_ID and block.get("client_secret"):
                print(f"Using the client secret file: {path}")
                return block["client_id"], block["client_secret"]
        except (OSError, ValueError):
            continue
    print("No downloaded client secret file found for this app.")
    print("Paste the client secret (it starts with GOCSPX-). Nothing will show as you paste; then press Return.")
    print(f"If you do not have it, create a new one here, under 'Client secrets':\n  {CLIENT_PAGE}")
    secret = getpass.getpass("Client secret: ").strip()
    if not secret.startswith("GOCSPX-"):
        stop("That does not look like a client secret. It starts with GOCSPX-.")
    return CLIENT_ID, secret


def sign_in(client_id, client_secret):
    """Run the browser sign-in and return (refresh_token, access_token)."""
    state = secrets.token_urlsafe(16)
    result = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state and "code" in q:
                result["code"] = q["code"][0]
                msg = "Done. You can close this tab and go back to Terminal."
            else:
                result["error"] = q.get("error", ["cancelled"])[0]
                msg = "Sign-in failed or was cancelled. Go back to Terminal."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def log_message(self, *a):
            pass

    try:
        server = http.server.HTTPServer(("localhost", PORT), Handler)
    except OSError:
        stop("An earlier run of this setup is still open. Close every other Terminal window and run it again.")
    thread = threading.Thread(target=server.handle_request)
    thread.start()
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": REDIRECT, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state,
    })
    print("\nOpening your browser. Sign in with the Google account that manages the firm's profile.")
    print("At 'Google hasn't verified this app', click Advanced, then 'Go to ... (unsafe)', then Allow.")
    print("If the browser does not open, visit:\n" + url)
    webbrowser.open(url)
    thread.join()
    server.server_close()
    if "code" not in result:
        stop(f"Google did not complete the sign-in ({result.get('error', 'no code received')}). Run the setup again.")

    data = urllib.parse.urlencode({
        "code": result["code"], "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": REDIRECT, "grant_type": "authorization_code",
    }).encode()
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=30) as r:
            tokens = json.load(r)
    except urllib.error.HTTPError as exc:
        try:
            reason = json.loads(exc.read().decode()).get("error", "")
        except ValueError:
            reason = ""
        if reason == "invalid_client":
            stop("Google rejected the client secret. Create a new one under 'Client secrets' here and run the setup "
                 f"again:\n  {CLIENT_PAGE}")
        stop(f"Google refused to issue the sign-in token ({exc.code} {reason}).")
    if not tokens.get("refresh_token"):
        stop("Google did not return a long-lived token. Remove this app at https://myaccount.google.com/permissions "
             "and run the setup again.")
    return tokens["refresh_token"], tokens["access_token"]


def get_json(url, token):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        stop(f"Signed in, but Google refused to list the Business Profile ({exc.code}): {exc.read().decode()[:400]}")


def find_location(access):
    found = []
    for acct in get_json("https://mybusinessaccountmanagement.googleapis.com/v1/accounts", access).get("accounts", []):
        locs = get_json(
            f"https://mybusinessbusinessinformation.googleapis.com/v1/{acct['name']}/locations"
            "?readMask=name,title&pageSize=100", access)
        for loc in locs.get("locations", []):
            found.append((acct["name"].split("/")[1], loc["name"].split("/")[1], loc.get("title", "")))
    if not found:
        stop("This Google account does not manage any Business Profile. Sign in with the account that owns the "
             "firm's profile and run the setup again.")
    firm = [f for f in found if "nguyen" in f[2].lower()]
    if len(firm) == 1 or len(found) == 1:
        choice = (firm or found)[0]
    else:
        print("\nMore than one profile was found:")
        for i, (_, _, title) in enumerate(found, 1):
            print(f"  {i}. {title}")
        pick = input("Type the number of the firm's profile and press Return: ").strip()
        if not pick.isdigit() or not 1 <= int(pick) <= len(found):
            stop("That was not one of the numbers listed.")
        choice = found[int(pick) - 1]
    print(f"\nProfile found: {choice[2]}")
    return choice[0], choice[1]


def save_with_gh(values):
    gh = shutil.which("gh")
    if not gh:
        return False
    if subprocess.run([gh, "auth", "status"], capture_output=True).returncode != 0:
        print("\nThe GitHub CLI is installed but not signed in. (To use it next time: gh auth login)")
        return False
    for name, value in values.items():
        done = subprocess.run([gh, "secret", "set", name, "--repo", REPO], input=value.encode(), capture_output=True)
        if done.returncode != 0:
            print(f"\nGitHub would not save {name}: {done.stderr.decode().strip()[:300]}")
            return False
        print(f"  saved {name}")
    return True


def save_by_hand(values):
    copy = shutil.which("pbcopy")
    print("\nSaving by hand. A GitHub page will open. For each of the five:")
    print("  type the Name shown here, click in the Secret box, press Cmd+V, click 'Add secret'.")
    input("Press Return to start...")
    for i, (name, value) in enumerate(values.items(), 1):
        webbrowser.open(SECRETS_PAGE)
        if copy:
            subprocess.run([copy], input=value.encode())
            print(f"\n{i} of 5   Name:  {name}\n          The value is on your clipboard. Paste it into the Secret box.")
        else:
            print(f"\n{i} of 5   Name:  {name}\n          Value: {value}")
        input("          Press Return after you click 'Add secret'...")
    if copy:
        subprocess.run([copy], input=b"")


def main():
    print("Google Business Profile automatic post: one-time setup\n")
    client_id, client_secret = find_client()
    refresh, access = sign_in(client_id, client_secret)
    account, location = find_location(access)
    values = {
        "GBP_CLIENT_ID": client_id,
        "GBP_CLIENT_SECRET": client_secret,
        "GBP_REFRESH_TOKEN": refresh,
        "GBP_ACCOUNT_ID": account,
        "GBP_LOCATION_ID": location,
    }
    print("\nSaving the five values to GitHub...")
    if not save_with_gh(values):
        save_by_hand(values)
    print("\nAll five are saved. Tell Claude 'done' and it will run the sign-in test.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelled.")
