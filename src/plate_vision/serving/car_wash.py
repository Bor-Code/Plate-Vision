from __future__ import annotations

import threading
import time
import uuid
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field

from plate_vision.utils.exceptions import InvalidInputError

if TYPE_CHECKING:
    from plate_vision.db.engine import DatabaseEngine

WashPackageCode = Literal["exterior", "interior_exterior", "detailing_vip", "tire_care"]
WashOrderStatus = Literal["queued", "washing", "drying", "ready", "delivered", "cancelled"]


class WashPackageInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: WashPackageCode
    label: str
    price: float = Field(gt=0.0)
    duration_minutes: int = Field(gt=0)


DEFAULT_WASH_PACKAGES: tuple[WashPackageInfo, ...] = (
    WashPackageInfo(code="exterior", label="Dis Yikama", price=180.0, duration_minutes=20),
    WashPackageInfo(
        code="interior_exterior",
        label="Ic & Dis Yikama",
        price=350.0,
        duration_minutes=40,
    ),
    WashPackageInfo(
        code="detailing_vip",
        label="VIP Detayli Temizlik",
        price=1200.0,
        duration_minutes=120,
    ),
    WashPackageInfo(
        code="tire_care", label="Jant & Lastik Bakimi", price=220.0, duration_minutes=25
    ),
)

_PACKAGE_MAP: dict[str, WashPackageInfo] = {pkg.code: pkg for pkg in DEFAULT_WASH_PACKAGES}


