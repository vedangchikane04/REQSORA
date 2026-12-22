from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.database import Base
from app.core.encryption import encrypt_secret
from app.models.automation import AutomationEvent
from app.models.intelligence import ProjectTask
from app.models.jira import JiraConnection, JiraProjectMapping
from app.models.mixins import utcnow
from app.models.requirement import ProjectRequirement
from app.schemas.n8n_integration import EventReserveRequest
from app.services.n8n_integration_service import N8nIntegrationService
from tests.conftest import register_and_auth


SERVICE_KEY = "inbound-service-key-test-111"
CALLBACK_SECRET = "inbound-callback-secret-test-222"
OUTBOUND_KEY = "outbound-api-key-test-333"


@pytest.fixture()
def n8n_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("N8N_INBOUND_SERVICE_KEY", SERVICE_KEY)
    monkeypatch.setenv("N8N_CALLBACK_SECRET", CALLBACK_SECRET)
    monkeypatch.setenv("N8N_OUTBOUND_API_KEY", OUTBOUND_KEY)
    monkeypatch.setenv("N8N_RETRY_BASE_BACKOFF_SECONDS", "60")
    monkeypatch.setenv("N8N_RETRY_MAX_BACKOFF_SECONDS", "300")
    monkeypatch.setenv("REPORT_STORAGE_DIR", str(tmp_path / "reports"))
    get_settings.cache_clear()
    try:
        yield {
            "service_headers": {
                "X-Reqsora-Service-Key": SERVICE_KEY,
                "X-N8N-Workflow": "wf-test",
                "X-N8N-Execution-ID": "exec-001",
            },
            "callback_headers": {
                "X-Reqsora-Secret": CALLBACK_SECRET,
            },
            "tmp_path": tmp_path,
        }
    finally:
        get_settings.cache_clear()


def _create_org_and_project(client: TestClient, email: str, org_name: str, proj_name: str) -> dict:
    auth = register_and_auth(client, email=email, organization_name=org_name)
    org_id = auth["organizations"][0]["organization_id"]
    user_id = auth["user"]["id"]
    headers = {"Authorization": f"Bearer {auth['access_token']}", "X-Organization-ID": org_id}
    proj = client.post("/api/projects", headers=headers, json={"name": proj_name}).json()
    return {
        "auth": auth,
        "org_id": org_id,
        "user_id": user_id,
        "headers": headers,
        "project": proj,
        "project_id": proj["id"],
    }


def test_credential_separation_and_fail_closed(client: TestClient, monkeypatch) -> None:
    monkeypatch.delenv("N8N_INBOUND_SERVICE_KEY", raising=False)
    get_settings.cache_clear()
    try:
        # Unconfigured service key fails closed with 503
        r503 = client.get(
            "/api/internal/n8n/dead-letter",
            headers={"X-Reqsora-Service-Key": "anything"},
        )
        assert r503.status_code == 503

        monkeypatch.setenv("N8N_INBOUND_SERVICE_KEY", SERVICE_KEY)
        monkeypatch.setenv("N8N_CALLBACK_SECRET", CALLBACK_SECRET)
        monkeypatch.setenv("N8N_OUTBOUND_API_KEY", OUTBOUND_KEY)
        get_settings.cache_clear()

        # Outbound key and callback secret MUST NOT authenticate inbound service API
        assert (
            client.get(
                "/api/internal/n8n/dead-letter",
                headers={"X-Reqsora-Service-Key": OUTBOUND_KEY},
            ).status_code
            == 401
        )
        assert (
            client.get(
                "/api/internal/n8n/dead-letter",
                headers={"X-Reqsora-Service-Key": CALLBACK_SECRET},
            ).status_code
            == 401
        )
        assert (
            client.get(
                "/api/internal/n8n/dead-letter",
                headers={"X-Reqsora-Service-Key": SERVICE_KEY},
            ).status_code
            == 200
        )

        # Service key MUST NOT authenticate callback webhook
        cb = client.post(
            "/api/webhooks/n8n/callback",
            headers={"X-Reqsora-Secret": SERVICE_KEY},
            json={
                "delivery_id": "cb-sep-1",
                "organization_id": "00000000-0000-0000-0000-000000000001",
                "callback_type": "WORKFLOW_RESULT",
                "status": "COMPLETED",
            },
        )
        assert cb.status_code == 401
    finally:
        get_settings.cache_clear()


def test_event_reservation_duplicates_and_lease_reclaim(
    client: TestClient, db_session: Session, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "ev-owner@acme.io", "Ev Org", "Ev Proj")
    sh = n8n_env["service_headers"]

    body = {
        "organization_id": ctx["org_id"],
        "project_id": ctx["project_id"],
        "event_type": "SCOPE_DRIFT_DETECTED",
        "idempotency_key": "scope:proj1:drift-1",
        "source_workflow": "WF-01",
        "payload": {"title": "New endpoint added", "api_key": "should-be-scrubbed"},
        "max_attempts": 2,
        "lease_seconds": 300,
    }
    first = client.post("/api/internal/n8n/events/reserve", headers=sh, json=body)
    assert first.status_code == 200, first.text
    d1 = first.json()
    assert d1["reserved"] is True
    assert d1["duplicate"] is False
    assert d1["status"] == "RESERVED"

    # Confirm secret was scrubbed from stored payload
    stored = db_session.get(AutomationEvent, UUID(d1["event_id"]))
    assert stored is not None
    assert stored.payload["api_key"] == "[REDACTED]"

    # Duplicate while actively leased returns reserved=False
    dup = client.post("/api/internal/n8n/events/reserve", headers=sh, json=body)
    assert dup.status_code == 200
    assert dup.json()["reserved"] is False
    assert dup.json()["duplicate"] is True
    assert dup.json()["reason"] == "already_reserved"

    # Expire the lease -> reclaim succeeds atomically
    stored.lease_expires_at = utcnow() - timedelta(seconds=10)
    db_session.commit()
    reclaimed = client.post("/api/internal/n8n/events/reserve", headers=sh, json=body)
    assert reclaimed.status_code == 200
    assert reclaimed.json()["reserved"] is True
    assert reclaimed.json()["duplicate"] is True
    assert reclaimed.json()["reason"] == "reclaimed_lease"

    # Complete event -> cannot be reserved again
    done = client.post(
        f"/api/internal/n8n/events/{d1['event_id']}/complete",
        headers=sh,
        json={"organization_id": ctx["org_id"], "status": "DELIVERED"},
    )
    assert done.status_code == 200
    assert done.json()["status"] == "DELIVERED"

    after_done = client.post("/api/internal/n8n/events/reserve", headers=sh, json=body)
    assert after_done.status_code == 200
    assert after_done.json()["reserved"] is False
    assert after_done.json()["reason"] == "already_delivered"


