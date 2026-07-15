from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def client_for(tmp_path, **overrides):
    settings = Settings(
        database_path=str(tmp_path / "api.db"),
        nebius_api_key=None,
        **overrides,
    )
    return TestClient(create_app(settings))


def test_case_analysis_and_human_decision(tmp_path):
    client = client_for(tmp_path)

    cases = client.get("/api/cases")
    assert cases.status_code == 200
    assert len(cases.json()) == 6

    analysis = client.post("/api/cases/PO-1042/analyze", headers={"X-Actor": "test.user"})
    assert analysis.status_code == 200
    assert analysis.json()["recommendation"] == "escalate"
    assert analysis.json()["provider"] == "rules"
    assert len(analysis.json()["trace"]) >= 5

    decision = client.post(
        "/api/cases/PO-1042/decision",
        headers={"X-Actor": "test.user"},
        json={"decision": "escalate", "comment": "Price variance exceeds policy tolerance."},
    )
    assert decision.status_code == 200
    assert decision.json()["status"] == "escalated"

    detail = client.get("/api/cases/PO-1042").json()
    assert detail["latest_analysis"]["recommendation"] == "escalate"
    assert any(event["event_type"] == "human_decision" for event in detail["audit"])

    repeated_decision = client.post(
        "/api/cases/PO-1042/decision",
        json={"decision": "approve", "comment": "Attempt to overwrite the final decision."},
    )
    assert repeated_decision.status_code == 409

    repeated_analysis = client.post("/api/cases/PO-1042/analyze")
    assert repeated_analysis.status_code == 409


def test_decision_requires_analysis(tmp_path):
    client = client_for(tmp_path)
    response = client.post(
        "/api/cases/PO-1091/decision",
        json={"decision": "approve", "comment": "All controls have passed."},
    )

    assert response.status_code == 409


def test_critical_block_cannot_be_approved(tmp_path):
    client = client_for(tmp_path)
    analysis = client.post("/api/cases/PO-1114/analyze")
    assert analysis.status_code == 200
    assert analysis.json()["recommendation"] == "block"

    approval = client.post(
        "/api/cases/PO-1114/decision",
        json={"decision": "approve", "comment": "Release despite the changed account."},
    )
    assert approval.status_code == 409
    assert "cannot be approved" in approval.json()["detail"]

    escalation = client.post(
        "/api/cases/PO-1114/decision",
        json={"decision": "escalate", "comment": "Verify the changed account independently."},
    )
    assert escalation.status_code == 200


def test_decision_comment_must_contain_meaningful_text(tmp_path):
    client = client_for(tmp_path)
    client.post("/api/cases/PO-1091/analyze")

    response = client.post(
        "/api/cases/PO-1091/decision",
        json={"decision": "approve", "comment": "   "},
    )

    assert response.status_code == 422


def test_operations_and_evaluation_endpoints(tmp_path):
    client = client_for(tmp_path)
    client.post("/api/cases/PO-1091/analyze")

    operations = client.get("/api/operations")
    assert operations.status_code == 200
    assert operations.json()["analyzed_cases"] == 1
    assert operations.json()["nebius_configured"] is False

    evaluation = client.post("/api/evaluation/run")
    assert evaluation.status_code == 200
    assert evaluation.json()["pass_rate"] == 1.0


def test_security_headers_are_present(tmp_path):
    client = client_for(tmp_path)
    response = client.get("/api/cases")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-request-id"]


def test_request_size_and_rate_limits_are_enforced(tmp_path):
    size_limited = client_for(tmp_path / "size", max_request_bytes=10_000)
    oversized = size_limited.post("/api/cases/PO-1091/analyze", content=b"x" * 10_001)
    assert oversized.status_code == 413

    rate_limited = client_for(tmp_path / "rate", rate_limit_per_minute=10)
    for _ in range(10):
        assert rate_limited.get("/api/cases").status_code == 200
    limited = rate_limited.get("/api/cases")
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "60"