class CarWashOrder(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    order_id: str
    plate_text: str
    package_code: WashPackageCode
    package_label: str
    price: float = Field(ge=0.0)
    status: WashOrderStatus
    notes: str
    created_epoch_ms: int = Field(ge=0)
    updated_epoch_ms: int = Field(ge=0)


class CarWashQueueSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    queued_count: int = Field(ge=0)
    in_progress_count: int = Field(ge=0)
    ready_count: int = Field(ge=0)
    delivered_count: int = Field(ge=0)
    total_revenue: float = Field(ge=0.0)
    packages: tuple[WashPackageInfo, ...]
    orders: tuple[CarWashOrder, ...]


def _normalize_plate(plate_text: str) -> str:
    return "".join(plate_text.strip().upper().split())


def _as_package_code(raw: str) -> WashPackageCode:
    val = raw.strip().lower()
    if val == "interior_exterior":
        return "interior_exterior"
    if val == "detailing_vip":
        return "detailing_vip"
    if val == "tire_care":
        return "tire_care"
    return "exterior"


def _as_order_status(raw: str) -> WashOrderStatus:
    val = raw.strip().lower()
    if val == "washing":
        return "washing"
    if val == "drying":
        return "drying"
    if val == "ready":
        return "ready"
    if val == "delivered":
        return "delivered"
    if val == "cancelled":
        return "cancelled"
    return "queued"


class CarWashManager:
    """Dual-dialect car wash and detailing order queue manager."""

    def __init__(self, engine: DatabaseEngine) -> None:
        self.engine = engine
        self._lock = threading.Lock()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE TABLE IF NOT EXISTS car_wash_orders ("
                    "order_id TEXT PRIMARY KEY, "
                    "plate_text TEXT NOT NULL, "
                    "package_code TEXT NOT NULL, "
                    "package_label TEXT NOT NULL, "
                    "price REAL NOT NULL, "
                    "status TEXT NOT NULL, "
                    "notes TEXT NOT NULL, "
                    "created_epoch_ms INTEGER NOT NULL, "
                    "updated_epoch_ms INTEGER NOT NULL"
                    ");"
                )
            )
            conn.execute(
                self.engine.adapt_ddl(
                    "CREATE INDEX IF NOT EXISTS idx_car_wash_status "
                    "ON car_wash_orders (status, created_epoch_ms DESC);"
                )
            )
            conn.commit()

    @staticmethod
    def _row_to_order(row: tuple[object, ...]) -> CarWashOrder:
        return CarWashOrder(
            order_id=str(row[0]),
            plate_text=str(row[1]),
            package_code=_as_package_code(str(row[2])),
            package_label=str(row[3]),
            price=float(str(row[4])),
            status=_as_order_status(str(row[5])),
            notes=str(row[6]),
            created_epoch_ms=max(0, int(str(row[7]))),
            updated_epoch_ms=max(0, int(str(row[8]))),
        )

    def create_order(
        self,
        plate_text: str,
        package_code: WashPackageCode,
        *,
        notes: str = "",
    ) -> CarWashOrder:
        clean_plate = _normalize_plate(plate_text)
        if len(clean_plate) < 2:
            raise InvalidInputError("plate_text must have at least 2 characters")
        pkg = _PACKAGE_MAP.get(package_code)
        if pkg is None:
            raise InvalidInputError(f"Unsupported wash package: {package_code}")
        now_ms = int(time.time() * 1000)
        order_id = f"wsh-{uuid.uuid4().hex[:10]}"
        clean_notes = notes.strip()[:240]
        with self._lock, self.engine.connection() as conn:
            conn.execute(
                self.engine.adapt_sql(
                    "INSERT INTO car_wash_orders "
                    "(order_id, plate_text, package_code, package_label, price, status, notes, "
                    "created_epoch_ms, updated_epoch_ms) "
                    "VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?);"
                ),
                (
                    order_id,
                    clean_plate,
                    pkg.code,
                    pkg.label,
                    pkg.price,
                    clean_notes,
                    now_ms,
                    now_ms,
                ),
            )
            conn.commit()
        return CarWashOrder(
            order_id=order_id,
            plate_text=clean_plate,
            package_code=pkg.code,
            package_label=pkg.label,
            price=pkg.price,
            status="queued",
            notes=clean_notes,
            created_epoch_ms=now_ms,
            updated_epoch_ms=now_ms,
        )

    def advance_status(self, order_id: str, status: WashOrderStatus) -> CarWashOrder:
        clean_id = order_id.strip()
        now_ms = int(time.time() * 1000)
        with self._lock, self.engine.connection() as conn:
            exists = conn.execute(
                self.engine.adapt_sql("SELECT order_id FROM car_wash_orders WHERE order_id = ?;"),
                (clean_id,),
            ).fetchone()
            if exists is None:
                raise InvalidInputError(f"Unknown wash order: {clean_id}")
            conn.execute(
                self.engine.adapt_sql(
                    "UPDATE car_wash_orders SET status = ?, updated_epoch_ms = ? "
                    "WHERE order_id = ?;"
                ),
                (status, now_ms, clean_id),
            )
            conn.commit()
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT order_id, plate_text, package_code, package_label, price, status, "
                    "notes, created_epoch_ms, updated_epoch_ms "
                    "FROM car_wash_orders WHERE order_id = ?;"
                ),
                (clean_id,),
            ).fetchone()
        assert row is not None
        return self._row_to_order(tuple(row))

    def plate_pending_total(self, plate_text: str) -> float:
        clean_plate = _normalize_plate(plate_text)
        if not clean_plate:
            return 0.0
        with self.engine.connection() as conn:
            row = conn.execute(
                self.engine.adapt_sql(
                    "SELECT COALESCE(SUM(price), 0.0) FROM car_wash_orders "
                    "WHERE plate_text = ? AND status IN ('queued', 'washing', 'drying', 'ready');"
                ),
                (clean_plate,),
            ).fetchone()
        return round(float(row[0]) if row is not None else 0.0, 2)

    def summary(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> CarWashQueueSummary:
        clamped = max(1, min(limit, 200))
        with self.engine.connection() as conn:
            all_rows = conn.execute(
                "SELECT order_id, plate_text, package_code, package_label, price, status, "
                "notes, created_epoch_ms, updated_epoch_ms "
                "FROM car_wash_orders ORDER BY created_epoch_ms DESC;"
            ).fetchall()
        all_orders = tuple(self._row_to_order(tuple(r)) for r in all_rows)
        status_filter = (status or "").strip().lower()
        filtered = tuple(o for o in all_orders if not status_filter or o.status == status_filter)[
            :clamped
        ]
        queued = sum(1 for o in all_orders if o.status == "queued")
        in_prog = sum(1 for o in all_orders if o.status in ("washing", "drying"))
        ready = sum(1 for o in all_orders if o.status == "ready")
        delivered = sum(1 for o in all_orders if o.status == "delivered")
        revenue = round(sum(o.price for o in all_orders if o.status == "delivered"), 2)
        return CarWashQueueSummary(
            queued_count=queued,
            in_progress_count=in_prog,
            ready_count=ready,
            delivered_count=delivered,
            total_revenue=revenue,
            packages=DEFAULT_WASH_PACKAGES,
            orders=filtered,
        )


__all__ = [
    "DEFAULT_WASH_PACKAGES",
    "CarWashManager",
    "CarWashOrder",
    "CarWashQueueSummary",
    "WashOrderStatus",
    "WashPackageCode",
    "WashPackageInfo",
]
