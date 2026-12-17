from __future__ import annotations

from app.core.security import create_access_token
from app.models.user import User
from tests.helpers import create_org


def test_tenant_cannot_read_another_tenants_student(client):
    org_a = create_org(client)
    org_b = create_org(client)
    student = org_a.student()

    assert org_b.get(f"/api/v1/students/{student['id']}").status_code == 404
    assert org_b.get(f"/api/v1/students/{student['id']}/ledger").status_code == 404


def test_tenant_cannot_pay_or_assign_for_another_tenant(client):
    org_a = create_org(client)
    org_b = create_org(client)
    student = org_a.student()
    structure = org_a.structure()

    pay = org_b.post(
        "/api/v1/payments",
        json={"student_id": student["id"], "amount": "100.00", "method": "cash"},
    )
    assert pay.status_code == 404
    assign = org_b.post(
        "/api/v1/fee-assignments",
        json={"student_id": student["id"], "fee_structure_id": structure["id"]},
    )
    assert assign.status_code == 404
    assert org_b.get(f"/api/v1/fee-structures/{structure['id']}").status_code == 404


def test_super_admin_requires_explicit_tenant_context(client, db):
    org = create_org(client)
    super_admin = User(
        email="root@school360.test",
        password_hash="not-used",
        full_name="Platform Root",
        is_active=True,
        is_super_admin=True,
    )
    db.add(super_admin)
    db.commit()
    token, _ = create_access_token(
        user_id=str(super_admin.id), tenant_id=None, role=None, is_super_admin=True
    )
    headers = {"Authorization": f"Bearer {token}"}

    missing = client.get("/api/v1/students", headers=headers)
    assert missing.status_code == 403
    assert missing.json()["code"] == "tenant_required"

    scoped = client.get(
        "/api/v1/students", headers={**headers, "X-Tenant-ID": org.tenant_id}
    )
    assert scoped.status_code == 200
