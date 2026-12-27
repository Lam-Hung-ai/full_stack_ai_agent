"""Opaque single-use and bearer tokens (sessions, letters, share links)."""

import hashlib
import secrets


def new_token() -> str:
    return secrets.token_urlsafe(48)


def digest(token: str) -> str:
    """Tokens are stored as SHA-256 digests; the raw value only reaches the client."""
    return hashlib.sha256(token.encode()).hexdigest()