def test_concurrent_duplicate_event_reservations(tmp_path: Path, n8n_env) -> None:
    """Verify exactly one concurrent caller wins atomic event reservation (uses TEST_DATABASE_URL when set)."""
    import os
    from sqlalchemy.engine import make_url

    test_pg_url = os.getenv("TEST_DATABASE_URL")
    if test_pg_url:
        parsed = make_url(test_pg_url)
        assert parsed.database != "deliveryguard_db", "Refusing to run concurrency test on deliveryguard_db!"
        c_engine = create_engine(test_pg_url, pool_pre_ping=True, future=True)
        Base.metadata.drop_all(bind=c_engine)
    else:
        db_file = tmp_path / "concurrency.sqlite"
        c_engine = create_engine(
            f"sqlite+pysqlite:///{db_file}",
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )
    Base.metadata.create_all(bind=c_engine)
    SessionFactory = sessionmaker(bind=c_engine, autoflush=False, autocommit=False)

    from app.models.organization import Organization

    with SessionFactory() as seed:
        org = Organization(name="Concurrent Org", slug="concurrent-org")
        seed.add(org)
        seed.commit()
        org_id = org.id

    def _attempt(worker_num: int) -> bool:
        with SessionFactory() as sess:
            svc = N8nIntegrationService(sess)
            res = svc.reserve_event(
                EventReserveRequest(
                    organization_id=org_id,
                    event_type="HIGH_RISK_DETECTED",
                    idempotency_key="risk:concurrent:001",
                    payload={"seq": worker_num},
                ),
                worker_id=f"worker-{worker_num}",
            )
            return res.reserved

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_attempt, range(6)))

    assert results.count(True) == 1, f"Expected exactly 1 winner, got {results}"
    assert results.count(False) == 5
    if test_pg_url:
        Base.metadata.drop_all(bind=c_engine)
    c_engine.dispose()


def test_callback_processing_and_tenant_isolation(
    client: TestClient, n8n_env
) -> None:
    org_a = _create_org_and_project(client, "cb-a@acme.io", "CB Org A", "Proj A")
    org_b = _create_org_and_project(client, "cb-b@acme.io", "CB Org B", "Proj B")
    sh = n8n_env["service_headers"]
    ch = n8n_env["callback_headers"]

    # Reserve event in Org A
    ev = client.post(
        "/api/internal/n8n/events/reserve",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "project_id": org_a["project_id"],
            "event_type": "APPROVAL_REQUIRED",
            "idempotency_key": "cb-ev-1",
        },
    ).json()

    # Cross-tenant project_id mismatch rejected with 403
    bad_tenant = client.post(
        "/api/webhooks/n8n/callback",
        headers=ch,
        json={
            "delivery_id": "cb-cross-1",
            "organization_id": org_a["org_id"],
            "project_id": org_b["project_id"],
            "callback_type": "WORKFLOW_RESULT",
            "status": "COMPLETED",
        },
    )
    assert bad_tenant.status_code == 403

    # Create CR with pending approval in Org A
    cr = client.post(
        f"/api/projects/{org_a['project_id']}/change-requests",
        headers=org_a["headers"],
        json={"title": "Add SSO", "submit_immediately": True},
    ).json()
    approval_id = client.get(
        f"/api/approvals?project_id={org_a['project_id']}", headers=org_a["headers"]
    ).json()[0]["id"]

    # Valid callback approves approval, syncs CR, records activity, marks event DELIVERED
    cb_body = {
        "delivery_id": "cb-ok-1",
        "organization_id": org_a["org_id"],
        "project_id": org_a["project_id"],
        "automation_event_id": ev["event_id"],
        "callback_type": "APPROVAL_DECISION",
        "entity_id": approval_id,
        "status": "APPROVED",
        "notes": "Approved via Slack token=secret123",
        "workflow_name": "WF-10",
        "execution_id": "exec-cb-1",
    }
    ok = client.post("/api/webhooks/n8n/callback", headers=ch, json=cb_body)
    assert ok.status_code == 200
    assert ok.json()["processed"] is True

    dup = client.post("/api/webhooks/n8n/callback", headers=ch, json=cb_body)
    assert dup.status_code == 200
    assert dup.json()["status"] == "duplicate"

    acts = client.get(
        f"/api/automations/approvals/{approval_id}/activities", headers=org_a["headers"]
    )
    assert acts.status_code == 200
    assert any(a["activity_type"] == "DECIDED" for a in acts.json())

    # Org B cannot read Org A's approval activities
    assert (
        client.get(
            f"/api/automations/approvals/{approval_id}/activities", headers=org_b["headers"]
        ).status_code
        == 404
    )

    cr_after = client.get(
        f"/api/change-requests?project_id={org_a['project_id']}", headers=org_a["headers"]
    ).json()[0]
    assert cr_after["status"] == "APPROVED"


