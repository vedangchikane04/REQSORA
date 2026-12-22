import hashlib
import hmac
import json
from typing import Any

import httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.automation_service import AutomationService
from tests.conftest import register_and_auth


class _MockResponse:
    def __init__(self, status_code: int, text: str = "ok") -> None:
        self.status_code = status_code
        self.text = text


def test_change_requests_ai_impact_and_human_approval_rbac(client: TestClient) -> None:
    owner = register_and_auth(client, email="cr-owner@acme.io", organization_name="CR Org")
    member = register_and_auth(client, email="cr-member@acme.io", organization_name="Member Org")
    org_id = owner["organizations"][0]["organization_id"]
    owner_headers = {"Authorization": f"Bearer {owner['access_token']}", "X-Organization-ID": org_id}

    client.post(
        f"/api/organizations/{org_id}/members",
        headers=owner_headers,
        json={"email": "cr-member@acme.io", "role": "MEMBER"},
    )
    member_headers = {"Authorization": f"Bearer {member['access_token']}", "X-Organization-ID": org_id}

    proj = client.post("/api/projects", headers=owner_headers, json={"name": "CR Portal"}).json()

    # Member creates CR & submits immediately
    cr_resp = client.post(
        f"/api/projects/{proj['id']}/change-requests",
        headers=member_headers,
        json={
            "title": "Add Multi-Currency Billing",
            "description": "Client requested EUR & GBP invoicing support",
            "source_type": "CLIENT",
            "scope_impact": "Extends billing module +3 stories",
            "schedule_impact": "+1 week",
            "cost_impact": "$4,500",
            "submit_immediately": True,
        },
    )
    assert cr_resp.status_code == 201, cr_resp.text
    cr = cr_resp.json()
    assert cr["status"] == "SUBMITTED"

    # Advisory AI impact analysis
    impact = client.post(f"/api/change-requests/{cr['id']}/ai-impact", headers=owner_headers)
    assert impact.status_code == 200
    assert impact.json()["ai_impact_analysis"] is not None
    assert impact.json()["status"] == "SUBMITTED"  # AI never approves

    # MEMBER cannot decide CR
    forbidden = client.post(
        f"/api/change-requests/{cr['id']}/decide",
        headers=member_headers,
        json={"decision": "APPROVED"},
    )
    assert forbidden.status_code == 403

    # OWNER approves CR -> approval record syncs to APPROVED
    decided = client.post(
        f"/api/change-requests/{cr['id']}/decide",
        headers=owner_headers,
        json={"decision": "APPROVED", "decision_notes": "Approved with SOW addendum"},
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "APPROVED"

    approvals = client.get(f"/api/approvals?project_id={proj['id']}", headers=owner_headers).json()
    assert len(approvals) == 1
    assert approvals[0]["status"] == "APPROVED"


def test_n8n_automation_outbox_delivery_retry_and_inbound_callback(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    monkeypatch.setenv("N8N_CALLBACK_SECRET", "n8n-inbound-secret-999")
    get_settings.cache_clear()

    sent_requests: list[dict[str, Any]] = []
    mock_status = {"code": 200}

    class FakeHttpxClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url: str, *, content: bytes, headers: dict[str, str]):
            sent_requests.append({"url": url, "content": content, "headers": headers})
            return _MockResponse(mock_status["code"], "accepted" if mock_status["code"] < 300 else "error")

    monkeypatch.setattr(httpx, "Client", FakeHttpxClient)

    try:
        auth = register_and_auth(client, email="n8n-owner@acme.io", organization_name="Auto Org")
        org_id = auth["organizations"][0]["organization_id"]
        headers = {"Authorization": f"Bearer {auth['access_token']}", "X-Organization-ID": org_id}

        # Event types catalog
        ev_types = client.get("/api/automations/event-types", headers=headers)
        assert ev_types.status_code == 200
        assert "HIGH_RISK_DETECTED" in ev_types.json()
        assert "SCOPE_DRIFT_DETECTED" in ev_types.json()

        # Register webhook config (secret must not be returned)
        cfg_resp = client.post(
            "/api/automations/configs",
            headers=headers,
            json={
                "name": "High Risk Escalation Hook",
                "trigger_event_type": "CHANGE_REQUEST_SUBMITTED",
                "n8n_base_url": "https://n8n.acme.cloud",
                "webhook_url": "https://n8n.acme.cloud/webhook/dg-cr",
                "shared_secret": "outbound-signing-secret",
                "max_retries": 2,
                "enabled": True,
            },
        )
        assert cfg_resp.status_code == 201, cfg_resp.text
        cfg = cfg_resp.json()
        assert cfg["has_shared_secret"] is True
        assert "outbound-signing-secret" not in json.dumps(cfg)

        # Test connection succeeds (200) -> VERIFIED + signed header verified
        test_ok = client.post(f"/api/automations/configs/{cfg['id']}/test", headers=headers)
        assert test_ok.status_code == 200
        assert test_ok.json()["success"] is True
        assert len(sent_requests) == 1
        req_headers = sent_requests[0]["headers"]
        assert "X-Reqsora-Idempotency-Key" in req_headers
        expected_sig = hmac.new(
            b"outbound-signing-secret", sent_requests[0]["content"], hashlib.sha256
        ).hexdigest()
        assert req_headers["X-Reqsora-Signature"] == f"sha256={expected_sig}"

        # Create project & submitted ChangeRequest -> emits CHANGE_REQUEST_SUBMITTED -> simulate failure then retry -> dead-letter
        proj = client.post("/api/projects", headers=headers, json={"name": "Auto Project"}).json()
        mock_status["code"] = 500
        cr = client.post(
            f"/api/projects/{proj['id']}/change-requests",
            headers=headers,
            json={"title": "Urgent API Extension", "submit_immediately": True},
        ).json()

        events = client.get("/api/automations/events", headers=headers).json()
        assert len(events) >= 1
        cr_ev = next(e for e in events if e["event_type"] == "CHANGE_REQUEST_SUBMITTED")
        assert cr_ev["status"] == "RETRYING"

        # Retry while failing exceeds max_retries=1 -> DEAD_LETTER
        retried_fail = client.post(f"/api/automations/events/{cr_ev['id']}/retry", headers=headers)
        assert retried_fail.status_code == 200
        assert retried_fail.json()["status"] == "DEAD_LETTER"

        # Recover webhook and retry manually -> DELIVERED
        mock_status["code"] = 200
        retried_ok = client.post(f"/api/automations/events/{cr_ev['id']}/retry", headers=headers)
        assert retried_ok.status_code == 200
        assert retried_ok.json()["status"] == "DELIVERED"

        deliveries = client.get("/api/automations/deliveries", headers=headers).json()
        assert len(deliveries) == 3

        # Inbound n8n callback updates linked Approval & ChangeRequest + rejects bad secret + deduplicates
        approvals = client.get(f"/api/approvals?project_id={proj['id']}", headers=headers).json()
        approval_id = approvals[0]["id"]

        cb_payload = {
            "delivery_id": "n8n-exec-777",
            "organization_id": org_id,
            "project_id": proj["id"],
            "callback_type": "APPROVAL_DECISION",
            "entity_id": approval_id,
            "status": "APPROVED",
            "notes": "Approved via Slack interactive n8n node",
        }
        assert client.post("/api/webhooks/n8n/callback", json=cb_payload, headers={"X-Reqsora-Secret": "wrong"}).status_code == 401

        ok_cb = client.post("/api/webhooks/n8n/callback", json=cb_payload, headers={"X-Reqsora-Secret": "n8n-inbound-secret-999"})
        assert ok_cb.status_code == 200
        assert ok_cb.json()["processed"] is True

        dup_cb = client.post("/api/webhooks/n8n/callback", json=cb_payload, headers={"X-Reqsora-Secret": "n8n-inbound-secret-999"})
        assert dup_cb.status_code == 200
        assert dup_cb.json()["status"] == "duplicate"

        cr_after = client.get(f"/api/change-requests?project_id={proj['id']}", headers=headers).json()[0]
        assert cr_after["status"] == "APPROVED"
    finally:
        get_settings.cache_clear()


def test_notifications_dedup_preferences_and_pdf_reports(
    client: TestClient, db_session: Session
) -> None:
    auth = register_and_auth(client, email="notif-owner@acme.io", organization_name="Report Org")
    org_id = auth["organizations"][0]["organization_id"]
    headers = {"Authorization": f"Bearer {auth['access_token']}", "X-Organization-ID": org_id}

    proj = client.post("/api/projects", headers=headers, json={"name": "Exec Reporting"}).json()

    # Submit CR triggers APPROVAL_REQUIRED notification
    client.post(
        f"/api/projects/{proj['id']}/change-requests",
        headers=headers,
        json={"title": "Security Hardening Scope", "submit_immediately": True},
    )

    notifs = client.get("/api/notifications", headers=headers).json()
    assert notifs["unread_count"] >= 1
    assert any(n["event_type"] == "APPROVAL_REQUIRED" for n in notifs["items"])

    # Sending identical dedup_key does not create duplicate notification
    from uuid import UUID
    from app.services.notification_service import NotificationService

    nsvc = NotificationService(db_session)
    dup_res = nsvc.notify_organization_members(
        organization_id=UUID(org_id),
        project_id=UUID(proj["id"]),
        event_type="HIGH_RISK_DETECTED",
        title="High Risk Detected",
        message="Risk score exceeded threshold",
        dedup_key="risk-dedup-1",
    )
    assert len(dup_res) == 1
    dup_res2 = nsvc.notify_organization_members(
        organization_id=UUID(org_id),
        project_id=UUID(proj["id"]),
        event_type="HIGH_RISK_DETECTED",
        title="High Risk Detected",
        message="Risk score exceeded threshold",
        dedup_key="risk-dedup-1",
    )
    assert len(dup_res2) == 0

    # Mute DEADLINE_APPROACHING in preferences
    pref = client.put(
        "/api/notifications/preferences",
        headers=headers,
        json={"in_app_enabled": True, "email_enabled": False, "muted_event_types": ["DEADLINE_APPROACHING"]},
    )
    assert pref.status_code == 200
    assert "DEADLINE_APPROACHING" in pref.json()["muted_event_types"]

    muted_res = nsvc.notify_organization_members(
        organization_id=UUID(org_id),
        project_id=UUID(proj["id"]),
        event_type="DEADLINE_APPROACHING",
        title="Target Date Near",
        message="Deadline soon",
    )
    assert len(muted_res) == 0

    # Mark all read
    read_all = client.post("/api/notifications/read-all", headers=headers)
    assert read_all.status_code == 200
    assert client.get("/api/notifications", headers=headers).json()["unread_count"] == 0

    # Generate report & export real PDF
    rep = client.post(
        "/api/reports/generate",
        headers=headers,
        json={"project_id": proj["id"], "report_type": "PROJECT_HEALTH"},
    )
    assert rep.status_code == 201, rep.text
    rep_data = rep.json()
    assert rep_data["source_references"] is not None

    pdf = client.get(f"/api/reports/{rep_data['id']}/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
