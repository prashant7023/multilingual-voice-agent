"""Point the Plivo number at AU Saathi, and put it back afterwards.

    uv run poe plivo-link                 # dry run: shows what would change, changes nothing
    uv run poe plivo-link -- --yes        # create/update the AU Saathi application, link the number
    uv run poe plivo-link -- --restore --yes   # relink the number to the application it had before

The number's previous application is saved to .plivo-previous-app (git-ignored) before any
change, so --restore can put it back exactly.
"""

import argparse
import json
import sys

import httpx
from dotenv import dotenv_values

from aus_agent.config import REPO_ROOT, get_settings

APP_NAME = "test-call"
SAVED = REPO_ROOT / ".plivo-previous-app"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    p = argparse.ArgumentParser(prog="plivo-link")
    p.add_argument("--yes", action="store_true", help="actually make the change")
    p.add_argument("--restore", action="store_true", help="relink the previous application")
    args = p.parse_args()

    s = get_settings()
    raw = (
        dotenv_values(REPO_ROOT / ".env").get("PLIVO_INBOUND_NUMBER") or ""
    )  # not an agent setting
    number = "".join(c for c in raw if c.isdigit())
    if not (s.plivo_auth_id and number):
        raise SystemExit("Set PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN and PLIVO_INBOUND_NUMBER in .env")
    base = f"https://api.plivo.com/v1/Account/{s.plivo_auth_id}"
    http = httpx.Client(auth=(s.plivo_auth_id, s.plivo_auth_token.get_secret_value()), timeout=30)

    current = http.get(f"{base}/Number/{number}/").raise_for_status().json()
    current_app = (current.get("application") or "").rstrip("/").split("/")[-1] or None
    print(f"Number +{number} is linked to application {current_app}")

    if args.restore:
        if not SAVED.exists():
            raise SystemExit("Nothing saved to restore.")
        previous = json.loads(SAVED.read_text())["app_id"]
        print(f"Would relink +{number} to {previous}.")
        if args.yes:
            http.post(f"{base}/Number/{number}/", json={"app_id": previous}).raise_for_status()
            print("Restored.")
        return

    if not s.public_base_url.startswith("https://"):
        raise SystemExit("Set PUBLIC_BASE_URL to the https ngrok URL first.")
    answer = f"{s.public_base_url.rstrip('/')}/plivo/answer"
    hangup = f"{s.public_base_url.rstrip('/')}/plivo/hangup"
    apps = http.get(f"{base}/Application/", params={"limit": 50}).raise_for_status().json()
    ours = next((a for a in apps["objects"] if a["app_name"] == APP_NAME), None)
    print(f"Would {'update' if ours else 'create'} application {APP_NAME}: answer {answer}")
    print(f"Would link +{number} to it (saving {current_app} for --restore).")
    if not args.yes:
        print("Dry run: nothing changed. Add --yes to apply.")
        return

    body = {"answer_url": answer, "answer_method": "POST",
            "hangup_url": hangup, "hangup_method": "POST"}  # fmt: skip
    if ours:
        app_id = ours["app_id"]
        http.post(f"{base}/Application/{app_id}/", json=body).raise_for_status()
    else:
        app_id = http.post(f"{base}/Application/", json={"app_name": APP_NAME, **body}) \
            .raise_for_status().json()["app_id"]  # fmt: skip
    if current_app and current_app != app_id and not SAVED.exists():
        SAVED.write_text(json.dumps({"number": number, "app_id": current_app}))
    http.post(f"{base}/Number/{number}/", json={"app_id": app_id}).raise_for_status()
    print(f"Linked +{number} to {APP_NAME} ({app_id}). Restore later with --restore --yes.")


if __name__ == "__main__":
    main()