def test_notification_authorization_delivery_reservation_and_in_app(
    client: TestClient, n8n_env
) -> None:
    org_a = _create_org_and_project(client, "na@acme.io", "Notif A", "PA")
    org_b = _create_org_and_project(client, "nb@acme.io", "Notif B", "PB")
    sh = n8n_env["service_headers"]

    # Mute SLACK and set min_severity=HIGH for Org A owner
    pref = client.put(
        "/api/notifications/preferences",
        headers=org_a["headers"],
        json={
            "in_app_enabled": True,
            "email_enabled": True,
            "slack_enabled": False,
            "digest_enabled": False,
            "min_severity": "HIGH",
            "muted_event_types": ["DEADLINE_APPROACHING"],
        },
    )
    assert pref.status_code == 200

    # Cross-tenant user_id must be excluded without leaking email
    auth_res = client.post(
        "/api/internal/n8n/notifications/authorize-recipients",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "project_id": org_a["project_id"],
            "event_type": "HIGH_RISK_DETECTED",
            "channel": "EMAIL",
            "severity": "HIGH",
            "candidate_user_ids": [org_a["user_id"], org_b["user_id"]],
        },
    )
    assert auth_res.status_code == 200
    data = auth_res.json()
    assert [r["user_id"] for r in data["authorized"]] == [org_a["user_id"]]
    assert any(
        e["user_id"] == org_b["user_id"] and e["reason"] == "not_authorized_member"
        for e in data["excluded"]
    )
    assert "nb@acme.io" not in auth_res.text

    # Disabled SLACK channel excluded
    slack_res = client.post(
        "/api/internal/n8n/notifications/authorize-recipients",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "event_type": "HIGH_RISK_DETECTED",
            "channel": "SLACK",
            "severity": "CRITICAL",
            "candidate_user_ids": [org_a["user_id"]],
        },
    ).json()
    assert slack_res["authorized"] == []
    assert slack_res["excluded"][0]["reason"] == "slack_disabled"

    # Below min_severity excluded
    low_res = client.post(
        "/api/internal/n8n/notifications/authorize-recipients",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "event_type": "HIGH_RISK_DETECTED",
            "channel": "EMAIL",
            "severity": "INFO",
            "candidate_user_ids": [org_a["user_id"]],
        },
    ).json()
    assert low_res["excluded"][0]["reason"] == "below_min_severity"

    # Atomic delivery reservation & duplicate prevention
    del_body = {
        "organization_id": org_a["org_id"],
        "project_id": org_a["project_id"],
        "user_id": org_a["user_id"],
        "channel": "EMAIL",
        "event_type": "HIGH_RISK_DETECTED",
        "severity": "HIGH",
        "idempotency_key": "notif-deliv-uniq-1",
    }
    r1 = client.post("/api/internal/n8n/notifications/deliveries/reserve", headers=sh, json=del_body)
    assert r1.status_code == 200
    assert r1.json()["reserved"] is True
    delivery_id = r1.json()["delivery_id"]

    r2 = client.post("/api/internal/n8n/notifications/deliveries/reserve", headers=sh, json=del_body)
    assert r2.status_code == 200
    assert r2.json()["reserved"] is False
    assert r2.json()["duplicate"] is True

    # Complete delivery
    comp = client.post(
        f"/api/internal/n8n/notifications/deliveries/{delivery_id}/complete",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "status": "SENT",
            "provider_message_id": "msg-abc-123",
        },
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "SENT"

    # Create in-app notification idempotently
    in_app_body = {
        "organization_id": org_a["org_id"],
        "project_id": org_a["project_id"],
        "user_id": org_a["user_id"],
        "event_type": "HIGH_RISK_DETECTED",
        "title": "Critical Delivery Risk",
        "message": "Risk score hit 85",
        "severity": "CRITICAL",
        "dedup_key": "inapp-risk-1",
    }
    na1 = client.post("/api/internal/n8n/notifications/in-app", headers=sh, json=in_app_body)
    assert na1.status_code == 200 and na1.json()["created"] is True
    na2 = client.post("/api/internal/n8n/notifications/in-app", headers=sh, json=in_app_body)
    assert na2.status_code == 200 and na2.json()["created"] is False and na2.json()["duplicate"] is True

    # Cross-tenant in-app notification rejected
    cross_na = client.post(
        "/api/internal/n8n/notifications/in-app",
        headers=sh,
        json={**in_app_body, "user_id": org_b["user_id"], "dedup_key": "inapp-cross"},
    )
    assert cross_na.status_code == 403

    # User-facing delivery history
    hist = client.get("/api/notifications/deliveries", headers=org_a["headers"])
    assert hist.status_code == 200
    assert len(hist.json()) == 1


def test_retry_eligibility_max_attempts_dead_letter_and_requeue(
    client: TestClient, db_session: Session, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "retry@acme.io", "Retry Org", "Retry Proj")
    sh = n8n_env["service_headers"]

    ev = client.post(
        "/api/internal/n8n/events/reserve",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "project_id": ctx["project_id"],
            "event_type": "INTEGRATION_SYNC_FAILED",
            "idempotency_key": "retry-ev-1",
            "max_attempts": 2,
        },
    ).json()
    ev_id = ev["event_id"]

    # Attempt 1 fails -> RETRYING with exponential backoff (60s)
    f1 = client.post(
        f"/api/internal/n8n/retry-queue/{ev_id}/result",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "succeeded": False,
            "error_code": "UPSTREAM_502",
            "error_message": "Bad gateway bearer secret-token-xyz",
            "workflow_name": "WF-11",
        },
    ).json()
    assert f1["status"] == "RETRYING"
    assert f1["backoff_seconds"] == 60
    assert f1["dead_lettered"] is False

    # Not yet due -> retry-queue empty
    assert (
        client.get(
            f"/api/internal/n8n/retry-queue?organization_id={ctx['org_id']}",
            headers=sh,
        ).json()
        == []
    )

    # Make due -> appears in retry-queue
    row = db_session.get(AutomationEvent, UUID(ev_id))
    row.next_retry_at = utcnow() - timedelta(seconds=5)
    db_session.commit()
    due = client.get(
        f"/api/internal/n8n/retry-queue?organization_id={ctx['org_id']}&claim=true",
        headers=sh,
    ).json()
    assert len(due) == 1
    assert due[0]["id"] == ev_id

    # Attempt 2 fails -> reaches max_attempts=2 -> DEAD_LETTER
    f2 = client.post(
        f"/api/internal/n8n/retry-queue/{ev_id}/result",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "succeeded": False,
            "error_code": "UPSTREAM_503",
            "error_message": "Service unavailable",
            "workflow_name": "WF-11",
        },
    ).json()
    assert f2["status"] == "DEAD_LETTER"
    assert f2["dead_lettered"] is True

    # Attempt history has 2 records & scrubbed secret
    attempts = client.get(
        f"/api/automations/events/{ev_id}/attempts", headers=ctx["headers"]
    ).json()
    assert len(attempts) == 2
    assert "secret-token-xyz" not in attempts[0]["error_message"]
    assert "[REDACTED]" in attempts[0]["error_message"]

    # Dead-letter listing & manual requeue
    dl = client.get("/api/automations/dead-letter", headers=ctx["headers"]).json()
    assert len(dl) == 1
    rq = client.post(f"/api/automations/dead-letter/{ev_id}/requeue", headers=ctx["headers"])
    assert rq.status_code == 200
    assert rq.json()["status"] == "PENDING"
    assert rq.json()["retry_count"] == 0


def test_error_reporting_sanitization_and_dedup(
    client: TestClient, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "err@acme.io", "Err Org", "Err Proj")
    other = _create_org_and_project(client, "err-b@acme.io", "Err B", "Err PB")
    sh = n8n_env["service_headers"]

    err_payload = {
        "organization_id": ctx["org_id"],
        "project_id": ctx["project_id"],
        "workflow_name": "WF-07",
        "node_name": "Jira HTTP Request",
        "execution_id": "exec-err-1",
        "error_code": "JIRA_401",
        "severity": "ERROR",
        "message": "Auth failed using https://user:superpass@jira.acme.com/api?token=abc123",
        "context": {"access_token": "tok-should-redact", "endpoint": "/issues"},
        "dedup_key": "err:wf07:jira401",
    }
    e1 = client.post("/api/internal/n8n/errors", headers=sh, json=err_payload)
    assert e1.status_code == 201, e1.text
    d1 = e1.json()
    assert d1["occurrence_count"] == 1
    assert "superpass" not in d1["sanitized_message"]
    assert "abc123" not in d1["sanitized_message"]
    assert d1["context_json"]["access_token"] == "[REDACTED]"

    # Duplicate dedup_key increments occurrence_count
    e2 = client.post("/api/internal/n8n/errors", headers=sh, json=err_payload)
    assert e2.status_code == 201
    assert e2.json()["occurrence_count"] == 2

    # Tenant isolation on error listing & resolution
    assert client.get("/api/automations/errors", headers=other["headers"]).json() == []
    assert (
        client.post(
            f"/api/automations/errors/{d1['id']}/resolve", headers=other["headers"]
        ).status_code
        == 404
    )
    resolved = client.post(
        f"/api/automations/errors/{d1['id']}/resolve", headers=ctx["headers"]
    )
    assert resolved.status_code == 200
    assert resolved.json()["is_resolved"] is True


