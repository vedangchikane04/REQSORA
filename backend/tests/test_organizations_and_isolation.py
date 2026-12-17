from fastapi.testclient import TestClient

from tests.conftest import register_and_auth


def test_organization_creation_and_listing(client: TestClient) -> None:
    auth = register_and_auth(client, email="owner@org.com", organization_name="Alpha Corp")
    headers = {"Authorization": f"Bearer {auth['access_token']}"}

    create_resp = client.post(
        "/api/organizations",
        json={"name": "Beta Division", "slug": "beta-division"},
        headers=headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Beta Division"
    assert created["slug"] == "beta-division"
    assert created["role"] == "OWNER"

    list_resp = client.get("/api/organizations", headers=headers)
    assert list_resp.status_code == 200
    orgs = list_resp.json()
    assert len(orgs) == 2
    assert {o["name"] for o in orgs} == {"Alpha Corp", "Beta Division"}


def test_organization_access_restrictions_and_rbac(client: TestClient) -> None:
    tenant_a = register_and_auth(client, email="tenanta@example.com", organization_name="Tenant A")
    tenant_b = register_and_auth(client, email="tenantb@example.com", organization_name="Tenant B")

    org_a_id = tenant_a["organizations"][0]["organization_id"]
    headers_a = {"Authorization": f"Bearer {tenant_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {tenant_b['access_token']}"}

    # Tenant B cannot read or modify Tenant A's organization or activities
    assert client.get(f"/api/organizations/{org_a_id}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/organizations/{org_a_id}",
            json={"name": "Hijacked"},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.get(f"/api/organizations/{org_a_id}/members", headers=headers_b).status_code == 403
    assert (
        client.get(f"/api/organizations/{org_a_id}/activities", headers=headers_b).status_code
        == 403
    )

    # Owner A adds Tenant B user as VIEWER
    add_member_resp = client.post(
        f"/api/organizations/{org_a_id}/members",
        json={"email": "tenantb@example.com", "role": "VIEWER"},
        headers=headers_a,
    )
    assert add_member_resp.status_code == 201
    assert add_member_resp.json()["role"] == "VIEWER"

    # Now Tenant B user can read Org A, but cannot update Org A or create projects in Org A
    assert client.get(f"/api/organizations/{org_a_id}", headers=headers_b).status_code == 200
    assert (
        client.patch(
            f"/api/organizations/{org_a_id}",
            json={"name": "Viewer Rename"},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/projects",
            json={"name": "Unauthorized Project"},
            headers={**headers_b, "X-Organization-ID": org_a_id},
        ).status_code
        == 403
    )
