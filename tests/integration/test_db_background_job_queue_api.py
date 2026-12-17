import time
from pathlib import Path
from typing import Any

from plate_vision.db import DatabaseEngine, JobQueueManager
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.auth import is_admin_only_path


def _login_headers(client: AsgiTestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_job_queue_manager_backoff_dead_letter_and_retry(tmp_path: Path) -> None:
    engine = DatabaseEngine(database_url=f"sqlite:///{tmp_path / 'jobs.db'}")
    queue = JobQueueManager(engine, base_backoff_ms=500)

    ok_job = queue.enqueue("digest", {"k": "v"}, max_attempts=2, now_epoch_ms=1000)
    bad_job = queue.enqueue("flaky", {"should_fail": True}, max_attempts=2, now_epoch_ms=1000)

    attempts_seen: dict[str, int] = {}

    def _handler(job: Any) -> str:
        attempts_seen[job.job_id] = attempts_seen.get(job.job_id, 0) + 1
        if job.payload.get("should_fail"):
            raise RuntimeError("boom")
        return f"done:{job.job_type}"

    batch1 = queue.process_due_jobs(_handler, now_epoch_ms=1000, limit=10)
    assert len(batch1) == 2

    refreshed_ok = queue.get_job(ok_job.job_id)
    assert refreshed_ok.status == "completed"
    assert refreshed_ok.result_summary == "done:digest"

    refreshed_bad = queue.get_job(bad_job.job_id)
    assert refreshed_bad.status == "failed"
    assert refreshed_bad.attempts == 1
    assert refreshed_bad.next_run_epoch_ms == 1500
    assert "boom" in refreshed_bad.last_error

    # Before backoff expires (1400 < 1500), nothing is due.
    assert queue.process_due_jobs(_handler, now_epoch_ms=1400, limit=10) == ()

    # At 1500, 2nd attempt hits max_attempts=2 -> dead_letter.
    batch2 = queue.process_due_jobs(_handler, now_epoch_ms=1500, limit=10)
    assert len(batch2) == 1
    assert batch2[0].status == "dead_letter"
    assert queue.stats().dead_letter == 1

    retried = queue.retry_job(bad_job.job_id, now_epoch_ms=2000)
    assert retried.status == "pending"
    assert retried.attempts == 0


def test_background_jobs_admin_api_flow(monkeypatch: Any, tmp_path: Path) -> None:
    monkeypatch.setenv("PLATE_VISION_DOMAIN_SQLITE_PATH", str(tmp_path / "domain.db"))
    monkeypatch.setenv("PLATE_VISION_AUTH_SQLITE_PATH", str(tmp_path / "auth.db"))
    monkeypatch.setenv("PLATE_VISION_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("PLATE_VISION_ADMIN_PASSWORD", "admin-pass")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_USERNAME", "operator")
    monkeypatch.setenv("PLATE_VISION_OPERATOR_PASSWORD", "operator-pass")

    assert is_admin_only_path("/v1/admin/jobs", "GET") is True
    assert is_admin_only_path("/v1/admin/jobs/process", "POST") is True

    client = AsgiTestClient(create_app())
    admin_headers = _login_headers(client, "admin", "admin-pass")
    op_headers = _login_headers(client, "operator", "operator-pass")

    assert client.get("/v1/admin/jobs", headers=op_headers).status_code == 403

    enq_ok = client.post(
        "/v1/admin/jobs",
        headers=admin_headers,
        json={"job_type": "audit_digest", "payload": {"scope": "test"}, "max_attempts": 2},
    )
    assert enq_ok.status_code == 200
    ok_id = enq_ok.json()["job_id"]

    enq_fail = client.post(
        "/v1/admin/jobs",
        headers=admin_headers,
        json={"job_type": "fail_test", "payload": {"error": "bad backend"}, "max_attempts": 2},
    )
    assert enq_fail.status_code == 200
    fail_id = enq_fail.json()["job_id"]

    now_ms = int(time.time() * 1000)
    proc1 = client.post(
        "/v1/admin/jobs/process",
        headers=admin_headers,
        json={"limit": 10, "now_epoch_ms": now_ms + 50},
    )
    assert proc1.status_code == 200
    assert proc1.json()["stats"]["completed"] == 1
    assert proc1.json()["stats"]["failed"] == 1

    proc2 = client.post(
        "/v1/admin/jobs/process",
        headers=admin_headers,
        json={"limit": 10, "now_epoch_ms": now_ms + 5000},
    )
    assert proc2.status_code == 200
    assert proc2.json()["stats"]["dead_letter"] == 1

    retried = client.post(f"/v1/admin/jobs/{fail_id}/retry", headers=admin_headers)
    assert retried.status_code == 200
    assert retried.json()["status"] == "pending"

    listed = client.get("/v1/admin/jobs?limit=20", headers=admin_headers)
    assert listed.status_code == 200
    job_ids = {item["job_id"] for item in listed.json()["jobs"]}
    assert {ok_id, fail_id} <= job_ids
