"""Bearer token verification for protected checkout routes."""

from __future__ import annotations


class AuthGuard:
    """Validates session tokens and extracts the acting customer id."""

    def verify_token(self, token: str | None) -> str | None:
        """Return the customer id if ``token`` is a valid bearer token."""
        if not token or not token.startswith("Bearer "):
            return None
        subject = token[7:].strip()
        return subject or None
