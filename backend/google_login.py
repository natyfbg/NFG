"""Continue with Google (the rules are in social_login.py). Off until GOOGLE_CLIENT_ID and
GOOGLE_CLIENT_SECRET are set in Render → Environment."""

from __future__ import annotations

import os
import urllib.parse

import social_login

CLIENT_ID = (os.getenv("GOOGLE_CLIENT_ID") or "").strip()
CLIENT_SECRET = (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip()
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address, not a secret)
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


def _ask(code: str, redirect_uri: str) -> dict:
    return social_login.post(
        TOKEN_URL,
        {
            "code": code,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
    )


class Google(social_login.Provider):
    name, label = "google", "Google"

    def enabled(self) -> bool:
        return bool(CLIENT_ID and CLIENT_SECRET)

    def address(self, redirect_uri: str, state: str, nonce: str) -> str:
        query = {
            "client_id": CLIENT_ID,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "nonce": nonce,
            "prompt": "select_account",
        }
        return f"{AUTH_URL}?{urllib.parse.urlencode(query)}"

    def who_is(self, code: str, redirect_uri: str, nonce: str) -> dict:
        said = social_login.read_id(_ask(code, redirect_uri), ISSUERS, CLIENT_ID, nonce)
        if not said["email"]:
            raise social_login.SignInError("no checked email address")
        return {"sub": said["sub"], "email": said["email"]}


google = Google()
