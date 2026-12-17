import importlib.util
import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import ConfigurationError

DatabaseDialect = Literal["sqlite", "postgresql"]


class ParsedDatabaseUrl(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dialect: DatabaseDialect
    raw_url: str
    sqlite_path: Path | None = None
    is_memory: bool = False


class DatabaseHealthStatus(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dialect: DatabaseDialect
    path_display: str
    wal_mode: str
    integrity_ok: bool
    foreign_keys: bool
    active_connections: int = Field(ge=0)
    total_queries: int = Field(ge=0)


def parse_database_url(url: str | None) -> ParsedDatabaseUrl:
    raw = (url or "").strip()
    if not raw or raw == "sqlite:///:memory:":
        return ParsedDatabaseUrl(
            dialect="sqlite",
            raw_url="sqlite:///:memory:",
            sqlite_path=None,
            is_memory=True,
        )
    if raw.startswith(("postgresql://", "postgres://")):
        return ParsedDatabaseUrl(
            dialect="postgresql",
            raw_url=raw,
            sqlite_path=None,
            is_memory=False,
        )
    if raw.startswith("sqlite:///"):
        path_part = raw[len("sqlite:///") :]
        return ParsedDatabaseUrl(
            dialect="sqlite",
            raw_url=raw,
            sqlite_path=Path(path_part),
            is_memory=False,
        )
    if "://" in raw:
        raise ConfigurationError(
            f"Unsupported database URL scheme: {raw}",
            details={"database_url": raw},
        )
    if raw.endswith(".db") or "/" in raw or "\\" in raw:
        path = Path(raw)
        return ParsedDatabaseUrl(
            dialect="sqlite",
            raw_url=f"sqlite:///{path}",
            sqlite_path=path,
            is_memory=False,
        )
    raise ConfigurationError(
        f"Unsupported database URL scheme: {raw}",
        details={"database_url": raw},
    )


class DatabaseEngine:
    """Unified database connection engine supporting SQLite WAL pooling and PostgreSQL DSNs."""

    def __init__(self, database_url: str | None = None, *, pool_size: int = 4) -> None:
        self.parsed = parse_database_url(database_url)
        self.pool_size = max(1, int(pool_size))
        self._lock = threading.RLock()
        self._closed = False
        self._total_queries = 0
        self._active_connections = 0
        self._shared_memory_conn: sqlite3.Connection | None = None

        if self.parsed.dialect == "postgresql":
            if importlib.util.find_spec("psycopg") is None:
                raise ConfigurationError(
                    "PostgreSQL driver 'psycopg' is not installed; install 'psycopg[binary]' "
                    "or use a 'sqlite:///...' database URL.",
                    details={"dialect": "postgresql"},
                )
        elif self.parsed.is_memory:
            self._shared_memory_conn = self._open_sqlite_connection(":memory:")

    @staticmethod
    def _open_sqlite_connection(target: str) -> sqlite3.Connection:
        conn = sqlite3.connect(target, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        if target != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def adapt_sql(self, sql: str) -> str:
        if self.parsed.dialect == "postgresql":
            return sql.replace("?", "%s")
        return sql

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        if self._closed:
            raise ConfigurationError("DatabaseEngine is already closed.")
        if self.parsed.dialect != "sqlite":
            raise ConfigurationError(
                "Direct sqlite3 connection requested on non-sqlite DatabaseEngine.",
                details={"dialect": self.parsed.dialect},
            )
        if self._shared_memory_conn is not None:
            with self._lock:
                self._active_connections += 1
                try:
                    yield self._shared_memory_conn
                finally:
                    self._active_connections = max(0, self._active_connections - 1)
            return

        assert self.parsed.sqlite_path is not None
        self.parsed.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._open_sqlite_connection(str(self.parsed.sqlite_path))
        with self._lock:
            self._active_connections += 1
        try:
            yield conn
        finally:
            conn.close()
            with self._lock:
                self._active_connections = max(0, self._active_connections - 1)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self.connection() as conn:
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def execute(self, sql: str, params: Sequence[Any] = ()) -> None:
        adapted = self.adapt_sql(sql)
        with self.transaction() as conn:
            conn.execute(adapted, tuple(params))
            with self._lock:
                self._total_queries += 1

    def fetchone(self, sql: str, params: Sequence[Any] = ()) -> tuple[Any, ...] | None:
        adapted = self.adapt_sql(sql)
        with self.connection() as conn:
            row = conn.execute(adapted, tuple(params)).fetchone()
            with self._lock:
                self._total_queries += 1
            return tuple(row) if row is not None else None

    def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[tuple[Any, ...]]:
        adapted = self.adapt_sql(sql)
        with self.connection() as conn:
            rows = conn.execute(adapted, tuple(params)).fetchall()
            with self._lock:
                self._total_queries += 1
            return [tuple(r) for r in rows]

    def health_check(self) -> DatabaseHealthStatus:
        with self.connection() as conn:
            mode_row = conn.execute("PRAGMA journal_mode;").fetchone()
            fk_row = conn.execute("PRAGMA foreign_keys;").fetchone()
            check_row = conn.execute("PRAGMA integrity_check(1);").fetchone()
            wal_mode = str(mode_row[0]).lower() if mode_row else "unknown"
            fk_on = bool(int(fk_row[0])) if fk_row else False
            ok = bool(check_row and str(check_row[0]).lower() == "ok")
        path_display = (
            ":memory:" if self.parsed.is_memory else str(self.parsed.sqlite_path or "postgresql")
        )
        with self._lock:
            return DatabaseHealthStatus(
                dialect=self.parsed.dialect,
                path_display=path_display,
                wal_mode=wal_mode,
                integrity_ok=ok,
                foreign_keys=fk_on,
                active_connections=self._active_connections,
                total_queries=self._total_queries,
            )

    def close(self) -> None:
        with self._lock:
            if self._shared_memory_conn is not None:
                self._shared_memory_conn.close()
                self._shared_memory_conn = None
            self._closed = True


__all__ = [
    "DatabaseDialect",
    "DatabaseEngine",
    "DatabaseHealthStatus",
    "ParsedDatabaseUrl",
    "parse_database_url",
]
