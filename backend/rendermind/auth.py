"""One shared token guards every route. It arrives as a header or as an HttpOnly cookie."""

import hmac
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException

from .config import settings


def signed_in(authorization: Annotated[str, Header()] = "", rm_token: Annotated[str, Cookie()] = "") -> None:
    given = authorization.removeprefix("Bearer ") or rm_token
    if not hmac.compare_digest(given.encode(), settings.api_token.get_secret_value().encode()):
        raise HTTPException(401, "Sign in with the token from .env")


Guard = [Depends(signed_in)]