def test_document_retrieval_and_extraction_result_submission(
    client: TestClient, db_session: Session, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "doc@acme.io", "Doc Org", "Doc Proj")
    other = _create_org_and_project(client, "doc-b@acme.io", "Doc B", "Doc PB")
    sh = n8n_env["service_headers"]

    # Create an APPROVED requirement to prove extraction never alters it
    req = ProjectRequirement(
        organization_id=UUID(ctx["org_id"]),
        project_id=UUID(ctx["project_id"]),
        requirement_code="REQ-100",
        title="Existing Approved Req",
        description="Must remain unchanged",
        current_status="VERIFIED",
        approval_status="APPROVED",
    )
    db_session.add(req)
    db_session.commit()

    # Upload a text document
    up = client.post(
        f"/api/projects/{ctx['project_id']}/documents/upload",
        headers=ctx["headers"],
        files={"file": ("sow_v1.txt", b"Statement of Work: Deliver OAuth2 SSO login.", "text/plain")},
    )
    assert up.status_code == 201, up.text
    doc_id = up.json()["document"]["id"]

    # Metadata omits filesystem paths and tenant check enforced
    meta = client.get(
        f"/api/internal/n8n/documents/{doc_id}?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert meta.status_code == 200
    assert meta.json()["content_available"] is True
    assert "storage_path" not in meta.json()
    assert (
        client.get(
            f"/api/internal/n8n/documents/{doc_id}?organization_id={other['org_id']}",
            headers=sh,
        ).status_code
        == 403
    )

    # Retrieve content bytes safely
    content = client.get(
        f"/api/internal/n8n/documents/{doc_id}/content?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert content.status_code == 200
    assert b"OAuth2 SSO login" in content.content
    assert content.headers.get("x-content-type-options") == "nosniff"

    # Disabling document_extraction_enabled blocks metadata, content, and extraction submission
    client.put(
        f"/api/automations/projects/{ctx['project_id']}/settings",
        headers=ctx["headers"],
        json={"document_extraction_enabled": False},
    )
    assert (
        client.get(
            f"/api/internal/n8n/documents/{doc_id}?organization_id={ctx['org_id']}",
            headers=sh,
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/internal/n8n/documents/{doc_id}/content?organization_id={ctx['org_id']}",
            headers=sh,
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/internal/n8n/documents/{doc_id}/extraction-results",
            headers=sh,
            json={"organization_id": ctx["org_id"], "status": "COMPLETED"},
        ).status_code
        == 403
    )

    # Re-enable extraction before submitting results
    client.put(
        f"/api/automations/projects/{ctx['project_id']}/settings",
        headers=ctx["headers"],
        json={"document_extraction_enabled": True},
    )

    # Submit extraction results (idempotent)
    ext_body = {
        "organization_id": ctx["org_id"],
        "status": "COMPLETED",
        "document_type": "SOW",
        "classification_confidence": 0.94,
        "extracted_text": "Deliver OAuth2 SSO login and audit trail.",
        "page_count": 1,
        "chunks": [
            {"chunk_index": 0, "content": "Deliver OAuth2 SSO login.", "page_number": 1},
            {"chunk_index": 1, "content": "Provide immutable audit trail.", "page_number": 1},
        ],
        "requirement_suggestions": [
            {
                "suggested_title": "OAuth2 SSO Login",
                "requirement_type": "FUNCTIONAL",
                "confidence_score": 0.9,
            }
        ],
        "idempotency_key": "extract:doc1:v1",
        "source_workflow": "WF-05",
    }
    ex1 = client.post(
        f"/api/internal/n8n/documents/{doc_id}/extraction-results",
        headers=sh,
        json=ext_body,
    )
    assert ex1.status_code == 200, ex1.text
    assert ex1.json()["chunks_stored"] == 2
    assert ex1.json()["suggestions_created"] == 1
    assert ex1.json()["duplicate"] is False

    ex2 = client.post(
        f"/api/internal/n8n/documents/{doc_id}/extraction-results",
        headers=sh,
        json=ext_body,
    )
    assert ex2.status_code == 200
    assert ex2.json()["duplicate"] is True

    # Approved requirement untouched
    db_session.refresh(req)
    assert req.approval_status == "APPROVED"
    assert req.title == "Existing Approved Req"


def test_github_and_jira_ingestion_reports_deadlines_scope_and_risks(
    client: TestClient, db_session: Session, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "ops@acme.io", "Ops Org", "Ops Proj")
    sh = n8n_env["service_headers"]
    org_id = UUID(ctx["org_id"])
    proj_id = UUID(ctx["project_id"])

    # Update project target date to soon for deadline monitoring
    soon = (date.today() + timedelta(days=3)).isoformat()
    client.patch(
        f"/api/projects/{ctx['project_id']}",
        headers=ctx["headers"],
        json={"target_date": soon, "status": "ACTIVE"},
    )

    # Create Jira connection + mapping (verify tokens NEVER returned)
    conn = JiraConnection(
        organization_id=org_id,
        cloud_id="cloud-123",
        site_url="https://acme.atlassian.net",
        site_name="Acme Jira",
        access_token_enc=encrypt_secret("secret-jira-oauth-token"),
        status="ACTIVE",
    )
    db_session.add(conn)
    db_session.flush()
    mapping = JiraProjectMapping(
        organization_id=org_id,
        project_id=proj_id,
        jira_connection_id=conn.id,
        jira_project_key="OPS",
        jira_project_name="Operations",
        sync_enabled=True,
    )
    db_session.add(mapping)
    db_session.commit()

    # Fetch Jira mappings (no token leaked)
    maps = client.get(
        f"/api/internal/n8n/projects/{ctx['project_id']}/jira/mappings?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert maps.status_code == 200
    assert len(maps.json()) == 1
    assert "secret-jira-oauth-token" not in maps.text
    assert "access_token" not in maps.text

    # Ingest Jira sync results
    due_soon = (date.today() + timedelta(days=2)).isoformat()
    jsync = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/jira/sync-results",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "mapping_id": str(mapping.id),
            "status": "SUCCESS",
            "issues": [
                {
                    "external_issue_id": "10001",
                    "issue_key": "OPS-1",
                    "summary": "Finish API hardening",
                    "status": "In Progress",
                    "status_category": "indeterminate",
                    "due_date": due_soon,
                }
            ],
            "source_workflow": "WF-07",
        },
    )
    assert jsync.status_code == 200, jsync.text
    assert jsync.json()["issues_upserted"] == 1
    assert jsync.json()["tasks_synced"] == 1
    assert db_session.query(ProjectTask).filter_by(external_key="OPS-1").count() == 1

    # Ingest GitHub activity twice -> events deduplicated
    gh_payload = {
        "organization_id": ctx["org_id"],
        "pull_requests": [
            {
                "repository_name": "acme/ops",
                "external_pr_number": 42,
                "title": "Add rate limiter",
                "status": "OPEN",
            }
        ],
        "events": [
            {
                "event_type": "COMMIT",
                "external_id": "sha-abc123",
                "title": "Implement token bucket",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
            }
        ],
        "source_workflow": "WF-06",
    }
    gh1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/github/activity",
        headers=sh,
        json=gh_payload,
    ).json()
    assert gh1["pull_requests_upserted"] == 1
    assert gh1["events_inserted"] == 1
    gh2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/github/activity",
        headers=sh,
        json=gh_payload,
    ).json()
    assert gh2["events_inserted"] == 0
    assert gh2["events_skipped_duplicate"] == 1

    # Deadline monitoring picks up upcoming project & task
    deadlines = client.get(
        f"/api/internal/n8n/deadlines?organization_id={ctx['org_id']}", headers=sh
    )
    assert deadlines.status_code == 200
    assert len(deadlines.json()) == 1
    assert len(deadlines.json()[0]["upcoming_tasks"]) == 1

    # Scope-change review request (idempotent)
    sc_body = {
        "organization_id": ctx["org_id"],
        "title": "Unplanned Analytics Module",
        "severity": "HIGH",
        "create_approval_request": True,
        "idempotency_key": "sc-rev-1",
        "source_workflow": "WF-01",
    }
    sc1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/scope-changes/review-request",
        headers=sh,
        json=sc_body,
    ).json()
    assert sc1["created"] is True and sc1["approval_id"] is not None
    sc2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/scope-changes/review-request",
        headers=sh,
        json=sc_body,
    ).json()
    assert sc2["duplicate"] is True

    # Risk assessment & escalation history
    risk_res = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/assessments",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "overall_risk_score": 82.5,
            "risk_level": "HIGH",
            "factor_breakdown": {"scope": 80, "schedule": 85},
            "risks": [
                {
                    "risk_type": "SCHEDULE_SLIP",
                    "severity": "HIGH",
                    "risk_score": 85,
                    "title": "Tight deadline risk",
                    "is_blocker": True,
                }
            ],
            "source_workflow": "WF-02",
        },
    )
    assert risk_res.status_code == 201
    assert risk_res.json()["should_escalate"] is True

    esc = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/escalations",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "severity": "HIGH",
            "risk_score": 82.5,
            "escalation_level": 2,
            "channel": "SLACK",
            "reason": "Exceeded project threshold",
            "idempotency_key": "esc-1",
        },
    )
    assert esc.status_code == 201
    esc_id = esc.json()["id"]
    ack = client.post(
        f"/api/automations/risk-escalations/{esc_id}/acknowledge", headers=ctx["headers"]
    )
    assert ack.status_code == 200 and ack.json()["status"] == "ACKNOWLEDGED"

    # Reporting data & idempotent report storage with local artifact
    rdata = client.get(
        f"/api/internal/n8n/projects/{ctx['project_id']}/reporting-data?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert rdata.status_code == 200
    assert rdata.json()["metrics"]["pull_requests_synced"] == 1
    assert rdata.json()["metrics"]["jira_issues_synced"] == 1

    rep_body = {
        "organization_id": ctx["org_id"],
        "report_type": "PROJECT_HEALTH",
        "title": "Weekly Executive Health",
        "summary_json": rdata.json()["metrics"],
        "source_references": rdata.json()["source_references"],
        "content_format": "MARKDOWN",
        "artifact_text": "# Weekly Executive Health\n\nAll metrics sourced from DB.",
        "idempotency_key": "rep-wk-1",
        "source_workflow": "WF-08",
    }
    rp1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/reports",
        headers=sh,
        json=rep_body,
    )
    assert rp1.status_code == 201, rp1.text
    assert rp1.json()["has_stored_artifact"] is True
    assert rp1.json()["duplicate"] is False

    rp2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/reports",
        headers=sh,
        json=rep_body,
    )
    assert rp2.status_code == 201
    assert rp2.json()["duplicate"] is True
    assert rp2.json()["report_id"] == rp1.json()["report_id"]


