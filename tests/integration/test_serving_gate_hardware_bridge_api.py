from plate_vision.config.schema import ServingConfig
from plate_vision.serving.app import AsgiTestClient, create_app
from plate_vision.serving.gate_bridge import GateBridgeConfig, GateHardwareBridge


def test_gate_hardware_bridge_led_and_relay_dispatch() -> None:
    dispatched: list[tuple[str, bytes, float]] = []

    def _fake_transport(url: str, body: bytes, timeout: float) -> int:
        dispatched.append((url, body, timeout))
        return 200

    bridge = GateHardwareBridge(
        config=GateBridgeConfig(relay_url="http://127.0.0.1:9001/open", dry_run=False),
        transport=_fake_transport,
    )
    app = create_app(config=ServingConfig())
    client = AsgiTestClient(app)

    admin_token = client.post(
        "/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    ).json()["token"]
    op_token = client.post(
        "/v1/auth/login",
        json={"username": "operator", "password": "operator123"},
    ).json()["token"]
    admin_hdrs = {"Authorization": f"Bearer {admin_token}"}
    op_hdrs = {"Authorization": f"Bearer {op_token}"}

    op_cfg = client.post(
        "/v1/gate/hardware/config",
        json={"relay_url": "http://192.168.1.99/gate", "dry_run": False},
        headers=op_hdrs,
    )
    assert op_cfg.status_code == 403

    cfg_res = client.post(
        "/v1/gate/hardware/config",
        json={"relay_url": "http://192.168.1.99/gate", "dry_run": True},
        headers=admin_hdrs,
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["dry_run"] is True

    entry = client.post(
        "/v1/parking/entry",
        json={"plate_text": "34LED10", "country_code": "TR", "timestamp_ms": 1_700_000_000_000},
        headers=op_hdrs,
    )
    assert entry.status_code == 200

    status_after = client.get("/v1/gate/hardware/status", headers=op_hdrs)
    assert status_after.status_code == 200
    status_body = status_after.json()
    assert status_body["led"]["line_1"] == "34LED10"
    assert status_body["led"]["color"] == "green"
    assert status_body["led"]["barrier_open"] is True
    assert status_body["history_count"] == 1

    pulse = client.post(
        "/v1/gate/hardware/pulse",
        json={"line_1": "ACIL CIKIS", "line_2": "SERBEST GECIS"},
        headers=op_hdrs,
    )
    assert pulse.status_code == 200
    assert pulse.json()["led"]["line_1"] == "ACIL CIKIS"

    # Direct unit test of HTTP transport dispatch when dry_run=False
    rec = bridge.manual_pulse(line_1="TEST", line_2="OPEN")
    assert rec.delivered is True
    assert rec.status_code == 200
    assert len(dispatched) == 1
    assert dispatched[0][0] == "http://127.0.0.1:9001/open"
