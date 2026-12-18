"""AniList sign-in (OAuth authorization-code flow) and the signed-in user's profile.

  browser ─► GET /auth/anilist/login ─► 302 to anilist.co (with a one-time `state`)
  anilist.co ─► GET /auth/anilist/callback?code&state
     server: check state, swap code for an AniList token (with our client secret),
             ask AniList who it is, store the token encrypted, make a login token
  ─► 302 to the frontend at  /#login=<login token>
The login token travels in the URL fragment, which browsers never send to any
server, and the frontend removes it from the address bar straight away.
"""
import logging
import time
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.accounts import AccountStore, Profile, Viewer, profile_from_list
from app.services.anilist import AniListAuthError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/auth")

AUTHORIZE_URL = "https://anilist.co/api/v2/oauth/authorize"
TOKEN_URL = "https://anilist.co/api/v2/oauth/token"


def login_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    return header[7:].strip() or None


async def current_viewer(request: Request) -> Viewer | None:
    accounts: AccountStore | None = getattr(request.app.state, "accounts", None)
    if accounts is None:
        return None
    return await accounts.viewer(login_token(request))


class ProfileCache:
    """A user's list, reused for a few minutes so every message doesn't re-read it.
    In memory only: it is private data and must not go into the shared AniList cache."""

    def __init__(self, ttl_seconds: float):
        self.ttl = ttl_seconds
        self.entries: dict[int, tuple[float, Profile]] = {}

    async def get(self, anilist, viewer: Viewer) -> Profile | None:
        hit = self.entries.get(viewer.anilist_id)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        try:
            profile = profile_from_list(await anilist.user_list(viewer.anilist_token, viewer.anilist_id))
        except Exception as e:  # noqa: BLE001 - recommend without personalising rather than fail
            log.warning("could not read AniList list for user %s: %r", viewer.anilist_id, e)
            return None
        self.entries[viewer.anilist_id] = (time.monotonic(), profile)
        return profile

    def forget(self, anilist_id: int) -> None:
        self.entries.pop(anilist_id, None)


def _frontend(request: Request, **fragment: str) -> RedirectResponse:
    url = request.app.state.settings.frontend_url.rstrip("/") + "/#" + urlencode(fragment)
    return RedirectResponse(url, status_code=302)


@router.get("/me")
async def me(request: Request) -> dict:
    """Whether sign-in is available, and who is signed in (if anyone)."""
    s = request.app.state.settings
    viewer = await current_viewer(request)
    user = None if viewer is None else {"anilist_id": viewer.anilist_id, "name": viewer.name, "avatar": viewer.avatar}
    return {"login_enabled": s.login_enabled, "user": user}


@router.get("/anilist/login")
async def login(request: Request) -> RedirectResponse:
    s = request.app.state.settings
    accounts: AccountStore | None = getattr(request.app.state, "accounts", None)
    if not s.login_enabled or accounts is None:
        raise HTTPException(404, "AniList sign-in is not set up on this server.")
    params = {"client_id": s.anilist_client_id, "redirect_uri": s.anilist_redirect_uri,
              "response_type": "code", "state": await accounts.new_state()}
    return RedirectResponse(f"{AUTHORIZE_URL}?{urlencode(params)}", status_code=302)


@router.get("/anilist/callback")
async def callback(request: Request, code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    s = request.app.state.settings
    accounts: AccountStore | None = getattr(request.app.state, "accounts", None)
    if not s.login_enabled or accounts is None:
        raise HTTPException(404, "AniList sign-in is not set up on this server.")
    if error or not code:
        return _frontend(request, login_error="AniList sign-in was cancelled.")
    if not await accounts.use_state(state):
        return _frontend(request, login_error="That sign-in link expired. Please try again.")
    anilist = request.app.state.pipeline.anilist
    try:
        resp = await anilist.http.post(TOKEN_URL, json={
            "grant_type": "authorization_code", "client_id": s.anilist_client_id,
            "client_secret": s.anilist_client_secret.get_secret_value(),
            "redirect_uri": s.anilist_redirect_uri, "code": code,
        }, headers={"Accept": "application/json"})
        resp.raise_for_status()
        token = resp.json()["access_token"]
        who = await anilist.viewer(token)
    except (AniListAuthError, KeyError, ValueError) as e:
        log.warning("AniList sign-in failed: %r", e)
        return _frontend(request, login_error="AniList didn't accept the sign-in. Please try again.")
    except Exception as e:  # noqa: BLE001 - network or AniList outage
        log.warning("AniList sign-in failed: %r", e)
        return _frontend(request, login_error="I couldn't reach AniList. Please try again.")
    login_token_value = await accounts.sign_in(who["id"], who["name"], who["avatar"], token)
    request.app.state.profiles.forget(who["id"])
    log.info("user %s signed in with AniList", who["id"])
    return _frontend(request, login=login_token_value)


@router.post("/logout")
async def logout(request: Request) -> dict:
    accounts: AccountStore | None = getattr(request.app.state, "accounts", None)
    token = login_token(request)
    if accounts is not None and token:
        viewer = await accounts.viewer(token)
        await accounts.sign_out(token)
        if viewer:
            request.app.state.profiles.forget(viewer.anilist_id)
    return {"ok": True}