def test_p0_cross_tenant_collisions_fk_validation_and_callback_governance(
    client: TestClient, db_session: Session, n8n_env, monkeypatch
) -> None:
    org_a = _create_org_and_project(client, "p0-a@acme.io", "P0 Org A", "P0 Proj A")
    org_b = _create_org_and_project(client, "p0-b@acme.io", "P0 Org B", "P0 Proj B")
    sh = n8n_env["service_headers"]
    ch = n8n_env["callback_headers"]

    # 1. Cross-tenant dedup_key in automation_error_logs MUST NOT collide or leak
    e_a = client.post(
        "/api/internal/n8n/errors",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "workflow_name": "WF-07",
            "message": "Tenant A secret error",
            "dedup_key": "shared-dedup-key",
        },
    ).json()
    e_b = client.post(
        "/api/internal/n8n/errors",
        headers=sh,
        json={
            "organization_id": org_b["org_id"],
            "workflow_name": "WF-07",
            "message": "Tenant B separate error",
            "dedup_key": "shared-dedup-key",
        },
    ).json()
    assert e_a["id"] != e_b["id"]
    assert e_b["organization_id"] == org_b["org_id"]
    assert e_b["occurrence_count"] == 1
    assert "Tenant A" not in e_b["sanitized_message"]

    # 2. Cross-tenant idempotency_key in notification_deliveries MUST NOT leak
    d_a = client.post(
        "/api/internal/n8n/notifications/deliveries/reserve",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "user_id": org_a["user_id"],
            "channel": "IN_APP",
            "event_type": "HIGH_RISK_DETECTED",
            "idempotency_key": "shared-notif-key",
        },
    ).json()
    d_b = client.post(
        "/api/internal/n8n/notifications/deliveries/reserve",
        headers=sh,
        json={
            "organization_id": org_b["org_id"],
            "user_id": org_b["user_id"],
            "channel": "IN_APP",
            "event_type": "HIGH_RISK_DETECTED",
            "idempotency_key": "shared-notif-key",
        },
    ).json()
    assert d_a["reserved"] is True and d_b["reserved"] is True
    assert d_a["delivery_id"] != d_b["delivery_id"]

    # 3. Validate automation_event_id ownership in error reporting & risk escalation
    ev_a = client.post(
        "/api/internal/n8n/events/reserve",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "event_type": "HIGH_RISK_DETECTED",
            "idempotency_key": "ev-owner-check-a",
        },
    ).json()
    assert (
        client.post(
            "/api/internal/n8n/errors",
            headers=sh,
            json={
                "organization_id": org_b["org_id"],
                "automation_event_id": ev_a["event_id"],
                "workflow_name": "WF-02",
                "message": "cross tenant event ref",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/internal/n8n/projects/{org_b['project_id']}/risks/escalations",
            headers=sh,
            json={
                "organization_id": org_b["org_id"],
                "automation_event_id": ev_a["event_id"],
                "severity": "HIGH",
                "reason": "cross tenant event ref",
            },
        ).status_code
        == 403
    )

    # 4. Validate requirement_id / change_request_id ownership in approval creation & scope review
    req_a = ProjectRequirement(
        organization_id=UUID(org_a["org_id"]),
        project_id=UUID(org_a["project_id"]),
        requirement_code="REQ-A1",
        title="Tenant A Req",
        current_status="DRAFT",
        approval_status="PENDING",
    )
    db_session.add(req_a)
    db_session.commit()
    assert (
        client.post(
            f"/api/internal/n8n/projects/{org_b['project_id']}/approvals",
            headers=sh,
            json={
                "organization_id": org_b["org_id"],
                "approval_type": "REQUIREMENT",
                "title": "Hijacked req approval",
                "requirement_id": str(req_a.id),
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/internal/n8n/projects/{org_b['project_id']}/scope-changes/review-request",
            headers=sh,
            json={
                "organization_id": org_b["org_id"],
                "title": "Hijacked scope req",
                "affected_requirement_ids": [str(req_a.id)],
            },
        ).status_code
        == 403
    )

    # 5. Callback governance: invalid APPROVAL_DECISION status, overwrite protection, payload_hash mismatch, legacy header gated
    assert (
        client.post(
            "/api/webhooks/n8n/callback",
            headers={"X-DeliveryGuard-Secret": CALLBACK_SECRET},
            json={
                "delivery_id": "legacy-hdr-1",
                "organization_id": org_a["org_id"],
                "callback_type": "WORKFLOW_RESULT",
                "status": "COMPLETED",
            },
        ).status_code
        == 401
    )

    cr = client.post(
        f"/api/projects/{org_a['project_id']}/change-requests",
        headers=org_a["headers"],
        json={"title": "Gov CR", "submit_immediately": True},
    ).json()
    app_id = client.get(
        f"/api/approvals?project_id={org_a['project_id']}", headers=org_a["headers"]
    ).json()[0]["id"]

    # Arbitrary status rejected with 422
    assert (
        client.post(
            "/api/webhooks/n8n/callback",
            headers=ch,
            json={
                "delivery_id": "cb-bad-status",
                "organization_id": org_a["org_id"],
                "callback_type": "APPROVAL_DECISION",
                "entity_id": app_id,
                "status": "AUTO_MERGED",
            },
        ).status_code
        == 422
    )

    ok_body = {
        "delivery_id": "cb-gov-1",
        "organization_id": org_a["org_id"],
        "project_id": org_a["project_id"],
        "callback_type": "APPROVAL_DECISION",
        "entity_id": app_id,
        "status": "APPROVED",
        "notes": "First decision",
    }
    assert client.post("/api/webhooks/n8n/callback", headers=ch, json=ok_body).status_code == 200

    # Same delivery_id with DIFFERENT payload -> 409 Conflict
    tampered = {**ok_body, "notes": "Tampered notes"}
    assert (
        client.post("/api/webhooks/n8n/callback", headers=ch, json=tampered).status_code == 409
    )

    # New delivery_id trying to overwrite already-decided approval -> 409 Conflict
    overwrite = {**ok_body, "delivery_id": "cb-gov-2", "status": "REJECTED"}
    assert (
        client.post("/api/webhooks/n8n/callback", headers=ch, json=overwrite).status_code == 409
    )


def test_p1_p2_p3_idempotency_pdf_settings_callbacks_and_new_endpoints(
    client: TestClient, db_session: Session, n8n_env
) -> None:
    ctx = _create_org_and_project(client, "p123@acme.io", "Full Org", "Full Proj")
    sh = n8n_env["service_headers"]
    ch = n8n_env["callback_headers"]

    # P1: Risk assessment persistent idempotency + duplicate indicator
    ra_body = {
        "organization_id": ctx["org_id"],
        "overall_risk_score": 80,
        "risk_level": "HIGH",
        "risks": [{"risk_type": "SCOPE", "title": "Scope risk 1", "severity": "HIGH"}],
        "idempotency_key": "risk-assess-1",
    }
    r1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/assessments",
        headers=sh,
        json=ra_body,
    ).json()
    r2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/assessments",
        headers=sh,
        json=ra_body,
    ).json()
    assert r1["duplicate"] is False and r2["duplicate"] is True
    assert r1["risk_history_id"] == r2["risk_history_id"]
    assert r2["created_risk_count"] == 0

    # P1: Scope-change idempotency with create_approval_request=False
    sc_body = {
        "organization_id": ctx["org_id"],
        "title": "No approval scope finding",
        "create_approval_request": False,
        "idempotency_key": "sc-no-app-1",
    }
    sc1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/scope-changes/review-request",
        headers=sh,
        json=sc_body,
    ).json()
    sc2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/scope-changes/review-request",
        headers=sh,
        json=sc_body,
    ).json()
    assert sc1["created"] is True and sc2["duplicate"] is True
    assert sc1["scope_change_id"] == sc2["scope_change_id"]

    # P1/P2: Approval & Activity & Escalation duplicate flags
    ap_body = {
        "organization_id": ctx["org_id"],
        "title": "Review Action",
        "idempotency_key": "ap-idem-1",
    }
    ap1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/approvals",
        headers=sh,
        json=ap_body,
    ).json()
    ap2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/approvals",
        headers=sh,
        json=ap_body,
    ).json()
    assert ap1["duplicate"] is False and ap2["duplicate"] is True
    assert ap1["id"] == ap2["id"]

    esc_body = {
        "organization_id": ctx["org_id"],
        "severity": "HIGH",
        "reason": "Escalated once",
        "idempotency_key": "esc-idem-1",
    }
    es1 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/escalations",
        headers=sh,
        json=esc_body,
    ).json()
    es2 = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/risks/escalations",
        headers=sh,
        json=esc_body,
    ).json()
    assert es1["duplicate"] is False and es2["duplicate"] is True

    # P2: RISK_ESCALATION callback handler updates status
    cb_esc = client.post(
        "/api/webhooks/n8n/callback",
        headers=ch,
        json={
            "delivery_id": "cb-esc-1",
            "organization_id": ctx["org_id"],
            "callback_type": "RISK_ESCALATION",
            "entity_id": es1["id"],
            "status": "ACKNOWLEDGED",
        },
    )
    assert cb_esc.status_code == 200
    assert (
        client.get(
            f"/api/automations/projects/{ctx['project_id']}/risk-escalations",
            headers=ctx["headers"],
        ).json()[0]["status"]
        == "ACKNOWLEDGED"
    )

    # P1: Terminal-state protection on complete_event & record_retry_result & retry_event
    ev = client.post(
        "/api/internal/n8n/events/reserve",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "event_type": "BLOCKER_CREATED",
            "idempotency_key": "term-ev-1",
            "max_attempts": 1,
        },
    ).json()
    ev_id = ev["event_id"]
    client.post(
        f"/api/internal/n8n/events/{ev_id}/complete",
        headers=sh,
        json={"organization_id": ctx["org_id"], "status": "DELIVERED"},
    )
    # Replay complete_event does NOT create duplicate attempt
    client.post(
        f"/api/internal/n8n/events/{ev_id}/complete",
        headers=sh,
        json={"organization_id": ctx["org_id"], "status": "DELIVERED"},
    )
    attempts = client.get(
        f"/api/internal/n8n/events/{ev_id}/attempts?organization_id={ctx['org_id']}",
        headers=sh,
    ).json()
    assert len(attempts) == 1
    # retry-queue result on terminal DELIVERED -> 409
    assert (
        client.post(
            f"/api/internal/n8n/retry-queue/{ev_id}/result",
            headers=sh,
            json={"organization_id": ctx["org_id"], "succeeded": False, "error_message": "nope"},
        ).status_code
        == 409
    )
    # user-facing retry on DELIVERED -> 409
    assert (
        client.post(
            f"/api/automations/events/{ev_id}/retry", headers=ctx["headers"]
        ).status_code
        == 409
    )

    # P2: Genuine PDF report generation & artifact download
    pdf_rep = client.post(
        f"/api/internal/n8n/projects/{ctx['project_id']}/reports",
        headers=sh,
        json={
            "organization_id": ctx["org_id"],
            "report_type": "PROJECT_HEALTH",
            "title": "Real PDF Report",
            "summary_json": {"open_risks": 1},
            "content_format": "PDF",
            "artifact_text": "Narrative summary with token=secret123",
            "idempotency_key": "rep-pdf-1",
        },
    )
    assert pdf_rep.status_code == 201, pdf_rep.text
    rep_id = pdf_rep.json()["report_id"]
    art = client.get(
        f"/api/internal/n8n/reports/{rep_id}/artifact?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert art.status_code == 200
    assert art.headers["content-type"] == "application/pdf"
    assert art.content.startswith(b"%PDF")
    assert art.headers.get("x-content-type-options") == "nosniff"

    # P3: New service-to-service endpoints
    assert (
        client.get(
            f"/api/internal/n8n/projects/{ctx['project_id']}/github/mappings?organization_id={ctx['org_id']}",
            headers=sh,
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/internal/n8n/documents/pending?organization_id={ctx['org_id']}",
            headers=sh,
        ).status_code
        == 200
    )
    reqs_ep = client.get(
        f"/api/internal/n8n/projects/{ctx['project_id']}/requirements?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert reqs_ep.status_code == 200 and "requirements" in reqs_ep.json()
    prefs_ep = client.get(
        f"/api/internal/n8n/notifications/preferences/{ctx['user_id']}?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert prefs_ep.status_code == 200 and prefs_ep.json()["in_app_enabled"] is True

    # P3: DEADLINE_APPROACHING emitter
    soon = (date.today() + timedelta(days=2)).isoformat()
    client.patch(
        f"/api/projects/{ctx['project_id']}",
        headers=ctx["headers"],
        json={"target_date": soon, "status": "ACTIVE"},
    )
    dl_emit = client.post(
        f"/api/internal/n8n/deadlines/emit-events?organization_id={ctx['org_id']}",
        headers=sh,
    )
    assert dl_emit.status_code == 200 and dl_emit.json()["events_count"] == 1

    # P2: Project automation settings enforcement on github/jira/reporting/deadlines
    client.put(
        f"/api/automations/projects/{ctx['project_id']}/settings",
        headers=ctx["headers"],
        json={
            "github_sync_enabled": False,
            "jira_sync_enabled": False,
            "reporting_enabled": False,
            "deadline_monitoring_enabled": False,
        },
    )
    assert (
        client.post(
            f"/api/internal/n8n/projects/{ctx['project_id']}/github/activity",
            headers=sh,
            json={"organization_id": ctx["org_id"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/internal/n8n/projects/{ctx['project_id']}/jira/sync-results",
            headers=sh,
            json={"organization_id": ctx["org_id"]},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/internal/n8n/projects/{ctx['project_id']}/reports",
            headers=sh,
            json={"organization_id": ctx["org_id"], "title": "Blocked Report"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            f"/api/internal/n8n/projects/{ctx['project_id']}/deadlines?organization_id={ctx['org_id']}",
            headers=sh,
        ).status_code
        == 403
    )


def test_organizations_projects_retry_claim_dispatch_report_notifications_and_error_query(
    client: TestClient, db_session: Session, n8n_env, monkeypatch
) -> None:
    import httpx

    org_a = _create_org_and_project(client, "fin-a@acme.io", "Fin Org A", "Fin Alpha")
    org_b = _create_org_and_project(client, "fin-b@acme.io", "Fin Org B", "Fin Beta")
    sh = n8n_env["service_headers"]

    # 1. Organization resolution (multi-org safe, no global org assumption)
    orgs_resp = client.get(
        "/api/internal/n8n/organizations?with_active_projects_only=true", headers=sh
    )
    assert orgs_resp.status_code == 200
    org_ids = {o["organization_id"] for o in orgs_resp.json()}
    assert org_a["org_id"] in org_ids and org_b["org_id"] in org_ids

    # 2. Project listing strictly tenant-isolated
    projs_a = client.get(
        f"/api/internal/n8n/projects?organization_id={org_a['org_id']}", headers=sh
    )
    assert projs_a.status_code == 200
    assert len(projs_a.json()) == 1
    assert projs_a.json()[0]["project_id"] == org_a["project_id"]
    assert projs_a.json()[0]["automations_enabled"] is True

    # Completed project excluded unless include_completed=true
    client.patch(
        f"/api/projects/{org_a['project_id']}",
        headers=org_a["headers"],
        json={"status": "COMPLETED"},
    )
    assert (
        client.get(
            f"/api/internal/n8n/projects?organization_id={org_a['org_id']}", headers=sh
        ).json()
        == []
    )
    assert (
        len(
            client.get(
                f"/api/internal/n8n/projects?organization_id={org_a['org_id']}&include_completed=true",
                headers=sh,
            ).json()
        )
        == 1
    )
    client.patch(
        f"/api/projects/{org_a['project_id']}",
        headers=org_a["headers"],
        json={"status": "ACTIVE"},
    )

    # 3. Retry queue claim (generates attempt_id), result updating that exact attempt, and re-dispatch
    sent: list[str] = []
    mock_code = {"val": 500}

    class _FakeResp:
        def __init__(self, code: int) -> None:
            self.status_code = code
            self.text = "ok" if code < 300 else "err"

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url: str, *, content: bytes, headers: dict[str, str]):
            sent.append(url)
            return _FakeResp(mock_code["val"])

    monkeypatch.setattr(httpx, "Client", _FakeClient)

    # Register outbound webhook for Org A
    cfg = client.post(
        "/api/automations/configs",
        headers=org_a["headers"],
        json={
            "name": "Retry Hook",
            "trigger_event_type": "CHANGE_REQUEST_SUBMITTED",
            "webhook_url": "https://n8n.example.test/webhook/retry",
            "max_retries": 3,
            "enabled": True,
        },
    ).json()
    assert cfg["id"]

    # Reserve event -> fail once -> RETRYING -> due -> claim with attempt_id
    ev = client.post(
        "/api/internal/n8n/events/reserve",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "project_id": org_a["project_id"],
            "event_type": "CHANGE_REQUEST_SUBMITTED",
            "idempotency_key": "retry-disp-1",
            "max_attempts": 3,
        },
    ).json()
    ev_id = ev["event_id"]

    client.post(
        f"/api/internal/n8n/retry-queue/{ev_id}/result",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "succeeded": False,
            "error_code": "UPSTREAM_500",
            "error_message": "Temporary failure",
        },
    )
    ev_row = db_session.get(AutomationEvent, UUID(ev_id))
    ev_row.next_retry_at = utcnow() - timedelta(seconds=10)
    db_session.commit()

    claimed = client.post(
        "/api/internal/n8n/retry-queue/claim",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "limit": 10,
            "workflow_name": "SWF-03",
            "execution_id": "exec-claim-1",
        },
    )
    assert claimed.status_code == 200
    assert len(claimed.json()) == 1
    attempt_id = claimed.json()[0]["attempt_id"]
    assert claimed.json()[0]["attempt_number"] == 2

    # Second concurrent claim returns empty (no duplicate claim)
    assert (
        client.post(
            "/api/internal/n8n/retry-queue/claim",
            headers=sh,
            json={"organization_id": org_a["org_id"], "limit": 10},
        ).json()
        == []
    )

    # Dispatch while webhook fails (500) -> updates SAME attempt_id to FAILED with backoff
    d_fail = client.post(
        f"/api/internal/n8n/retry-queue/{ev_id}/dispatch",
        headers=sh,
        json={"organization_id": org_a["org_id"], "attempt_id": attempt_id},
    )
    assert d_fail.status_code == 200
    assert d_fail.json()["status"] == "RETRYING"
    assert d_fail.json()["handler"] == "outbound_webhook"
    assert d_fail.json()["attempt_id"] == attempt_id
    assert d_fail.json()["backoff_seconds"] is not None

    # Cross-tenant dispatch rejected
    assert (
        client.post(
            f"/api/internal/n8n/retry-queue/{ev_id}/dispatch",
            headers=sh,
            json={"organization_id": org_b["org_id"]},
        ).status_code
        == 404
    )

    # Recover webhook -> dispatch succeeds -> DELIVERED -> further dispatch returns 409
    mock_code["val"] = 200
    d_ok = client.post(
        f"/api/internal/n8n/retry-queue/{ev_id}/dispatch",
        headers=sh,
        json={"organization_id": org_a["org_id"]},
    )
    assert d_ok.status_code == 200
    assert d_ok.json()["status"] == "DELIVERED"
    assert len(sent) == 2

    assert (
        client.post(
            f"/api/internal/n8n/retry-queue/{ev_id}/dispatch",
            headers=sh,
            json={"organization_id": org_a["org_id"]},
        ).status_code
        == 409
    )

    # 4. Report stakeholder lookup & idempotent report notification (WF-10)
    stakeholders = client.get(
        f"/api/internal/n8n/projects/{org_a['project_id']}/stakeholders?organization_id={org_a['org_id']}&channel=EMAIL",
        headers=sh,
    )
    assert stakeholders.status_code == 200
    assert len(stakeholders.json()) == 1
    assert stakeholders.json()[0]["user_id"] == org_a["user_id"]
    assert stakeholders.json()[0]["authorized_for_channel"] is True
    assert org_b["auth"]["user"]["email"] not in stakeholders.text

    rep = client.post(
        f"/api/internal/n8n/projects/{org_a['project_id']}/reports",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "report_type": "PROJECT_HEALTH",
            "title": "WF-10 Report",
            "idempotency_key": "wf10-rep-1",
        },
    ).json()

    n1 = client.post(
        f"/api/internal/n8n/projects/{org_a['project_id']}/reports/{rep['report_id']}/notify",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "channels": ["IN_APP", "EMAIL"],
            "severity": "INFO",
            "source_workflow": "WF-10",
        },
    )
    assert n1.status_code == 200, n1.text
    assert n1.json()["in_app_created"] == 1
    assert n1.json()["deliveries_reserved"] == 1
    assert n1.json()["duplicates"] == 0

    # Replay -> duplicates only, no double notifications
    n2 = client.post(
        f"/api/internal/n8n/projects/{org_a['project_id']}/reports/{rep['report_id']}/notify",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "channels": ["IN_APP", "EMAIL"],
            "severity": "INFO",
            "source_workflow": "WF-10",
        },
    )
    assert n2.status_code == 200
    assert n2.json()["in_app_created"] == 0
    assert n2.json()["deliveries_reserved"] == 0
    assert n2.json()["duplicates"] == 2

    # Cross-tenant report notify rejected
    assert (
        client.post(
            f"/api/internal/n8n/projects/{org_b['project_id']}/reports/{rep['report_id']}/notify",
            headers=sh,
            json={"organization_id": org_b["org_id"], "channels": ["IN_APP"]},
        ).status_code
        == 404
    )

    # 5. Error reporting & service query (WF-12) without SMTP/Slack/Teams
    err = client.post(
        "/api/internal/n8n/errors",
        headers=sh,
        json={
            "organization_id": org_a["org_id"],
            "project_id": org_a["project_id"],
            "workflow_name": "WF-12",
            "error_code": "NODE_TIMEOUT",
            "severity": "CRITICAL",
            "message": "Timed out with api_key=topsecret",
            "dedup_key": "wf12-timeout-1",
        },
    )
    assert err.status_code == 201
    errs_a = client.get(
        f"/api/internal/n8n/errors?organization_id={org_a['org_id']}&severity=CRITICAL",
        headers=sh,
    )
    assert errs_a.status_code == 200 and len(errs_a.json()) == 1
    assert "topsecret" not in errs_a.text
    errs_b = client.get(
        f"/api/internal/n8n/errors?organization_id={org_b['org_id']}",
        headers=sh,
    )
    assert errs_b.status_code == 200 and errs_b.json() == []


