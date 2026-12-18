import asyncio
import json
import sqlite3
from urllib.parse import parse_qs, urlparse

import httpx
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.accounts import AccountStore, profile_from_list
from app.config import Settings
from app.main import create_app
from app.services.anilist import AniListClient

KEY = Fernet.generate_key().decode()


def store(tmp_path, key=KEY):
    s = AccountStore(tmp_path / "a.db", key)
    asyncio.run(s.init())
    return s


def test_tokens_are_encrypted_and_logins_hashed(tmp_path):
    s = store(tmp_path)
    login = asyncio.run(s.sign_in(42, "Gin", "a.png", "anilist-secret-token"))
    v = asyncio.run(s.viewer(login))
    assert (v.anilist_id, v.name, v.anilist_token) == (42, "Gin", "anilist-secret-token")
    raw = sqlite3.connect(tmp_path / "a.db").execute(
        "SELECT (SELECT token_enc FROM users), (SELECT token_hash FROM logins)").fetchone()
    assert "anilist-secret-token" not in raw[0] and login not in raw[1]
    assert "anilist-secret-token" not in repr(v)
    assert asyncio.run(s.viewer("wrong")) is None and asyncio.run(s.viewer(None)) is None


def test_sign_out_deletes_the_anilist_token_with_the_last_login(tmp_path):
    s = store(tmp_path)
    a = asyncio.run(s.sign_in(42, "Gin", None, "t"))
    b = asyncio.run(s.sign_in(42, "Gin", None, "t"))
    asyncio.run(s.sign_out(a))
    assert asyncio.run(s.viewer(b)) is not None          # other device still signed in
    asyncio.run(s.sign_out(b))
    users = sqlite3.connect(tmp_path / "a.db").execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert users == 0


def test_state_works_once_and_a_new_key_signs_everyone_out(tmp_path):
    s = store(tmp_path)
    state = asyncio.run(s.new_state())
    assert asyncio.run(s.use_state(state)) and not asyncio.run(s.use_state(state))
    assert not asyncio.run(s.use_state("made-up"))
    login = asyncio.run(s.sign_in(1, "x", None, "t"))
    rotated = AccountStore(tmp_path / "a.db", Fernet.generate_key().decode())
    assert asyncio.run(rotated.viewer(login)) is None


def test_profile_from_list():
    def e(i, title, status, score):
        return {"mediaId": i, "status": status, "score": score, "media": {"title": {"english": title}}}
    p = profile_from_list({"lists": [{"entries": [
        e(1, "Gintama", "COMPLETED", 100), e(2, "Bebop", "COMPLETED", 90), e(3, "Meh", "COMPLETED", 30),
        e(4, "Dropped Show", "DROPPED", 0), e(5, "Someday", "PLANNING", 0), e(6, "Airing", "CURRENT", 0),
    ]}]})
    assert p.seen_ids == {1, 2, 3, 4, 6}                 # planning is not "seen"
    assert p.favourites == ["Gintama", "Bebop"]
    assert p.disliked == ["Dropped Show", "Meh"]
    assert p.list_size == 6


def fake_anilist(request):
    if request.url.path.endswith("/oauth/token"):
        body = json.loads(request.content)
        assert body["code"] == "the-code" and body["client_secret"] == "shh"
        return httpx.Response(200, json={"access_token": "user-token"})
    q = json.loads(request.content)["query"]
    assert request.headers["authorization"] == "Bearer user-token"
    if "Viewer" in q:
        return httpx.Response(200, json={"data": {"Viewer": {"id": 7, "name": "Katsura", "avatar": {"medium": "k.png"}}}})
    return httpx.Response(200, json={"data": {"MediaListCollection": {"lists": []}}})


def signin_client(tmp_path):
    s = Settings(openai_api_key="k", linkup_api_key="k", anilist_client_id="123", anilist_client_secret="shh",
                 token_encryption_key=KEY, frontend_url="http://front")
    app = create_app(s, use_lifespan=False)
    app.state.accounts = store(tmp_path)

    class P:
        anilist = AniListClient(httpx.AsyncClient(transport=httpx.MockTransport(fake_anilist)), "https://anilist.test")
    app.state.pipeline = P()
    return TestClient(app, follow_redirects=False)


def test_full_sign_in_flow(tmp_path):
    c = signin_client(tmp_path)
    assert c.get("/auth/me").json() == {"login_enabled": True, "user": None}
    go = c.get("/auth/anilist/login")
    assert go.status_code == 302 and go.headers["location"].startswith("https://anilist.co/api/v2/oauth/authorize")
    state = parse_qs(urlparse(go.headers["location"]).query)["state"][0]

    back = c.get("/auth/anilist/callback", params={"code": "the-code", "state": state})
    assert back.status_code == 302 and back.headers["location"].startswith("http://front/#login=")
    login = parse_qs(urlparse(back.headers["location"]).fragment)["login"][0]

    me = c.get("/auth/me", headers={"Authorization": f"Bearer {login}"}).json()
    assert me["user"] == {"anilist_id": 7, "name": "Katsura", "avatar": "k.png"}
    c.post("/auth/logout", headers={"Authorization": f"Bearer {login}"})
    assert c.get("/auth/me", headers={"Authorization": f"Bearer {login}"}).json()["user"] is None


def test_callback_rejects_a_state_we_did_not_issue(tmp_path):
    back = signin_client(tmp_path).get("/auth/anilist/callback", params={"code": "the-code", "state": "forged"})
    assert "login_error" in back.headers["location"] and "login=" not in back.headers["location"].replace("login_error", "")


def test_sign_in_is_off_without_secrets():
    app = create_app(Settings(openai_api_key="k", linkup_api_key="k"), use_lifespan=False)
    c = TestClient(app, follow_redirects=False)
    assert c.get("/auth/me").json()["login_enabled"] is False
    assert c.get("/auth/anilist/login").status_code == 404
