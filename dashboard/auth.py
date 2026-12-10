"""Admin session policy shared by main and Aging workspaces."""
from flask import current_app, session
import hmac
import secrets
from urllib.parse import urlsplit, unquote


def is_admin():
    return bool(current_app.config.get("ADMIN_AUTH_READY") and session.get("is_admin") is True
                and session.get("auth_version") == 2)


def csrf_token():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def valid_csrf(value):
    token = session.get("csrf_token")
    return bool(token and isinstance(value, str) and hmac.compare_digest(token.encode(), value.encode()))


def safe_next(value, default="/"):
    """Permit local absolute paths only, including after URL decoding."""
    if not isinstance(value, str):
        return default
    candidate = value.strip()
    for _ in range(3):
        if not candidate.startswith("/") or candidate.startswith("//") or "\\" in candidate or any(ord(c) < 32 or ord(c) == 127 for c in candidate):
            return default
        try:
            parts = urlsplit(candidate)
        except ValueError:
            return default
        if parts.scheme or parts.netloc:
            return default
        decoded = unquote(candidate)
        if decoded == candidate:
            return value.strip()
        candidate = decoded
    return default
