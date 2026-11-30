"""Point BillyBot's Telegram token at a webhook URL (or inspect/clear it).

Telegram allows exactly one webhook per bot token, so this script is also the
cutover and the rollback switch between the FastAPI bot and any previous host
(n8n, etc.) — whoever is registered gets the traffic.

    python scripts/set_telegram_webhook.py info
    python scripts/set_telegram_webhook.py set https://<railway-host>/telegram/webhook
    python scripts/set_telegram_webhook.py delete

`set` sends TELEGRAM_WEBHOOK_SECRET as Telegram's secret_token, which the
/telegram/webhook endpoint requires on every incoming update — set the same
value in the API's environment first, or the bot will 401 everything.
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
TELEGRAM_WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET") or None

USAGE = "Uso: python scripts/set_telegram_webhook.py info | set <url> | delete"


def _call(method: str, payload: dict | None = None) -> dict:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    return httpx.post(url, json=payload or {}, timeout=20).json()


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set (check your .env)")

    args = sys.argv[1:]
    if not args:
        raise SystemExit(USAGE)
    command = args[0]

    if command == "info":
        info = _call("getWebhookInfo").get("result", {})
        print(f"url:                  {info.get('url') or '(none — the bot is in polling mode)'}")
        print(f"pending updates:      {info.get('pending_update_count', 0)}")
        if info.get("last_error_message"):
            print(f"last error:           {info['last_error_message']} (date {info.get('last_error_date')})")
        else:
            print("last error:           (none)")
        return

    if command == "set":
        if len(args) < 2:
            raise SystemExit(USAGE)
        if not TELEGRAM_WEBHOOK_SECRET:
            raise SystemExit(
                "TELEGRAM_WEBHOOK_SECRET is not set. Generate one with "
                "`openssl rand -hex 24`, put it in .env and in the API service variables."
            )
        payload = {
            "url": args[1],
            "secret_token": TELEGRAM_WEBHOOK_SECRET,
            "allowed_updates": ["message", "edited_message", "callback_query"],
            # The previous host may have queued updates we don't want replayed
            # into the new one as a burst of duplicate expenses.
            "drop_pending_updates": True,
        }
        print(_call("setWebhook", payload))
        return

    if command == "delete":
        print(_call("deleteWebhook", {"drop_pending_updates": True}))
        return

    raise SystemExit(USAGE)


if __name__ == "__main__":
    main()
