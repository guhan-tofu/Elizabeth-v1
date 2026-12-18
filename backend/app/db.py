"""One small database interface over SQLite and Postgres.

- SQLite (a file) for local development, tests and evals: nothing to install.
- Postgres when DATABASE_URL is set, as on Vercel. Functions there have no
  lasting disk and can run as several copies at once, so chats, traces, the
  AniList cache, feedback, logins and rate limits must live in a shared database.

Stores write SQL once, with `?` placeholders and SQL both databases accept
(ON CONFLICT upserts, DOUBLE PRECISION times). The few differences are here.
Calls are blocking; stores run them in a worker thread, as before.
"""
import re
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
            # and the host's pooler (Supabase port 6543, Neon "-pooler") multiplexes
            # connections across instances. Poolers in transaction mode can't keep
            # prepared statements, hence prepare_threshold=None.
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
        """Run several `;`-separated statements, e.g. a schema of CREATE ... IF NOT EXISTS.

        On Postgres every table it creates gets row-level security switched on.
        Hosts such as Supabase publish tables in the public schema through a web
        API anyone can call with the project's public key; with RLS on and no
        policies, that API sees nothing. The backend connects as the tables'
        owner, which RLS doesn't restrict."""
        statements = [s.strip() for s in sql.split(";") if s.strip()]
        if self.is_postgres:
            tables = re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", sql, flags=re.IGNORECASE)
            statements += [f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY" for t in tables]
        with self.connect() as db:
            for statement in statements:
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
