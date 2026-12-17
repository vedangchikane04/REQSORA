from fastapi.testclient import TestClient

from tests.conftest import register_and_auth


def test_project_crud_lifecycle_and_dashboard_metrics(client: TestClient) -> None:
    auth = register_and_auth(client, email="pm@example.com", organization_name="PM Org")
    org_id = auth["organizations"][0]["organization_id"]
    headers = {
        "Authorization": f"Bearer {auth['access_token']}",
        "X-Organization-ID": org_id,
    }

    # Create
    create_resp = client.post(
        "/api/projects",
        json={
            "name": "Core Platform Migration",
            "description": "Migrate legacy billing to microservices",
            "status": "ACTIVE",
            "priority": "HIGH",
            "start_date": "2026-12-01",
            "target_date": "2027-03-01",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    project = create_resp.json()
    project_id = project["id"]
    assert project["name"] == "Core Platform Migration"
    assert project["status"] == "ACTIVE"
    assert project["priority"] == "HIGH"

    # List + Search + Filter
    list_resp = client.get("/api/projects?search=Migration&status=ACTIVE", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1

    # Get by ID
    get_resp = client.get(f"/api/projects/{project_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == project_id

    # Update
    update_resp = client.patch(
        f"/api/projects/{project_id}",
        json={"status": "ON_HOLD", "priority": "CRITICAL"},
        headers=headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["status"] == "ON_HOLD"
    assert update_resp.json()["priority"] == "CRITICAL"

    # Project activity & Dashboard check
    act_resp = client.get(f"/api/projects/{project_id}/activities", headers=headers)
    assert act_resp.status_code == 200
    actions = [item["action"] for item in act_resp.json()["items"]]
    assert "PROJECT_CREATED" in actions
    assert "PROJECT_UPDATED" in actions

    dash_resp = client.get("/api/dashboard/overview", headers=headers)
    assert dash_resp.status_code == 200
    assert dash_resp.json()["metrics"]["total_projects"] == 1
    assert dash_resp.json()["metrics"]["risk_intelligence_enabled"] is False

    # Delete
    del_resp = client.delete(f"/api/projects/{project_id}", headers=headers)
    assert del_resp.status_code == 200
    assert client.get(f"/api/projects/{project_id}", headers=headers).status_code == 404


def test_project_tenant_isolation(client: TestClient) -> None:
    auth_a = register_and_auth(client, email="proja@example.com", organization_name="Org A")
    auth_b = register_and_auth(client, email="projb@example.com", organization_name="Org B")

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

    created = client.post(
        "/api/projects",
        json={"name": "Secret Org A Project"},
        headers=headers_a,
    ).json()
    project_id = created["id"]

    # Org B list does not include Org A project
    list_b = client.get("/api/projects", headers=headers_b).json()
    assert list_b["total"] == 0

    # Org B cannot fetch, update, or delete Org A project
    assert client.get(f"/api/projects/{project_id}", headers=headers_b).status_code == 403
    assert (
        client.patch(
            f"/api/projects/{project_id}",
            json={"name": "Tampered"},
            headers=headers_b,
        ).status_code
        == 403
    )
    assert client.delete(f"/api/projects/{project_id}", headers=headers_b).status_code == 403
