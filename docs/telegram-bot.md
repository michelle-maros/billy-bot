# Telegram bot (BillyBot)

Optional. The bot lets you log movements in natural language ("spent 50 on
groceries with card X"). It replies in Spanish. Nothing is written until you
tap the confirm button on the numbered summary.

It is a webhook on the same FastAPI service as the API: Telegram calls
`POST /telegram/webhook`, `api/telegram_webhook.py` runs a Claude agent with 11
tools, and the tools call the endpoint functions in `api/main.py` in process.
All writes go through `db/queries.py`.

## Setup

1. Create a bot with @BotFather and copy the token.
2. Set these variables on the service that runs the API (see `.env.example`):
   `DATABASE_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`
   (`openssl rand -hex 24`), `ANTHROPIC_API_KEY`, `BOT_API_KEY`,
   `SUPABASE_URL`, `ALLOWED_USER_EMAILS`.
3. Leave `TELEGRAM_ALLOWED_CHAT_ID` empty on the first run. Message the bot, it
   replies with your chat id. Set the variable and redeploy. Only that chat is
   served after that. A partner's chat goes in `TELEGRAM_ALLOWED_CHAT_ID_PARTNER`.
4. Register the webhook (Telegram allows one webhook per token):

   ```bash
   python scripts/set_telegram_webhook.py set https://<your-api-host>/telegram/webhook
   python scripts/set_telegram_webhook.py info
   ```

## Behaviour worth knowing

- Typing exactly "confirma" or "cancela" is handled before the agent runs. The
  agent has no tool to confirm.
- Each summary's confirm and cancel buttons carry a fingerprint of the draft.
  An outdated button does nothing, and a double tap cannot save twice.
- Messages from the partner chat are forced server-side to a shared expense on
  the partner's virtual account, whatever the agent inferred.
- "Today" and "this month" use `HOME_TIMEZONE` (default UTC, set yours in `.env`).
- The static half of the system prompt is cached (`cache_control: ephemeral`),
  which cuts the cost of a turn by about 70%. Reordering static and volatile
  parts changes what is cacheable.
- The system prompt is in `api/telegram_webhook.py` (`_static_prompt`,
  `_volatile_prompt`). It has Colombian number conventions ("mil", "k") and
  replies in Spanish. Change both if you use another language or country.
- The model is the `MODEL` constant in the same file.

## Adding a capability

Add an endpoint in `api/main.py`, an entry in `TOOLS` and an `if` in `_run_tool`
in `api/telegram_webhook.py`. Any existing tool shows the shape.

## One-off outbound messages

`python scripts/send_telegram_message.py "text"` sends a message to the owner
(`--chat partner` for the partner). It does not involve the bot process.
