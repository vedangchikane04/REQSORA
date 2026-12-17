from fastapi.testclient import TestClient

from tests.conftest import register_and_auth


def test_requirement_crud_and_tenant_isolation(client: TestClient) -> None:
    auth_a = register_and_auth(client, email="reqa@example.com", organization_name="Req Org A")
    auth_b = register_and_auth(client, email="reqb@example.com", organization_name="Req Org B")

    org_a_id = auth_a["organizations"][0]["organization_id"]
    org_b_id = auth_b["organizations"][0]["organization_id"]

    headers_a = {
        "Authorization": f"Bearer {auth_a['access_token']}",
        "X-Organization-ID": org_a_id,
    }
    headers_b = {
        "Authorization": f"Bearer {auth_b['access_token']}",
        "X-Organization-ID": org_b_id,
    }

    project = client.post(
        "/api/projects",
        json={"name": "Checkout Engine", "status": "ACTIVE"},
        headers=headers_a,
    ).json()
    project_id = project["id"]

    # Create requirement
    req_resp = client.post(
        f"/api/projects/{project_id}/requirements",
        json={
            "requirement_code": "REQ-001",
            "title": "Stripe Webhook Signature Verification",
            "description": "Verify HMAC signatures on all incoming payment webhooks.",
            "category": "Security",
            "priority": "CRITICAL",
            "acceptance_criteria": "Invalid signatures return HTTP 400 and log security warning.",
            "current_status": "NEEDS_VERIFICATION",
        },
        headers=headers_a,
    )
    assert req_resp.status_code == 201
    req = req_resp.json()
    req_id = req["id"]
    assert req["requirement_code"] == "REQ-001"
    assert req["current_status"] == "NEEDS_VERIFICATION"

    # Duplicate requirement code within same project rejected
    dup_resp = client.post(
        f"/api/projects/{project_id}/requirements",
        json={"requirement_code": "REQ-001", "title": "Duplicate"},
        headers=headers_a,
    )
    assert dup_resp.status_code == 409

    # List & filter requirements
    list_resp = client.get(
        f"/api/projects/{project_id}/requirements?status=NEEDS_VERIFICATION&search=HMAC",
        headers=headers_a,
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Update requirement to VERIFIED -> project progress updates to 100%
    upd_resp = client.patch(
        f"/api/requirements/{req_id}",
        json={"current_status": "VERIFIED"},
        headers=headers_a,
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["current_status"] == "VERIFIED"

    proj_after = client.get(f"/api/projects/{project_id}", headers=headers_a).json()
    assert proj_after["requirement_count"] == 1
    assert proj_after["verified_requirement_count"] == 1
    assert proj_after["progress_percentage"] == 100.0

    # Tenant B isolation on requirements
    assert (
        client.get(f"/api/projects/{project_id}/requirements", headers=headers_b).status_code
        == 403
    )
    assert client.get(f"/api/requirements/{req_id}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/requirements/{req_id}",
            json={"title": "Hijacked"},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/requirements/{req_id}", headers=headers_b).status_code == 403

    # Delete requirement
    assert client.delete(f"/api/requirements/{req_id}", headers=headers_a).status_code == 200
    assert client.get(f"/api/requirements/{req_id}", headers=headers_a).status_code == 404
