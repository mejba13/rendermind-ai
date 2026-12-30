"""Signing in: the administrator, the token, the session cookie and the brake on guessing."""

import re

import httpx
import pytest
from pydantic import SecretStr

from rendermind import admin, auth
from rendermind.api import app
from rendermind.config import settings

PASSWORD = "a long test passphrase"


@pytest.fixture
async def browser(monkeypatch, database):
    monkeypatch.setattr(settings, "admin_user", "Teacher")
    monkeypatch.setattr(settings, "admin_password_hash", SecretStr(auth.hash_password(PASSWORD)))
    monkeypatch.setattr(auth, "throttle", auth.Throttle())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as client:
        yield client


async def enter(client, password=PASSWORD, user="teacher", **more):
    return await client.post("/api/session", json={"username": user, "password": password, **more})


async def test_the_administrator_signs_in_and_out(browser):
    assert (await browser.get("/api/session")).json() == {"user": None, "admin_ready": True}
    assert (await browser.get("/api/projects")).status_code == 401
    answer = await enter(browser)
    assert answer.json() == {"user": "Teacher"}
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "max-age" not in cookie
    assert "t" * 40 not in cookie
    assert (await browser.get("/api/projects")).status_code == 200
    assert (await browser.get("/api/session")).json()["user"] == "Teacher"
    await browser.delete("/api/session")
    assert (await browser.get("/api/projects")).status_code == 401


async def test_remember_me_keeps_the_cookie(browser):
    assert "max-age=2592000" in (await enter(browser, remember=True)).headers["set-cookie"].lower()


async def test_wrong_name_and_wrong_password_look_the_same(browser):
    a, b = await enter(browser, password="wrong"), await enter(browser, user="nobody")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


async def test_guessing_has_to_wait(browser):
    for _ in range(auth.FREE_TRIES):
        assert (await enter(browser, password="wrong")).status_code == 401
    late = await enter(browser)
    assert late.status_code == 429 and int(late.headers["retry-after"]) > 0
    assert (await browser.post("/api/session", json={"token": "t" * 40})).status_code == 200


async def test_a_new_password_ends_old_sessions(browser, monkeypatch):
    await enter(browser)
    monkeypatch.setattr(
        settings, "admin_password_hash", SecretStr(auth.hash_password("something else entirely"))
    )
    assert (await browser.get("/api/projects")).status_code == 401


async def test_changed_and_old_cookies_are_refused(browser, monkeypatch):
    await enter(browser)
    payload, signature = browser.cookies[auth.COOKIE].split(".")
    other = auth._issue("Someone", 60).split(".")[0]
    for value in (f"{other}.{signature}", payload, "", "é.é", auth._issue("Teacher", -1)):
        with pytest.raises(auth.HTTPException):
            auth.signed_in(rm_session=value)


async def test_without_an_administrator_only_the_token_works(browser, monkeypatch):
    monkeypatch.setattr(settings, "admin_user", "")
    assert (await enter(browser, user="")).status_code == 409
    assert (await browser.post("/api/session", json={"token": "wrong"})).status_code == 401
    assert (await browser.post("/api/session", json={"token": "t" * 40})).json() == {"user": "Owner"}


def test_setting_the_administrator_keeps_the_rest_of_the_file():
    before = "A=1\nRENDERMIND_ADMIN_USER=old\nB=2\n"
    after = admin.with_values(
        before, {"RENDERMIND_ADMIN_USER": "new", "RENDERMIND_ADMIN_PASSWORD_HASH": "scrypt:a:b"}
    )
    assert after == "A=1\nRENDERMIND_ADMIN_USER=new\nB=2\nRENDERMIND_ADMIN_PASSWORD_HASH=scrypt:a:b\n"


def test_a_generated_login_never_reaches_the_screen_or_the_env_file(tmp_path, monkeypatch, capsys):
    (tmp_path / ".env").write_text("KEEP=1\n")
    monkeypatch.setattr(admin, "ROOT", tmp_path)
    monkeypatch.setattr(admin, "LOGIN_FILE", tmp_path / "LOGIN.txt")
    monkeypatch.setattr("sys.argv", ["admin", "--generate", "someone@example.com"])
    admin.main()
    login, env = (tmp_path / "LOGIN.txt").read_text(), (tmp_path / ".env").read_text()
    password = re.search(r"Password: +(\S+)", login)[1]
    assert len(password) == 23 and password not in env and password not in capsys.readouterr().out
    assert "KEEP=1" in env and "RENDERMIND_ADMIN_USER=someone@example.com" in env
    assert (tmp_path / "LOGIN.txt").stat().st_mode & 0o077 == 0
