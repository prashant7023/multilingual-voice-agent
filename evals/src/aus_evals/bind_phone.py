"""Link a real phone to a synthetic demo customer, so a call from it is recognised.

    uv run poe bind-phone --last-caller              # whoever last called the AU Saathi number
    uv run poe bind-phone 98XXXXXXXX --cif CIF0000002 --minutes 240
    uv run poe bind-phone --list
    uv run poe bind-phone 98XXXXXXXX --remove

This is the "simulated registration" from the demo controls (POST /demo/bindings), run against
the bank in this process. Phone numbers are shown masked; only a hash is stored.
"""

import argparse
import asyncio
import sys

import httpx

from aus_bank.config import get_settings
from aus_bank.main import create_app
from aus_evals.local import customers

PLIVO_CALLS = "https://api.plivo.com/v1/Account/{aid}/Call/"


def last_caller() -> str:
    """The number that most recently called our Plivo number (from Plivo's call log)."""
    s = get_settings()
    token = s.plivo_auth_token.get_secret_value()
    if not (s.plivo_auth_id and token and s.plivo_inbound_number):
        sys.exit("PLIVO_AUTH_ID, PLIVO_AUTH_TOKEN and PLIVO_INBOUND_NUMBER must be set in .env")
    ours = s.plivo_inbound_number.lstrip("+")
    r = httpx.get(PLIVO_CALLS.format(aid=s.plivo_auth_id), auth=(s.plivo_auth_id, token),
                  params={"limit": 20, "call_direction": "inbound"}, timeout=20)  # fmt: skip
    r.raise_for_status()
    for call in r.json().get("objects", []):  # newest first
        if call.get("to_number", "").lstrip("+") == ours:
            return call["from_number"]
    sys.exit("No inbound call to the AU Saathi number in Plivo's recent log. Call it once first.")


async def run(args: argparse.Namespace) -> None:
    app = create_app()
    headers = {}
    if pw := get_settings().console_password.get_secret_value():
        headers["x-console-password"] = pw
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://bank.local", headers=headers
        ) as bank,  # fmt: skip
    ):
        if args.list:
            r = await bank.get("/demo/bindings")
            r.raise_for_status()
            rows = r.json()
            for b in rows:
                print(f"{b['phone']}  ->  {b['cif_id']}  until {b['expires_at']}")
            print(f"{len(rows)} live binding(s)")
            return
        phone = last_caller() if args.last_caller else args.phone
        if not phone:
            sys.exit("Give a phone number, or --last-caller.")
        if args.remove:
            r = await bank.post("/demo/bindings/remove", json={"phone": phone})
            r.raise_for_status()
            out = r.json()
            print(f"{out['phone']}: {'unlinked' if out['removed'] else 'was not linked'}")
            return
        body = {"phone": phone, "cif_id": args.cif, "minutes": args.minutes}
        r = await bank.post("/demo/bindings", json=body)
        if r.status_code != 200:
            sys.exit(f"Bank refused: {r.status_code} {r.json().get('detail')}")
        out = r.json()
        c = customers()[args.cif]
        print(
            f"{out['bound']} is now {args.cif} ({c.name.split()[0]}) for {out['minutes']} minutes."
        )
        print("To verify on the call (synthetic data):")
        print(f"  date of birth on the keypad: {c.dob.strftime('%d%m%Y')}#")
        print(f"  or debit card last 4:        {c.debit_card.last4}#")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Link a phone to a demo customer.")
    p.add_argument("phone", nargs="?", help="Indian mobile, any format")
    p.add_argument("--last-caller", action="store_true", help="use the last number that called")
    p.add_argument("--cif", default="CIF0000001", help="demo customer (CIF0000001-CIF0000003)")
    p.add_argument("--minutes", type=int, default=240, help="1-240, default 240")
    p.add_argument("--list", action="store_true", help="show live bindings")
    p.add_argument("--remove", action="store_true", help="unlink the phone")
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
