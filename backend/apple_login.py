"""Continue with Apple (the rules are in social_login.py). Off until the four APPLE_ settings
are in Render → Environment. An iPhone app that offers Google has to offer this too (App Store
guideline 4.8).

Different from Google:
- There's no fixed secret: for every request we sign a small note with our private key
  (APPLE_PRIVATE_KEY, the text of the .p8 file). It's good for five minutes.
- The answer comes as a form from Apple's own page (social_login.social_posted).
- The website and the app on Android use the Services ID; the iPhone app asks Apple by itself
  and uses its bundle id. A code only works for the one it was made for.
- Someone can hide their address. Apple then makes one that forwards to them, but only mail from
  addresses registered in the Apple account (Services → Email Communication) arrives.
- We keep the token Apple gives us (`apple_token_web`, `apple_token_app`), only to cut the link
  at Apple when someone disconnects or deletes their account, which Apple asks for. It's worth
  nothing without our private key.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import re
import time
import urllib.parse

import social_login

TEAM_ID = (os.getenv("APPLE_TEAM_ID") or "").strip()
KEY_ID = (os.getenv("APPLE_KEY_ID") or "").strip()
PRIVATE_KEY = os.getenv("APPLE_PRIVATE_KEY") or ""
SERVICES_ID = (os.getenv("APPLE_SERVICES_ID") or "").strip()
BUNDLE_ID = "com.qiltsim.app"  # `bundleIdentifier` in mobile/app.json
APPLE = "https://appleid.apple.com"
AUTH_URL = f"{APPLE}/auth/authorize"
SECRET_SECONDS = 5 * 60

log = logging.getLogger(__name__)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _key():
    """The private key, however the .p8 file was pasted: with or without its first and last
    line, on one line or several."""
    from cryptography.hazmat.primitives.serialization import load_der_private_key

    body = re.sub(r"-----[^-]*-----|\\n|\s", "", PRIVATE_KEY)
    try:
        return load_der_private_key(base64.b64decode(body), None)
    except (ValueError, TypeError):
        raise social_login.SignInError("APPLE_PRIVATE_KEY can't be read") from None


def client_secret(client_id: str) -> str:
    """The note that says it's us, signed (ES256)."""
    # Only loaded when someone uses it: it's a big package.
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, utils

    now = int(time.time())
    head = {"alg": "ES256", "kid": KEY_ID}
    body = {"iss": TEAM_ID, "iat": now, "exp": now + SECRET_SECONDS, "aud": APPLE}
    note = ".".join(_b64(json.dumps(part).encode()) for part in (head, {**body, "sub": client_id}))
    r, s = utils.decode_dss_signature(_key().sign(note.encode(), ec.ECDSA(hashes.SHA256())))
    return f"{note}.{_b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


def _ask(path: str, client_id: str, form: dict) -> dict:
    signed = {"client_id": client_id, "client_secret": client_secret(client_id)}
    return social_login.post(f"{APPLE}/auth/{path}", {**signed, **form})


class Apple(social_login.Provider):
    name, label = "apple", "Apple"

    def enabled(self) -> bool:
        return bool(TEAM_ID and KEY_ID and PRIVATE_KEY.strip() and SERVICES_ID)

    def address(self, redirect_uri: str, state: str, nonce: str) -> str:
        query = {
            "client_id": SERVICES_ID,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "response_mode": "form_post",  # Apple insists, for the email address
            "scope": "email",
            "state": state,
            "nonce": nonce,
        }
        return f"{AUTH_URL}?{urllib.parse.urlencode(query)}"

    def who_is(self, code: str, redirect_uri: str, nonce: str) -> dict:
        """Without a redirect_uri the code comes from the iPhone's own window."""
        where, client = ("web", SERVICES_ID) if redirect_uri else ("app", BUNDLE_ID)
        form = {"code": code, "grant_type": "authorization_code"}
        if redirect_uri:
            form["redirect_uri"] = redirect_uri
        answer = _ask("token", client, form)
        said = social_login.read_id(answer, (APPLE,), client, nonce)
        who = {"sub": said["sub"], "email": said["email"]}
        if said.get("is_private_email") in (True, "true"):
            who["hidden"] = True
        if answer.get("refresh_token"):
            who["keep"] = {f"apple_token_{where}": str(answer["refresh_token"])}
        return who

    def forget(self, user: dict) -> None:
        for where, client in (("web", SERVICES_ID), ("app", BUNDLE_ID)):
            token = user.get(f"apple_token_{where}")
            if not token or not self.enabled():
                continue
            try:
                _ask("revoke", client, {"token": token, "token_type_hint": "refresh_token"})
            except social_login.SignInError as e:  # never in the way of deleting an account
                log.warning("Apple didn't cut the link (%s): %s", where, e)


apple = Apple()
