"""AniList sign-in: who is signed in, and what their AniList list says about them.

How the pieces fit:
- AniList OAuth gives us an access token for the user's account. AniList
  tokens have no scopes and last a year, so this is a full-access credential:
  it is kept only on the server, encrypted at rest (Fernet), and only ever used
  to READ the user's list.
- The browser never sees it. It gets our own random login token instead, and
  we store only its SHA-256 hash, so a leaked database cannot sign anyone in.
- Signing out deletes the login, and the AniList token with it when no other
  login for that user is left.
"""
import asyncio
import hashlib
import secrets
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    anilist_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    avatar TEXT,
    token_enc TEXT NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS logins (
    token_hash TEXT PRIMARY KEY,
    anilist_id INTEGER NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    created_at REAL NOT NULL
);
"""

STATE_TTL_SECONDS = 600


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class Viewer:
    """A signed-in user, with their AniList token decrypted for this request only."""
    anilist_id: int
    name: str
    avatar: str | None
    anilist_token: str = field(repr=False)


@dataclass
class Profile:
    """What a user's AniList list tells us. Built from the list, cached briefly."""
    seen_ids: set[int] = field(default_factory=set)       # on their list, except "planning"
    favourites: list[str] = field(default_factory=list)   # completed and scored highly, best first
    disliked: list[str] = field(default_factory=list)     # dropped or scored low
    list_size: int = 0

    def summary(self) -> dict:
        return {"list_size": self.list_size, "seen": len(self.seen_ids),
                "favourites": self.favourites, "disliked": self.disliked}


def profile_from_list(collection: dict, max_titles: int = 10) -> Profile:
    """Turn AniList's MediaListCollection into a Profile. Scores are POINT_100."""
    seen, fav, bad, total = set(), [], [], 0
    for lst in (collection or {}).get("lists") or []:
        for e in lst.get("entries") or []:
            total += 1
            media = e.get("media") or {}
            title = (media.get("title") or {}).get("english") or (media.get("title") or {}).get("romaji")
            status, score = e.get("status"), e.get("score") or 0
            if status != "PLANNING":
                seen.add(e["mediaId"])
            if not title:
                continue
            if status in ("COMPLETED", "REPEATING") and score >= 80:
                fav.append((score, title))
            elif status == "DROPPED" or (0 < score <= 40):
                bad.append((score, title))
    fav.sort(key=lambda x: -x[0])
    bad.sort(key=lambda x: x[0])
    return Profile(seen_ids=seen, favourites=list(dict.fromkeys(t for _, t in fav))[:max_titles],
                   disliked=list(dict.fromkeys(t for _, t in bad))[:max_titles], list_size=total)


class AccountStore:
    def __init__(self, path: Path, encryption_key: str, login_days: int = 30):
        self.path = Path(path)
        self.fernet = Fernet(encryption_key.encode())
        self.login_seconds = login_days * 86400

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(SCHEMA)

    async def init(self) -> None:
        await asyncio.to_thread(self._init)

    # ----- OAuth state (stops another site from finishing a sign-in in your browser) -----

    def _new_state(self) -> str:
        state = secrets.token_urlsafe(24)
        with self._connect() as db:
            db.execute("DELETE FROM oauth_states WHERE created_at < ?", (time.time() - STATE_TTL_SECONDS,))
            db.execute("INSERT INTO oauth_states (state, created_at) VALUES (?, ?)", (state, time.time()))
        return state

    async def new_state(self) -> str:
        return await asyncio.to_thread(self._new_state)

    def _use_state(self, state: str) -> bool:
        with self._connect() as db:
            return db.execute(
                "DELETE FROM oauth_states WHERE state = ? AND created_at >= ?",
                (state, time.time() - STATE_TTL_SECONDS),
            ).rowcount == 1

    async def use_state(self, state: str) -> bool:
        """True once for a state we issued in the last 10 minutes; then it is gone."""
        return await asyncio.to_thread(self._use_state, state)

    # ----- users and logins -----

    def _sign_in(self, anilist_id: int, name: str, avatar: str | None, anilist_token: str) -> str:
        login = secrets.token_urlsafe(32)
        enc = self.fernet.encrypt(anilist_token.encode()).decode()
        with self._connect() as db:
            db.execute(
                "INSERT INTO users (anilist_id, name, avatar, token_enc, updated_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(anilist_id) DO UPDATE SET name=excluded.name, avatar=excluded.avatar, "
                "token_enc=excluded.token_enc, updated_at=excluded.updated_at",
                (anilist_id, name, avatar, enc, time.time()),
            )
            db.execute("INSERT INTO logins (token_hash, anilist_id, expires_at) VALUES (?, ?, ?)",
                       (_hash(login), anilist_id, time.time() + self.login_seconds))
        return login

    async def sign_in(self, anilist_id: int, name: str, avatar: str | None, anilist_token: str) -> str:
        """Stores the user and returns a new login token for the browser."""
        return await asyncio.to_thread(self._sign_in, anilist_id, name, avatar, anilist_token)

    def _viewer(self, login: str) -> Viewer | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT u.anilist_id, u.name, u.avatar, u.token_enc FROM logins l "
                "JOIN users u ON u.anilist_id = l.anilist_id WHERE l.token_hash = ? AND l.expires_at > ?",
                (_hash(login), time.time()),
            ).fetchone()
        if not row:
            return None
        try:
            token = self.fernet.decrypt(row[3].encode()).decode()
        except InvalidToken:  # the encryption key changed: the user just signs in again
            return None
        return Viewer(row[0], row[1], row[2], token)

    async def viewer(self, login: str | None) -> Viewer | None:
        if not login:
            return None
        return await asyncio.to_thread(self._viewer, login)

    def _sign_out(self, login: str) -> bool:
        with self._connect() as db:
            row = db.execute("SELECT anilist_id FROM logins WHERE token_hash = ?", (_hash(login),)).fetchone()
            if not row:
                return False
            db.execute("DELETE FROM logins WHERE token_hash = ?", (_hash(login),))
            left = db.execute("SELECT COUNT(*) FROM logins WHERE anilist_id = ? AND expires_at > ?",
                              (row[0], time.time())).fetchone()[0]
            if not left:  # nothing needs their AniList token any more
                db.execute("DELETE FROM users WHERE anilist_id = ?", (row[0],))
        return True

    async def sign_out(self, login: str) -> bool:
        return await asyncio.to_thread(self._sign_out, login)

    def _purge(self) -> int:
        """Expired logins go; users with no login left lose their stored token."""
        with self._connect() as db:
            n = db.execute("DELETE FROM logins WHERE expires_at <= ?", (time.time(),)).rowcount
            db.execute("DELETE FROM users WHERE anilist_id NOT IN (SELECT anilist_id FROM logins)")
            db.execute("DELETE FROM oauth_states WHERE created_at < ?", (time.time() - STATE_TTL_SECONDS,))
        return n

    async def purge_expired(self) -> int:
        return await asyncio.to_thread(self._purge)
