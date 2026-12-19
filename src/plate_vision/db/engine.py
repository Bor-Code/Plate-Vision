from __future__ import annotations

import importlib
import importlib.util
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, Protocol
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import ConfigurationError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

DatabaseDialect = Literal["sqlite", "postgresql"]


class DatabaseCursorProtocol(Protocol):
    @property
    def lastrowid(self) -> int | None: ...

    def fetchone(self) -> Any: ...

    def fetchall(self) -> Any: ...


class DatabaseConnectionWrapper:
    """Thin DB-API 2.0 connection adapter normalizing execute() across sqlite3 and psycopg."""

    def __init__(self, raw_conn: Any) -> None:
        self._raw = raw_conn

    def execute(self, sql: str, params: Sequence[Any] = ()) -> DatabaseCursorProtocol:
        params_tuple = tuple(params)
        direct_exec = getattr(self._raw, "execute", None)
        if callable(direct_exec):
            return direct_exec(sql, params_tuple)  # type: ignore[no-any-return]
        cursor = self._raw.cursor()
        cursor.execute(sql, params_tuple)
        return cursor  # type: ignore[no-any-return]

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()


def redact_database_url(url: str) -> str:
    """Mask password credentials inside database connection URLs for logs and health checks."""
    raw = url.strip()
    if "://" not in raw:
        return raw
    parts = urlsplit(raw)
    if parts.password is None:
        return raw
    user_part = parts.username or ""
    host_part = parts.hostname or ""
    port_part = f":{parts.port}" if parts.port is not None else ""
    auth_prefix = f"{user_part}:***@" if user_part else "***@"
    netloc = f"{auth_prefix}{host_part}{port_part}"
    return parts._replace(netloc=netloc).geturl()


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

    def __init__(
        self,
        database_url: str | None = None,
        *,
        pool_size: int = 4,
        pg_connect_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.parsed = parse_database_url(database_url)
        self.pool_size = max(1, int(pool_size))
        self._pg_connect_factory = pg_connect_factory
        self._lock = threading.RLock()
        self._closed = False
        self._total_queries = 0
        self._active_connections = 0
        self._shared_memory_conn: sqlite3.Connection | None = None

        if self.parsed.dialect == "postgresql":
            if self._pg_connect_factory is None:
                if importlib.util.find_spec("psycopg") is None:
                    raise ConfigurationError(
                        "PostgreSQL driver 'psycopg' is not installed; install 'psycopg[binary]' "
                        "or use a 'sqlite:///...' database URL.",
                        details={"dialect": "postgresql"},
                    )
                psycopg_mod = importlib.import_module("psycopg")

                def _connect_pg(dsn: str) -> Any:
                    return psycopg_mod.connect(dsn, prepare_threshold=None)

                self._pg_connect_factory = _connect_pg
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

    def adapt_ddl(self, sql: str) -> str:
        if self.parsed.dialect == "postgresql":
            adapted = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
            adapted = adapted.replace(" INTEGER ", " BIGINT ")
            adapted = adapted.replace(" REAL ", " DOUBLE PRECISION ")
            return self.adapt_sql(adapted)
        return sql

    @contextmanager
    def connection(self) -> Iterator[DatabaseConnectionWrapper]:
        if self._closed:
            raise ConfigurationError("DatabaseEngine is already closed.")
        if self.parsed.dialect == "postgresql":
            if self._pg_connect_factory is None:
                raise ConfigurationError(
                    "PostgreSQL connection factory is not configured.",
                    details={"dialect": self.parsed.dialect},
                )
            pg_conn = self._pg_connect_factory(self.parsed.raw_url)
            wrapped_pg = DatabaseConnectionWrapper(pg_conn)
            with self._lock:
                self._active_connections += 1
            try:
                yield wrapped_pg
            finally:
                wrapped_pg.close()
                with self._lock:
                    self._active_connections = max(0, self._active_connections - 1)
            return
        if self._shared_memory_conn is not None:
            with self._lock:
                self._active_connections += 1
                try:
                    yield DatabaseConnectionWrapper(self._shared_memory_conn)
                finally:
                    self._active_connections = max(0, self._active_connections - 1)
            return

        assert self.parsed.sqlite_path is not None
        self.parsed.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self._open_sqlite_connection(str(self.parsed.sqlite_path))
        wrapped = DatabaseConnectionWrapper(conn)
        with self._lock:
            self._active_connections += 1
        try:
            yield wrapped
        finally:
            wrapped.close()
            with self._lock:
                self._active_connections = max(0, self._active_connections - 1)

    @contextmanager
    def transaction(self) -> Iterator[DatabaseConnectionWrapper]:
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
        if self.parsed.dialect == "postgresql":
            with self.connection() as conn:
                check_row = conn.execute("SELECT 1;").fetchone()
                ok = bool(check_row and int(check_row[0]) == 1)
            with self._lock:
                return DatabaseHealthStatus(
                    dialect="postgresql",
                    path_display=redact_database_url(self.parsed.raw_url),
                    wal_mode="postgresql-wal",
                    integrity_ok=ok,
                    foreign_keys=True,
                    active_connections=self._active_connections,
                    total_queries=self._total_queries,
                )

        with self.connection() as conn:
            mode_row = conn.execute("PRAGMA journal_mode;").fetchone()
            fk_row = conn.execute("PRAGMA foreign_keys;").fetchone()
            check_row = conn.execute("PRAGMA integrity_check(1);").fetchone()
            wal_mode = str(mode_row[0]).lower() if mode_row else "unknown"
            fk_on = bool(int(fk_row[0])) if fk_row else False
            ok = bool(check_row and str(check_row[0]).lower() == "ok")
        path_display = ":memory:" if self.parsed.is_memory else str(self.parsed.sqlite_path)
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
    "DatabaseConnectionWrapper",
    "DatabaseCursorProtocol",
    "DatabaseDialect",
    "DatabaseEngine",
    "DatabaseHealthStatus",
    "ParsedDatabaseUrl",
    "parse_database_url",
    "redact_database_url",
]
