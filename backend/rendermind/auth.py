"""Who may use the studio: one administrator with a password, or anyone who holds the studio token.

A browser gets a signed session cookie, never the token itself. Changing the password or the token ends every session.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field

from .config import settings

COOKIE = "rm_session"
DAY_S = 86_400
SHORT_S, LONG_S = DAY_S // 2, 30 * DAY_S
FREE_TRIES = 5
LONGEST_WAIT_S = 900

_SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    # Colons, because "$" has a meaning in .env files.
    return f"scrypt:{salt.hex()}:{hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT).hex()}"


def _matches(password: str, stored: str) -> bool:
    try:
        name, salt, digest = stored.split(":")
        wanted = bytes.fromhex(digest)
        found = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    except ValueError:
        return False
    return name == "scrypt" and hmac.compare_digest(found, wanted)


def _token() -> str:
    return settings.api_token.get_secret_value()


def _stored() -> str:
    return settings.admin_password_hash.get_secret_value()


def admin_ready() -> bool:
    return bool(settings.admin_user and _stored())


class Throttle:
    """After a few wrong passwords, each new try has to wait longer. The studio has one account, so one counter is enough."""

    def __init__(self) -> None:
        self.failed = 0
        self.until = 0.0

    def check(self) -> None:
        left = int(self.until - time.monotonic()) + 1
        if self.until > time.monotonic():
            raise HTTPException(
                429, f"Too many wrong tries. Wait {left} seconds", headers={"Retry-After": str(left)}
            )

    def wrong(self) -> None:
        self.failed += 1
        if self.failed >= FREE_TRIES:
            wait = min(LONGEST_WAIT_S, 15 * 2 ** (self.failed - FREE_TRIES))
            self.until = time.monotonic() + wait

    def right(self) -> None:
        self.failed, self.until = 0, 0.0


throttle = Throttle()


def _signature(payload: str) -> str:
    # The password hash is part of the key, so a new password ends old sessions.
    key = hashlib.sha256(f"session|{_token()}|{_stored()}".encode()).digest()
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()


def _issue(user: str, lifetime: int) -> str:
    body = json.dumps({"user": user, "until": int(time.time()) + lifetime})
    payload = base64.urlsafe_b64encode(body.encode()).decode()
    return f"{payload}.{_signature(payload)}"


def _session_user(cookie: str) -> str | None:
    payload, _, signature = cookie.partition(".")
    if not signature or not hmac.compare_digest(signature.encode(), _signature(payload).encode()):
        return None
    session = json.loads(base64.urlsafe_b64decode(payload))
    return session["user"] if session["until"] > time.time() else None


def _is_token(given: str) -> bool:
    return bool(given) and hmac.compare_digest(given.encode(), _token().encode())


def signed_in(authorization: Annotated[str, Header()] = "", rm_session: Annotated[str, Cookie()] = "") -> str:
    if _is_token(authorization.removeprefix("Bearer ")):
        return "token"
    user = _session_user(rm_session)
    if user is None:
        raise HTTPException(401, "Sign in to open the studio")
    return user


Guard = [Depends(signed_in)]


class SignIn(BaseModel):
    """Either a user name with a password, or the studio token."""

    username: str = Field(default="", max_length=80)
    password: str = Field(default="", max_length=200)
    token: str = Field(default="", max_length=200)
    remember: bool = False


def sign_in(body: SignIn, response: Response) -> str:
    if body.token:
        if not _is_token(body.token.strip()):
            raise HTTPException(401, "This is not the studio token")
        user = settings.admin_user or "Owner"
    else:
        if not admin_ready():
            raise HTTPException(409, "No administrator is set up yet. Use the studio token")
        throttle.check()
        # Both are always checked, so the answer takes the same time for a wrong name.
        known = hmac.compare_digest(
            body.username.strip().casefold().encode(), settings.admin_user.casefold().encode()
        )
        if not (_matches(body.password, _stored()) and known):
            throttle.wrong()
            raise HTTPException(401, "The user name or the password is wrong")
        throttle.right()
        user = settings.admin_user
    lifetime = LONG_S if body.remember else SHORT_S
    response.set_cookie(
        COOKIE,
        _issue(user, lifetime),
        httponly=True,
        samesite="strict",
        max_age=LONG_S if body.remember else None,
    )
    return user
