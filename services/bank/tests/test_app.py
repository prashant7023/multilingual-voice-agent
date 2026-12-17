from fastapi.testclient import TestClient
from pydantic import SecretStr

from aus_bank.api.deps import get_audit, get_sessions
from aus_bank.config import get_settings
from aus_bank.main import create_app


def _client(settings, sessions, audit) -> TestClient:
    app = create_app(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_sessions] = lambda: sessions
    app.dependency_overrides[get_audit] = lambda: audit
    return TestClient(app)


def test_health_reports_simulated_and_database_state(settings, sessions, audit):
    with _client(settings, sessions, audit) as client:
        body = client.get("/health").json()
        assert body["label"] == "Mock AU Core Banking (SIMULATED)"
        assert body["database"] == "down"
        assert client.get("/ready").status_code == 503


def test_tools_need_the_service_token(settings, sessions, audit):
    with _client(settings, sessions, audit) as client:
        r = client.post("/tools/get_rate", json={"call_id": "call-anon"})
        assert r.status_code == 401


def test_unknown_tool_is_404(settings, sessions, audit):
    with _client(settings, sessions, audit) as client:
        r = client.post(
            "/tools/transfer_money",
            json={"call_id": "call-anon"},
            headers={"Authorization": f"Bearer {settings.agent_service_token.get_secret_value()}"},
        )
        assert r.status_code == 404


def test_tool_call_returns_envelope(settings, sessions, audit):
    with _client(settings, sessions, audit) as client:
        r = client.post(
            "/tools/get_account_balance",
            json={"call_id": "call-anon", "args": {}},
            headers={"Authorization": f"Bearer {settings.agent_service_token.get_secret_value()}"},
        )
        assert r.status_code == 200
        assert r.json()["status"] == "needs_verification"
        assert r.json()["simulated"] is True


def test_tool_call_cannot_smuggle_identity(settings, sessions, audit):
    """Extra top-level fields such as cif_id are ignored; the session decides who the caller is."""
    with _client(settings, sessions, audit) as client:
        r = client.post(
            "/tools/get_account_balance",
            json={"call_id": "call-anon", "cif_id": "CIF0000001", "auth_level": 3},
            headers={"Authorization": f"Bearer {settings.agent_service_token.get_secret_value()}"},
        )
        assert r.json()["status"] == "needs_verification"


def test_demo_routes_are_local_only_without_password(settings, sessions, audit):
    with _client(settings, sessions, audit) as client:
        assert client.delete("/demo/faults").status_code == 200
        r = client.delete("/demo/faults", headers={"X-Forwarded-For": "203.0.113.9"})
        assert r.status_code == 403


def test_open_console_needs_no_password(settings, sessions, audit):
    settings.console_open = True
    settings.console_password = SecretStr("demo-pass")
    with _client(settings, sessions, audit) as client:
        r = client.delete("/demo/faults", headers={"X-Forwarded-For": "203.0.113.9"})
        assert r.status_code == 200
