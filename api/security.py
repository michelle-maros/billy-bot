"""Auth for the guarded API — two credential kinds gate three route groups
(see .claude/memory/022-mobile-api-host-vercel-single-tenant-auth.md):
`require_api_key` for the bot/machine surface (shared secret, internal only),
`require_user` for the browser/mobile surface (a real Supabase Auth JWT), and
`require_api_key_or_user` for reads both clients need. See also
docs/telegram-bot.md.

Note the in-process bot (api/telegram_webhook.py) calls api/main.py's endpoint
functions directly rather than over HTTP, so these dependencies only gate
genuine external HTTP callers."""
import logging
import os

import jwt
from fastapi import Header, HTTPException

log = logging.getLogger(__name__)

BOT_API_KEY = os.environ.get("BOT_API_KEY") or None

# Project Settings → API → JWT Settings → "JWT Secret" in the Supabase
# dashboard — the legacy HS256 shared secret. Only used as a fallback: newer
# Supabase projects (this one included, confirmed via SUPABASE_GET_PROJECT_
# SIGNING_KEYS on 2026-08-03 — its HS256 key is "previously_used", ES256 is
# "in_use") sign tokens with an asymmetric key instead, which this shared
# secret cannot verify at all. Single-tenant, no RLS (see [[017]]): the API
# still connects as table owner, so this dependency is a yes/no login gate,
# not a per-user data filter.
SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET") or None

# Project Settings → API → Project URL. Used to build the JWKS endpoint
# (<url>/auth/v1/.well-known/jwks.json) for verifying asymmetric-key tokens
# (ES256/RS256/EdDSA) — Supabase's current default for new projects, and
# what lets key rotation (as above) keep working with zero redeploy: PyJWKClient
# fetches/caches keys by `kid` and refetches on an unrecognized one, so a
# rotated-in key is picked up automatically instead of needing a new secret
# copied into an env var every time.
SUPABASE_URL = (os.environ.get("SUPABASE_URL") or "").rstrip("/") or None
_jwks_client = jwt.PyJWKClient(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json") if SUPABASE_URL else None

# Optional comma-separated allowlist of login emails. A valid Supabase JWT only
# proves "someone has an account on this Supabase project" — and while sign-ups
# are open on the project, that is anyone who registers through /login. Set this
# (on Railway) to the owner's email(s) so every other account is refused even
# with a valid token. Unset = previous behavior (any authenticated user).
ALLOWED_USER_EMAILS = {
    e.strip().lower() for e in (os.environ.get("ALLOWED_USER_EMAILS") or "").split(",") if e.strip()
}


def _check_allowed_user(claims: dict) -> dict:
    if ALLOWED_USER_EMAILS and (claims.get("email") or "").lower() not in ALLOWED_USER_EMAILS:
        raise HTTPException(status_code=403, detail="Esta cuenta no tiene acceso a esta aplicación.")
    return claims


def require_api_key(x_api_key: str = Header(default=None)) -> None:
    if not BOT_API_KEY:
        # Answer like any wrong key: a 500 here told unauthenticated callers
        # which secret the server is missing. The owner sees the cause in the log.
        log.warning("BOT_API_KEY is not configured: rejecting an API-key request")
        raise HTTPException(status_code=401, detail="Missing or invalid API key")
    if x_api_key != BOT_API_KEY:
        raise HTTPException(status_code=401, detail="Missing or invalid API key")


def require_user(authorization: str = Header(default=None)) -> dict:
    """Verifies a Supabase Auth JWT (Authorization: Bearer <jwt>) for the
    browser/mobile surface. Returns the decoded token claims (sub = user id,
    email, ...) so callers can use them later if the app ever needs per-user
    behavior; today nothing reads the return value, since the app is
    single-tenant.

    Picks the verification path from the token's own header instead of a
    fixed algorithm, so this works whether a given Supabase project still
    uses the legacy HS256 shared secret or has moved to asymmetric signing
    keys (this project's current state) — a fresh clone's project could be
    either depending on when it was created."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Falta el header Authorization: Bearer <token>")
    token = authorization[len("Bearer "):]
    try:
        alg = jwt.get_unverified_header(token).get("alg")
        if alg == "HS256":
            if not SUPABASE_JWT_SECRET:
                raise HTTPException(status_code=500, detail="SUPABASE_JWT_SECRET is not configured on the server")
            return _check_allowed_user(
                jwt.decode(token, SUPABASE_JWT_SECRET, algorithms=["HS256"], audience="authenticated")
            )
        if not _jwks_client:
            raise HTTPException(status_code=500, detail="SUPABASE_URL is not configured on the server")
        signing_key = _jwks_client.get_signing_key_from_jwt(token)
        return _check_allowed_user(
            jwt.decode(token, signing_key.key, algorithms=["ES256", "RS256", "EdDSA"], audience="authenticated")
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail=f"Invalid or expired token: {exc}")


def require_api_key_or_user(x_api_key: str = Header(default=None), authorization: str = Header(default=None)) -> None:
    """For GET routes both BillyBot (X-API-Key) and the future mobile/browser
    client (Supabase JWT) need — the "shared" group of the three-route-group
    model in .claude/memory/022-mobile-api-host-vercel-single-tenant-auth.md.
    Accepts either credential; do not use this on /context, /pending/*, or
    /email_candidates/*, which are bot conversation state and stay
    require_api_key-only."""
    if BOT_API_KEY and x_api_key == BOT_API_KEY:
        return
    if authorization:
        require_user(authorization)
        return
    raise HTTPException(status_code=401, detail="Missing or invalid API key or user token")
