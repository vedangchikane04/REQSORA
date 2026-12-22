from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User
from tests.conftest import register_and_auth


def test_user_profile_update_and_password_change(client: TestClient) -> None:
    auth = register_and_auth(
        client,
        email="profile-owner@acme.io",
        password="OldPassword123!",
        full_name="Old Name",
        organization_name="Profile Corp",
    )
    headers = {
        "Authorization": f"Bearer {auth['access_token']}",
        "X-Organization-ID": auth["organizations"][0]["organization_id"],
    }

    bad_pw = client.patch(
        "/api/auth/me",
        headers=headers,
        json={"current_password": "WrongPassword!", "new_password": "NewPassword123!"},
    )
    assert bad_pw.status_code == 400

    ok_update = client.patch(
        "/api/auth/me",
        headers=headers,
        json={
            "full_name": "Updated Lead",
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!",
        },
    )
    assert ok_update.status_code == 200, ok_update.text
    assert ok_update.json()["user"]["full_name"] == "Updated Lead"

    relogin = client.post(
        "/api/auth/login",
        json={"email": "profile-owner@acme.io", "password": "NewPassword123!"},
    )
    assert relogin.status_code == 200


def test_member_role_update_removal_and_last_owner_protection(
    client: TestClient, db_session: Session
) -> None:
    owner = register_and_auth(
        client,
        email="org-owner@acme.io",
        full_name="Org Owner",
        organization_name="RBAC Org",
    )
    member = register_and_auth(
        client,
        email="org-member@acme.io",
        full_name="Org Member",
        organization_name="Other Org",
    )
    org_id = owner["organizations"][0]["organization_id"]
    owner_headers = {
        "Authorization": f"Bearer {owner['access_token']}",
        "X-Organization-ID": org_id,
    }

    add_resp = client.post(
        f"/api/organizations/{org_id}/members",
        headers=owner_headers,
        json={"email": "org-member@acme.io", "role": "MEMBER"},
    )
    assert add_resp.status_code == 201, add_resp.text
    membership_id = add_resp.json()["id"]

    # Member cannot promote themselves
    member_headers = {
        "Authorization": f"Bearer {member['access_token']}",
        "X-Organization-ID": org_id,
    }
    forbidden_promote = client.patch(
        f"/api/organizations/{org_id}/members/{membership_id}",
        headers=member_headers,
        json={"role": "ADMIN"},
    )
    assert forbidden_promote.status_code == 403

    # Owner promotes member to PROJECT_MANAGER
    promote = client.patch(
        f"/api/organizations/{org_id}/members/{membership_id}",
        headers=owner_headers,
        json={"role": "PROJECT_MANAGER"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "PROJECT_MANAGER"

    # Cannot remove sole owner
    members_list = client.get(f"/api/organizations/{org_id}/members", headers=owner_headers).json()
    owner_membership = next(m for m in members_list if m["role"] == "OWNER")
    cannot_remove_owner = client.delete(
        f"/api/organizations/{org_id}/members/{owner_membership['id']}",
        headers=owner_headers,
    )
    assert cannot_remove_owner.status_code == 400

    # Owner removes promoted member
    remove_resp = client.delete(
        f"/api/organizations/{org_id}/members/{membership_id}",
        headers=owner_headers,
    )
    assert remove_resp.status_code == 200

    # Member loses access to RBAC Org
    denied = client.get("/api/projects", headers=member_headers)
    assert denied.status_code == 403


def test_requirement_approval_rbac_and_project_dashboard(
    client: TestClient, db_session: Session
) -> None:
    owner = register_and_auth(
        client,
        email="req-owner@acme.io",
        organization_name="Approval Corp",
    )
    member = register_and_auth(
        client,
        email="req-dev@acme.io",
        organization_name="Dev Org",
    )
    org_id = owner["organizations"][0]["organization_id"]
    owner_headers = {
        "Authorization": f"Bearer {owner['access_token']}",
        "X-Organization-ID": org_id,
    }

    client.post(
        f"/api/organizations/{org_id}/members",
        headers=owner_headers,
        json={"email": "req-dev@acme.io", "role": "MEMBER"},
    )
    member_headers = {
        "Authorization": f"Bearer {member['access_token']}",
        "X-Organization-ID": org_id,
    }

    project = client.post(
        "/api/projects",
        headers=owner_headers,
        json={"name": "Apollo Rewrite", "status": "ACTIVE", "priority": "HIGH"},
    ).json()
    req = client.post(
        f"/api/projects/{project['id']}/requirements",
        headers=owner_headers,
        json={
            "requirement_code": "REQ-201",
            "title": "Audit export endpoint",
            "priority": "HIGH",
            "current_status": "IN_PROGRESS",
        },
    ).json()
    assert req["approval_status"] == "DRAFT"

    # MEMBER lacks requirement:approve permission
    forbidden = client.post(
        f"/api/requirements/{req['id']}/approve",
        headers=member_headers,
        json={"decision_notes": "Should fail"},
    )
    assert forbidden.status_code == 403

    # OWNER approves requirement
    approved = client.post(
        f"/api/requirements/{req['id']}/approve",
        headers=owner_headers,
        json={"decision_notes": "Signed off in sprint review"},
    )
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "APPROVED"
    assert approved.json()["approved_at"] is not None

    # Verify audit trail persisted
    from uuid import UUID

    audits = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.organization_id == UUID(org_id),
                AuditLog.action == "REQUIREMENT_APPROVED",
            )
        ).all()
    )
    assert len(audits) == 1

    # Verify project dashboard metrics reflect real database rows
    proj_dash = client.get(f"/api/projects/{project['id']}/dashboard", headers=owner_headers)
    assert proj_dash.status_code == 200
    data = proj_dash.json()
    assert data["requirement_count"] == 1
    assert data["project_id"] == project["id"]
