from io import BytesIO

import docx
import openpyxl
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ai_governance import RiskHistory
from app.models.jira import JiraIssue
from app.models.mixins import utcnow
from tests.conftest import register_and_auth


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = docx.Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Requirements"
    ws.append(["Code", "Requirement", "Priority"])
    ws.append(["REQ-301", "Export compliance CSV ledger", "HIGH"])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_document_pipeline_formats_versioning_dedup_failure_and_vector_search(
    client: TestClient,
) -> None:
    auth = register_and_auth(client, email="doc-owner@acme.io", organization_name="Docs Corp")
    headers = {
        "Authorization": f"Bearer {auth['access_token']}",
        "X-Organization-ID": auth["organizations"][0]["organization_id"],
    }
    project = client.post("/api/projects", headers=headers, json={"name": "Doc Intelligence Project"}).json()
    pid = project["id"]

    # 1. Upload DOCX SOW
    docx_bytes = _make_docx_bytes(
        [
            "Statement of Work - REQSORA Portal",
            "Section 1: SAML SSO & Audit Trail",
            "REQ-101: Support enterprise SAML 2.0 authentication and export immutable audit trails.",
            "Constraint: Must meet SOC2 logging retention for 365 days.",
        ]
    )
    up1 = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={
            "file": (
                "Enterprise_SOW.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"title": "Enterprise SOW", "document_type": "OTHER"},
    )
    assert up1.status_code == 201, up1.text
    detail1 = up1.json()
    assert detail1["document"]["processing_status"] == "COMPLETED"
    assert detail1["document"]["document_type"] == "SOW"  # Auto-classified from content
    assert detail1["document"]["current_version_number"] == 1
    assert len(detail1["chunks"]) >= 1
    doc_id = detail1["document"]["id"]

    # 2. Re-uploading identical bytes skips duplicate version creation
    up_dup = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={"file": ("Enterprise_SOW.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_dup.status_code == 201
    assert up_dup.json()["document"]["current_version_number"] == 1

    # 3. Re-uploading updated filename with modified content increments version
    docx_v2 = _make_docx_bytes(
        [
            "Statement of Work - REQSORA Portal v2",
            "REQ-101: Support SAML 2.0 authentication with MFA and SOC2 retention.",
            "REQ-102: Automated SLA breach alerting via Slack and Email.",
        ]
    )
    up_v2 = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={"file": ("Enterprise_SOW.docx", docx_v2, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_v2.status_code == 201
    assert up_v2.json()["document"]["current_version_number"] == 2
    assert len(up_v2.json()["versions"]) == 2

    # 4. Upload XLSX spreadsheet
    up_xlsx = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={
            "file": (
                "requirements_matrix.xlsx",
                _make_xlsx_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"document_type": "ACCEPTANCE_CRITERIA"},
    )
    assert up_xlsx.status_code == 201
    assert up_xlsx.json()["document"]["processing_status"] == "COMPLETED"

    # 5. Unsupported or corrupt PDF fails explicitly (never silently marked COMPLETED)
    bad_pdf = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={"file": ("corrupt.pdf", b"not-a-valid-pdf", "application/pdf")},
    )
    assert bad_pdf.status_code == 201
    assert bad_pdf.json()["document"]["processing_status"] == "FAILED"
    assert bad_pdf.json()["document"]["processing_error"] is not None

    # 6. Retry endpoint works cleanly
    retry = client.post(f"/api/documents/{doc_id}/retry", headers=headers)
    assert retry.status_code == 200
    assert retry.json()["document"]["processing_status"] == "COMPLETED"

    # 7. Vector + lexical chunk search returns grounded hits
    search = client.post(
        f"/api/projects/{pid}/documents/search",
        headers=headers,
        json={"query": "SAML authentication MFA retention", "top_k": 5},
    )
    assert search.status_code == 200
    assert search.json()["retrieval_backend"] == "cosine_python_hybrid"
    assert len(search.json()["hits"]) >= 1
    assert "SAML" in search.json()["hits"][0]["content"]


def test_ai_intelligence_traceability_scope_drift_and_risk_scoring(
    client: TestClient, db_session: Session
) -> None:
    auth = register_and_auth(client, email="ai-lead@acme.io", organization_name="AI Corp")
    org_id = auth["organizations"][0]["organization_id"]
    headers = {"Authorization": f"Bearer {auth['access_token']}", "X-Organization-ID": org_id}

    project = client.post(
        "/api/projects",
        headers=headers,
        json={"name": "AI Governance Project", "status": "ACTIVE", "priority": "CRITICAL"},
    ).json()
    pid = project["id"]

    # Create & approve REQ-501; AI must never silently alter approved requirements
    req1 = client.post(
        f"/api/projects/{pid}/requirements",
        headers=headers,
        json={
            "requirement_code": "REQ-501",
            "title": "Tenant isolated document storage",
            "description": "Store uploaded SOWs securely per tenant",
            "acceptance_criteria": "Cross-org access returns 404",
            "priority": "CRITICAL",
            "current_status": "IN_PROGRESS",
        },
    ).json()
    client.post(f"/api/requirements/{req1['id']}/approve", headers=headers)

    req2 = client.post(
        f"/api/projects/{pid}/requirements",
        headers=headers,
        json={
            "requirement_code": "REQ-502",
            "title": "Audit export CSV",
            "priority": "MEDIUM",
            "current_status": "BLOCKED",
        },
    ).json()

    client.post(
        f"/api/projects/{pid}/requirements",
        headers=headers,
        json={
            "requirement_code": "REQ-503",
            "title": "Hardware Biometric Hardware Token Integration",
            "priority": "LOW",
            "current_status": "NOT_STARTED",
        },
    )

    # Upload spec doc & run AI requirement analysis (deterministic fallback)
    doc = client.post(
        f"/api/projects/{pid}/documents/upload",
        headers=headers,
        files={
            "file": (
                "spec.txt",
                b"Tenant isolated document storage must verify organization ownership and support CSV export.",
                "text/plain",
            )
        },
        data={"document_type": "SRS"},
    ).json()["document"]

    suggestions = client.post(
        f"/api/projects/{pid}/intelligence/requirements/analyze",
        headers=headers,
        json={"document_id": doc["id"]},
    )
    assert suggestions.status_code == 200
    assert len(suggestions.json()) >= 1
    first_sug = suggestions.json()[0]
    assert first_sug["review_status"] == "PENDING_REVIEW"

    # REQ-501 remains unchanged and APPROVED
    req1_after = client.get(f"/api/requirements/{req1['id']}", headers=headers).json()
    assert req1_after["approval_status"] == "APPROVED"
    assert req1_after["title"] == "Tenant isolated document storage"

    # Accepting AI suggestion creates a new requirement in PENDING approval state
    accepted = client.post(
        f"/api/intelligence/suggestions/{first_sug['id']}/review",
        headers=headers,
        json={"decision": "ACCEPTED", "create_requirement_if_missing": True},
    )
    assert accepted.status_code == 200
    assert accepted.json()["review_status"] == "ACCEPTED"

    from uuid import UUID

    # Seed matching Jira issue for REQ-501 and unmapped Jira issue DG-999 (scope drift signal)
    db_session.add_all(
        [
            JiraIssue(
                organization_id=UUID(org_id),
                project_id=UUID(pid),
                external_issue_id="j-match",
                issue_key="DG-501",
                issue_type="Story",
                summary="Implement REQ-501 tenant isolated document storage",
                status="Done",
                status_category="Done",
                last_synced_at=utcnow(),
            ),
            JiraIssue(
                organization_id=UUID(org_id),
                project_id=UUID(pid),
                external_issue_id="j-unmapped",
                issue_key="DG-999",
                issue_type="Feature",
                summary="Build unapproved cryptocurrency payment gateway",
                status="In Progress",
                status_category="In Progress",
                last_synced_at=utcnow(),
            ),
        ]
    )
    db_session.commit()

    # Correlate evidence & approve link for REQ-501
    corr = client.post(f"/api/projects/{pid}/intelligence/correlate-evidence", headers=headers)
    assert corr.status_code == 200
    assert len(corr.json()) >= 1
    supporting_req1 = next(
        (
            item
            for item in corr.json()
            if item["requirement_id"] == req1["id"] and item["evidence_status"] == "SUPPORTING"
        ),
        corr.json()[0],
    )
    ev_id = supporting_req1["id"]

    rev_ev = client.post(
        f"/api/evidence/{ev_id}/review",
        headers=headers,
        json={"review_status": "APPROVED"},
    )
    assert rev_ev.status_code == 200
    assert rev_ev.json()["review_status"] == "APPROVED"

    matrix = client.get(f"/api/projects/{pid}/traceability", headers=headers)
    assert matrix.status_code == 200
    mdata = matrix.json()
    assert mdata["total_requirements"] >= 2
    assert mdata["fully_supported_count"] >= 1
    assert mdata["no_evidence_count"] >= 1

    # Detect scope drift & review finding
    drift = client.post(f"/api/projects/{pid}/intelligence/detect-scope-drift", headers=headers)
    assert drift.status_code == 200
    assert len(drift.json()) >= 1
    finding_id = drift.json()[0]["id"]

    dismiss = client.post(
        f"/api/scope-drift/{finding_id}/review",
        headers=headers,
        json={"review_status": "DISMISSED", "review_notes": "False positive for test"},
    )
    assert dismiss.status_code == 200
    assert dismiss.json()["review_status"] == "DISMISSED"

    # Analyze risks -> 9-factor score + RiskHistory persisted
    risks = client.post(f"/api/projects/{pid}/intelligence/analyze-risks", headers=headers)
    assert risks.status_code == 200
    rdata = risks.json()
    assert rdata["overall_risk_score"] is not None
    assert len(rdata["history"]) == 1
    history_rows = list(db_session.scalars(select(RiskHistory)).all())
    assert len(history_rows) == 1
