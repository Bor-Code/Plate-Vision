from __future__ import annotations

import re
import threading
import time
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

DEFAULT_SITE_ID = "default"
_SITE_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")


class ParkingSite(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str
    name: str
    address: str
    capacity: int
    timezone: str
    currency: str
    active: bool
    created_epoch_ms: int


class SiteActivityItem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    activity_id: int
    site_id: str
    event_type: str
    plate_text: str
    amount: float
    created_epoch_ms: int


class SiteSummaryReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site: ParkingSite
    total_entries: int
    total_exits: int
    total_revenue: float
    recent_events: tuple[SiteActivityItem, ...]


class TenantWatchlistEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    site_id: str
    plate_text: str
    country_code: str
    category: str
    reason: str
    created_epoch_ms: int


class SiteRegistryManager:
    """Multi-site tenant registry and per-site activity store backed by DatabaseEngine."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema_and_default()

    def _ensure_schema_and_default(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS sites ("
                    "site_id TEXT PRIMARY KEY, "
                    "name TEXT NOT NULL, "
                    "address TEXT NOT NULL, "
                    "capacity INTEGER NOT NULL, "
                    "timezone TEXT NOT NULL, "
                    "currency TEXT NOT NULL, "
                    "active INTEGER NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS site_activity ("
                    "activity_id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "site_id TEXT NOT NULL, "
                    "event_type TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "amount REAL NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_site_activity_site_ts "
                    "ON site_activity (site_id, created_epoch_ms DESC);"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS tenant_watchlist ("
                    "site_id TEXT NOT NULL, "
                    "plate_text TEXT NOT NULL, "
                    "country_code TEXT NOT NULL, "
                    "category TEXT NOT NULL, "
                    "reason TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "PRIMARY KEY (site_id, plate_text)"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_tenant_watchlist_site "
                    "ON tenant_watchlist (site_id, category);"
                )
            )
            existing = conn.execute(
                self.engine.adapt_sql("SELECT site_id FROM sites WHERE site_id = ?;"),
                (DEFAULT_SITE_ID,),
            ).fetchone()
            if existing is None:
                now_ms = int(time.time() * 1000)
                conn.execute(
                    self.engine.adapt_sql(
                        "INSERT INTO sites "
                        "(site_id, name, address, capacity, timezone, currency, active, "
                        "created_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                    ),
                    (
                        DEFAULT_SITE_ID,
                        "Main Lot",
                        "Central Campus",
                        100,
                        "Europe/Istanbul",
                        "TRY",
                        1,
                        now_ms,
                    ),
                )
            conn.commit()

    @staticmethod
    def _row_to_site(row: tuple[object, ...]) -> ParkingSite:
        return ParkingSite(
            site_id=str(row[0]),
            name=str(row[1]),
            address=str(row[2]),
            capacity=int(str(row[3])),
            timezone=str(row[4]),
            currency=str(row[5]),
            active=bool(int(str(row[6]))),
            created_epoch_ms=int(str(row[7])),
        )

    def resolve_site_id(self, site_id: str | None) -> str:
        clean = (site_id or "").strip().lower() or DEFAULT_SITE_ID
        with self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql("SELECT site_id FROM sites WHERE site_id = ?;"),
                (clean,),
            ).fetchone()
        if row is None:
            raise InvalidInputError(
                f"Unknown parking site: {clean}",
                details={"site_id": clean},
            )
        return clean

    def list_sites(self) -> tuple[ParkingSite, ...]:
        with self.engine.connection() as conn:
            rows = conn.execute(
                "SELECT site_id, name, address, capacity, timezone, currency, active, "
                "created_epoch_ms FROM sites ORDER BY created_epoch_ms ASC, site_id ASC;"
            ).fetchall()
        return tuple(self._row_to_site(tuple(row)) for row in rows)

    def get_site(self, site_id: str) -> ParkingSite:
        clean = site_id.strip().lower()
        with self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT site_id, name, address, capacity, timezone, currency, active, "
                    "created_epoch_ms FROM sites WHERE site_id = ?;"
                ),
                (clean,),
            ).fetchone()
        if row is None:
            raise InvalidInputError(
                f"Unknown parking site: {clean}",
                details={"site_id": clean},
            )
        return self._row_to_site(tuple(row))

    def create_site(
        self,
        *,
        site_id: str,
        name: str,
        address: str = "",
        capacity: int = 100,
        timezone: str = "Europe/Istanbul",
        currency: str = "TRY",
        active: bool = True,
    ) -> ParkingSite:
        clean_id = site_id.strip().lower()
        clean_name = name.strip()
        if not _SITE_ID_PATTERN.fullmatch(clean_id):
            raise InvalidInputError(
                "site_id must match ^[a-z0-9][a-z0-9_-]{0,47}$",
                details={"site_id": site_id},
            )
        if not clean_name:
            raise InvalidInputError("Site name must not be empty")
        if capacity < 1:
            raise InvalidInputError("capacity must be >= 1", details={"capacity": capacity})

        now_ms = int(time.time() * 1000)
        clean_address = address.strip()
        clean_tz = timezone.strip() or "Europe/Istanbul"
        clean_currency = (currency.strip() or "TRY").upper()
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT 1 FROM sites WHERE site_id = ?;"),
                (clean_id,),
            ).fetchone()
            if exists is not None:
                raise InvalidInputError(
                    f"Site already exists: {clean_id}",
                    details={"site_id": clean_id},
                )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO sites "
                    "(site_id, name, address, capacity, timezone, currency, active, "
                    "created_epoch_ms) VALUES (?, ?, ?, ?, ?, ?, ?, ?);"
                ),
                (
                    clean_id,
                    clean_name,
                    clean_address,
                    capacity,
                    clean_tz,
                    clean_currency,
                    1 if active else 0,
                    now_ms,
                ),
            )
            conn.commit()
        return self.get_site(clean_id)

    def delete_site(self, site_id: str) -> bool:
        clean = site_id.strip().lower()
        if clean == DEFAULT_SITE_ID:
            raise InvalidInputError(
                "Cannot delete default parking site",
                details={"site_id": clean},
            )
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT 1 FROM sites WHERE site_id = ?;"),
                (clean,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(
                    f"Unknown parking site: {clean}",
                    details={"site_id": clean},
                )
            conn.execute(
                self.engine.adapt_sql("DELETE FROM tenant_watchlist WHERE site_id = ?;"),
                (clean,),
            )
            conn.execute(
                self.engine.adapt_sql("DELETE FROM site_activity WHERE site_id = ?;"),
                (clean,),
            )
            conn.execute(
                self.engine.adapt_sql("DELETE FROM sites WHERE site_id = ?;"),
                (clean,),
            )
            conn.commit()
        return True

    def record_activity(
        self,
        *,
        site_id: str | None,
        event_type: str,
        plate_text: str,
        amount: float = 0.0,
        created_epoch_ms: int | None = None,
    ) -> SiteActivityItem:
        resolved_site = self.resolve_site_id(site_id)
        ts_ms = int(time.time() * 1000) if created_epoch_ms is None else created_epoch_ms
        clean_type = event_type.strip().lower() or "event"
        clean_plate = plate_text.strip().upper()
        with self._lock, self.engine.connection() as conn:
            if self.engine.parsed.dialect == "postgresql":
                cursor = conn.execute(
                    self.engine.adapt_sql(
                        "INSERT INTO site_activity "
                        "(site_id, event_type, plate_text, amount, created_epoch_ms) "
                        "VALUES (?, ?, ?, ?, ?) RETURNING activity_id;"
                    ),
                    (resolved_site, clean_type, clean_plate, float(amount), ts_ms),
                )
                ret_row = cursor.fetchone()
                activity_id = int(ret_row[0]) if ret_row is not None else 0
            else:
                cursor = conn.execute(
                    "INSERT INTO site_activity "
                    "(site_id, event_type, plate_text, amount, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?);",
                    (resolved_site, clean_type, clean_plate, float(amount), ts_ms),
                )
                activity_id = int(cursor.lastrowid or 0)
            conn.commit()
        return SiteActivityItem(
            activity_id=activity_id,
            site_id=resolved_site,
            event_type=clean_type,
            plate_text=clean_plate,
            amount=float(amount),
            created_epoch_ms=ts_ms,
        )

    def get_site_summary(self, site_id: str, *, recent_limit: int = 10) -> SiteSummaryReport:
        site = self.get_site(site_id)
        clamped_limit = max(1, min(recent_limit, 100))
        with self.engine.connection() as conn:
            agg_row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT "
                    "COALESCE(SUM(CASE WHEN event_type = 'entry' THEN 1 ELSE 0 END), 0), "
                    "COALESCE(SUM(CASE WHEN event_type = 'exit' THEN 1 ELSE 0 END), 0), "
                    "COALESCE(SUM(amount), 0.0) "
                    "FROM site_activity WHERE site_id = ?;"
                ),
                (site.site_id,),
            ).fetchone()
            recent_rows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT activity_id, site_id, event_type, plate_text, amount, "
                    "created_epoch_ms FROM site_activity WHERE site_id = ? "
                    "ORDER BY activity_id DESC LIMIT ?;"
                ),
                (site.site_id, clamped_limit),
            ).fetchall()
        entries = int(agg_row[0]) if agg_row is not None else 0
        exits = int(agg_row[1]) if agg_row is not None else 0
        revenue = round(float(agg_row[2]) if agg_row is not None else 0.0, 2)
        recent = tuple(
            SiteActivityItem(
                activity_id=int(row[0]),
                site_id=str(row[1]),
                event_type=str(row[2]),
                plate_text=str(row[3]),
                amount=round(float(row[4]), 2),
                created_epoch_ms=int(row[5]),
            )
            for row in recent_rows
        )
        return SiteSummaryReport(
            site=site,
            total_entries=entries,
            total_exits=exits,
            total_revenue=revenue,
            recent_events=recent,
        )

    def upsert_site_watchlist(
        self,
        *,
        site_id: str,
        plate_text: str,
        country_code: str = "TR",
        category: str = "allowlist",
        reason: str = "",
    ) -> TenantWatchlistEntry:
        resolved_site = self.resolve_site_id(site_id)
        clean_plate = plate_text.strip().upper().replace(" ", "")
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        clean_country = (country_code.strip() or "TR").upper()
        clean_category = category.strip().lower()
        if clean_category not in ("allowlist", "denylist", "vip"):
            raise InvalidInputError(
                f"Unsupported watchlist category: {category}",
                details={"category": category},
            )
        clean_reason = reason.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "DELETE FROM tenant_watchlist WHERE site_id = ? AND plate_text = ?;"
                ),
                (resolved_site, clean_plate),
            )
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO tenant_watchlist "
                    "(site_id, plate_text, country_code, category, reason, created_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, ?);"
                ),
                (resolved_site, clean_plate, clean_country, clean_category, clean_reason, now_ms),
            )
            conn.commit()
        return TenantWatchlistEntry(
            site_id=resolved_site,
            plate_text=clean_plate,
            country_code=clean_country,
            category=clean_category,
            reason=clean_reason,
            created_epoch_ms=now_ms,
        )

    def list_site_watchlist(self, site_id: str) -> tuple[TenantWatchlistEntry, ...]:
        resolved_site = self.resolve_site_id(site_id)
        with self.engine.connection() as conn:
            rows = conn.execute(
                self.engine.adapt_sql(
                    "SELECT site_id, plate_text, country_code, category, reason, created_epoch_ms "
                    "FROM tenant_watchlist WHERE site_id = ? "
                    "ORDER BY created_epoch_ms DESC, plate_text ASC;"
                ),
                (resolved_site,),
            ).fetchall()
        return tuple(
            TenantWatchlistEntry(
                site_id=str(row[0]),
                plate_text=str(row[1]),
                country_code=str(row[2]),
                category=str(row[3]),
                reason=str(row[4]),
                created_epoch_ms=int(row[5]),
            )
            for row in rows
        )

    def remove_site_watchlist(self, site_id: str, plate_text: str) -> bool:
        resolved_site = self.resolve_site_id(site_id)
        clean_plate = plate_text.strip().upper().replace(" ", "")
        with self._lock, self.engine.connection() as conn:
            existing = conn.execute(
                self.engine.adapt_sql(
                    "SELECT 1 FROM tenant_watchlist WHERE site_id = ? AND plate_text = ?;"
                ),
                (resolved_site, clean_plate),
            ).fetchone()
            if existing is None:
                return False
            conn.execute(
                self.engine.adapt_sql(
                    "DELETE FROM tenant_watchlist WHERE site_id = ? AND plate_text = ?;"
                ),
                (resolved_site, clean_plate),
            )
            conn.commit()
        return True

    def check_site_watchlist(self, site_id: str, plate_text: str) -> TenantWatchlistEntry | None:
        resolved_site = self.resolve_site_id(site_id)
        clean_plate = plate_text.strip().upper().replace(" ", "")
        with self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT site_id, plate_text, country_code, category, reason, created_epoch_ms "
                    "FROM tenant_watchlist WHERE site_id = ? AND plate_text = ?;"
                ),
                (resolved_site, clean_plate),
            ).fetchone()
        if row is None:
            return None
        return TenantWatchlistEntry(
            site_id=str(row[0]),
            plate_text=str(row[1]),
            country_code=str(row[2]),
            category=str(row[3]),
            reason=str(row[4]),
            created_epoch_ms=int(row[5]),
        )


__all__ = [
    "DEFAULT_SITE_ID",
    "ParkingSite",
    "SiteActivityItem",
    "SiteRegistryManager",
    "SiteSummaryReport",
    "TenantWatchlistEntry",
]
