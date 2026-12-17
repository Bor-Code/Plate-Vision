import hashlib
import time
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.db.engine import DatabaseDialect, DatabaseEngine
from plate_vision.utils.exceptions import DataIOError


@dataclass(frozen=True)
class MigrationStep:
    version: str
    name: str
    sql_statements: tuple[str, ...]

    def checksum(self) -> str:
        joined = "\n".join(self.sql_statements)
        return hashlib.sha256(f"{self.version}:{self.name}:{joined}".encode()).hexdigest()[:16]


class AppliedMigration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str
    name: str
    checksum: str
    applied_epoch_ms: int = Field(ge=0)


class MigrationStatusReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    dialect: DatabaseDialect
    current_version: str
    applied_count: int = Field(ge=0)
    pending_count: int = Field(ge=0)
    applied: tuple[AppliedMigration, ...]


DEFAULT_MIGRATIONS: tuple[MigrationStep, ...] = (
    MigrationStep(
        version="V001",
        name="core_sites",
        sql_statements=(
            """
            CREATE TABLE IF NOT EXISTS sites (
                site_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                capacity INTEGER NOT NULL,
                timezone TEXT NOT NULL,
                currency TEXT NOT NULL,
                active INTEGER NOT NULL,
                created_epoch_ms INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS site_activity (
                activity_id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                plate_text TEXT NOT NULL,
                amount REAL NOT NULL,
                created_epoch_ms INTEGER NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_site_activity_site_ts
            ON site_activity (site_id, created_epoch_ms DESC)
            """,
        ),
    ),
    MigrationStep(
        version="V002",
        name="auth_sessions_and_audit",
        sql_statements=(
            """
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                role TEXT NOT NULL,
                display_name TEXT NOT NULL,
                expires_at REAL NOT NULL,
                revoked INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS auth_lockouts (
                username TEXT PRIMARY KEY,
                failed_count INTEGER NOT NULL,
                locked_until REAL NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS auth_audit_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_epoch_ms INTEGER NOT NULL,
                username TEXT NOT NULL,
                event_type TEXT NOT NULL,
                success INTEGER NOT NULL,
                detail TEXT NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_auth_audit_ts
            ON auth_audit_logs (timestamp_epoch_ms DESC)
            """,
        ),
    ),
    MigrationStep(
        version="V003",
        name="background_jobs",
        sql_statements=(
            """
            CREATE TABLE IF NOT EXISTS background_jobs (
                job_id TEXT PRIMARY KEY,
                job_type TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                status TEXT NOT NULL,
                attempts INTEGER NOT NULL,
                max_attempts INTEGER NOT NULL,
                next_run_epoch_ms INTEGER NOT NULL,
                last_error TEXT NOT NULL,
                result_summary TEXT NOT NULL,
                created_epoch_ms INTEGER NOT NULL,
                updated_epoch_ms INTEGER NOT NULL
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_background_jobs_due
            ON background_jobs (status, next_run_epoch_ms ASC)
            """,
        ),
    ),
    MigrationStep(
        version="V004",
        name="tenant_parking_and_watchlist",
        sql_statements=(
            """
            CREATE TABLE IF NOT EXISTS tenant_parking_events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_id TEXT NOT NULL,
                plate_text TEXT NOT NULL,
                country_code TEXT NOT NULL,
                event_type TEXT NOT NULL,
                fee_amount REAL NOT NULL,
                created_epoch_ms INTEGER NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS tenant_watchlist (
                site_id TEXT NOT NULL,
                plate_text TEXT NOT NULL,
                country_code TEXT NOT NULL,
                category TEXT NOT NULL,
                reason TEXT NOT NULL,
                created_epoch_ms INTEGER NOT NULL,
                PRIMARY KEY (site_id, plate_text)
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_tenant_watchlist_site
            ON tenant_watchlist (site_id, category)
            """,
        ),
    ),
)


class MigrationRunner:
    """Versioned SQL migration runner with SHA-256 checksum verification."""

    def __init__(
        self,
        engine: DatabaseEngine,
        steps: tuple[MigrationStep, ...] = DEFAULT_MIGRATIONS,
    ) -> None:
        self.engine = engine
        self.steps = steps

    def _ensure_migrations_table(self) -> None:
        self.engine.execute(
            self.engine.adapt_ddl(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    applied_epoch_ms INTEGER NOT NULL
                )
                """
            )
        )

    def _load_applied(self) -> list[AppliedMigration]:
        self._ensure_migrations_table()
        rows = self.engine.fetchall(
            """
            SELECT version, name, checksum, applied_epoch_ms
            FROM schema_migrations
            ORDER BY version ASC
            """
        )
        return [
            AppliedMigration(
                version=str(r[0]),
                name=str(r[1]),
                checksum=str(r[2]),
                applied_epoch_ms=max(0, int(r[3])),
            )
            for r in rows
        ]

    def status(self) -> MigrationStatusReport:
        applied = self._load_applied()
        applied_versions = {item.version for item in applied}
        pending = sum(1 for step in self.steps if step.version not in applied_versions)
        current = applied[-1].version if applied else "none"
        return MigrationStatusReport(
            dialect=self.engine.parsed.dialect,
            current_version=current,
            applied_count=len(applied),
            pending_count=pending,
            applied=tuple(applied),
        )

    def upgrade(self) -> MigrationStatusReport:
        applied_by_ver = {item.version: item for item in self._load_applied()}
        for step in self.steps:
            expected_sum = step.checksum()
            existing = applied_by_ver.get(step.version)
            if existing is not None:
                if existing.checksum != expected_sum:
                    raise DataIOError(
                        f"Checksum mismatch for applied migration {step.version}",
                        details={"version": step.version},
                    )
                continue
            now_ms = int(time.time() * 1000)
            with self.engine.transaction() as conn:
                for stmt in step.sql_statements:
                    conn.execute(self.engine.adapt_ddl(stmt))
                conn.execute(
                    self.engine.adapt_sql(
                        """
                        INSERT INTO schema_migrations (version, name, checksum, applied_epoch_ms)
                        VALUES (?, ?, ?, ?)
                        """
                    ),
                    (step.version, step.name, expected_sum, now_ms),
                )
        return self.status()


__all__ = [
    "DEFAULT_MIGRATIONS",
    "AppliedMigration",
    "MigrationRunner",
    "MigrationStatusReport",
    "MigrationStep",
]
