"""One small database interface over SQLite and Postgres.

- SQLite (a file) for local development, tests and evals: nothing to install.
- Postgres when DATABASE_URL is set, as on Vercel. Functions there have no
  lasting disk and can run as several copies at once, so chats, traces, the
  AniList cache, feedback, logins and rate limits must live in a shared database.

Stores write SQL once, with `?` placeholders and SQL both databases accept
(ON CONFLICT upserts, DOUBLE PRECISION times). The few differences are here.
Calls are blocking; stores run them in a worker thread, as before.
"""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path


class Database:
    def __init__(self, target: str | Path):
        self.target = str(target)
        self.is_postgres = self.target.startswith(("postgres://", "postgresql://"))
        self._pool = None
        if not self.is_postgres:
            Path(self.target).parent.mkdir(parents=True, exist_ok=True)

    # Column type for an auto-numbered primary key.
    @property
    def serial_pk(self) -> str:
        return "BIGSERIAL PRIMARY KEY" if self.is_postgres else "INTEGER PRIMARY KEY AUTOINCREMENT"

    def _pg_pool(self):
        if self._pool is None:
            from psycopg_pool import ConnectionPool

            # Small and lazy: a function instance handles a few requests at a time,
            # and Neon's pooled endpoint multiplexes connections across instances.
            self._pool = ConnectionPool(self.target, min_size=0, max_size=8, open=True,
                                        kwargs={"autocommit": False, "prepare_threshold": None})
        return self._pool

    @contextmanager
    def connect(self):
        """A connection whose `execute(sql, params)` takes `?` placeholders.
        Commits when the block ends without an error, rolls back otherwise."""
        if self.is_postgres:
            with self._pg_pool().connection() as raw:
                yield _Conn(raw, postgres=True)  # the pool commits, or rolls back on error
        else:
            with closing(sqlite3.connect(self.target)) as raw, raw:
                yield _Conn(raw, postgres=False)

    def script(self, sql: str) -> None:
        """Run several `;`-separated statements, e.g. a schema of CREATE ... IF NOT EXISTS."""
        with self.connect() as db:
            for statement in (s.strip() for s in sql.split(";")):
                if statement:
                    db.execute(statement)

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool = None


class _Conn:
    def __init__(self, raw, postgres: bool):
        self.raw = raw
        self.postgres = postgres

    def execute(self, sql: str, params: tuple | list = ()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.raw.execute(sql, params)


def as_database(target) -> Database:
    """Stores accept a Database, or a path (tests and evals) that becomes a SQLite one."""
    return target if isinstance(target, Database) else Database(target)
