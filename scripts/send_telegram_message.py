"""Send a one-off Telegram message to the owner's (or the partner's) chat —
for scheduled summaries and alerts. A pure outbound send: it touches no bot state.

    python scripts/send_telegram_message.py "message text"
    python scripts/send_telegram_message.py --chat partner "message text"   # default: owner

Uses httpx (already a dependency) rather than python-telegram-bot, which was
installed on Railway only for this local script.
"""
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import httpx
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN") or None
_PARTNER_CHAT_ID = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID_PARTNER") or None
_OWNER_CHAT_ID = os.environ.get("TELEGRAM_ALLOWED_CHAT_ID") or None
CHAT_IDS = {
    "owner": _OWNER_CHAT_ID,
    "partner": _PARTNER_CHAT_ID,
}


def send(text: str, chat_id: str) -> None:
    resp = httpx.post(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
        json={"chat_id": chat_id, "text": text},
        timeout=20,
    )
    if resp.status_code != 200:
        # Never print the request URL: it contains the bot token.
        raise SystemExit(f"Telegram sendMessage failed ({resp.status_code}): {resp.text}")


def main():
    args = sys.argv[1:]
    target = "owner"
    if args and args[0] == "--chat":
        if len(args) < 2:
            raise SystemExit("Usage: python scripts/send_telegram_message.py [--chat owner|partner] \"text\"")
        target = args[1]
        args = args[2:]
    if not args:
        raise SystemExit("Usage: python scripts/send_telegram_message.py [--chat owner|partner] \"text\"")
    text = args[0]

    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not set (check your .env)")
    chat_id = CHAT_IDS.get(target)
    if not chat_id:
        raise RuntimeError(f"No chat_id configured for '{target}' (check your .env)")

    send(text, chat_id)


if __name__ == "__main__":
    main()
