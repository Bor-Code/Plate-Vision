import csv
import io

from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.utils.storage import InMemoryPredictionStore, PredictionAuditRecord


class _UnsupportedCustomStore:
    def __init__(self) -> None:
        self._records: list[PredictionAuditRecord] = []

    def save(self, record: PredictionAuditRecord) -> None:
        self._records.append(record)

    def list_records(self, limit: int | None = None) -> tuple[PredictionAuditRecord, ...]:
        if limit is None:
            return tuple(self._records)
        return tuple(self._records[-limit:])


def test_serving_audit_csv_export_and_prune_endpoints() -> None:
    store = InMemoryPredictionStore()
    store.save(
        PredictionAuditRecord(
            payload_sha256="a" * 64,
            country_code="TR",
            plate_texts=("34SVS06",),
            confidences=(0.98,),
            latency_ms=10.0,
            cached=False,
            timestamp_epoch_ms=1_000,
        )
    )
    store.save(
        PredictionAuditRecord(
            payload_sha256="b" * 64,
            country_code="DE",
            plate_texts=("BABC123",),
            confidences=(0.96,),
            latency_ms=12.0,
            cached=True,
            timestamp_epoch_ms=2_000,
        )
    )
    store.save(
        PredictionAuditRecord(
            payload_sha256="c" * 64,
            country_code="TR",
            plate_texts=("06ANK001",),
            confidences=(0.94,),
            latency_ms=8.0,
            cached=False,
            timestamp_epoch_ms=3_000,
        )
    )

    app = create_app(config=ServingConfig(), storage=store)
    client = AsgiTestClient(app)

    export_all = client.get("/v1/audit/export.csv")
    assert export_all.status_code == 200
    assert export_all.headers["content-type"].startswith("text/csv")
    assert 'filename="plate_audit_export.csv"' in export_all.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(export_all.text)))
    assert len(rows) == 4
    assert rows[0] == [
        "timestamp_epoch_ms",
        "country_code",
        "plate_texts",
        "confidences",
        "latency_ms",
        "cached",
        "payload_sha256",
    ]
    assert rows[1][2] == "34SVS06"

    export_tr = client.get("/v1/audit/export.csv?country_code=tr&limit=1")
    assert export_tr.status_code == 200
    tr_rows = list(csv.reader(io.StringIO(export_tr.text)))
    assert len(tr_rows) == 2
    assert tr_rows[1][2] == "06ANK001"

    bad_limit = client.get("/v1/audit/export.csv?limit=0")
    assert bad_limit.status_code == 422

    bad_prune = client.request("DELETE", "/v1/audit/prune?older_than_epoch_ms=-1")
    assert bad_prune.status_code == 422

    pruned = client.request("DELETE", "/v1/audit/prune?older_than_epoch_ms=2001")
    assert pruned.status_code == 200
    prune_payload = pruned.json()
    assert prune_payload["deleted_count"] == 2
    assert prune_payload["remaining_count"] == 1
    assert prune_payload["cutoff_epoch_ms"] == 2001

    custom_app = create_app(
        config=ServingConfig(),
        storage=_UnsupportedCustomStore(),
    )
    custom_client = AsgiTestClient(custom_app)
    unsupported = custom_client.request("DELETE", "/v1/audit/prune?older_than_epoch_ms=100")
    assert unsupported.status_code == 422
