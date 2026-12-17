from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient


def _uid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


@dataclass
class Org:
    client: TestClient
    headers: dict[str, str]
    email: str
    password: str
    tenant_id: str
    school: dict[str, Any]
    branch: dict[str, Any]
    year: dict[str, Any]
    klass: dict[str, Any]
    components: dict[str, str] = field(default_factory=dict)

    def get(self, path: str, **kwargs):
        return self.client.get(path, headers=self.headers, **kwargs)

    def post(self, path: str, **kwargs):
        return self.client.post(path, headers=self.headers, **kwargs)

    def patch(self, path: str, **kwargs):
        return self.client.patch(path, headers=self.headers, **kwargs)

    def student(self, *, admission_no: str | None = None, parents: list[dict] | None = None, **overrides):
        body = {
            "school_id": self.school["id"],
            "branch_id": self.branch["id"],
            "class_id": self.klass["id"],
            "admission_no": admission_no or _uid("ADM"),
            "first_name": "Aarav",
            "last_name": "Sharma",
            "parents": parents
            if parents is not None
            else [
                {
                    "full_name": "Rohit Sharma",
                    "phone": f"9{uuid.uuid4().int % 10**9:09d}",
                    "whatsapp_opted_in": True,
                }
            ],
        }
        body.update(overrides)
        response = self.post("/api/v1/students", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def structure(
        self,
        *,
        items: list[tuple[str, str]] | None = None,
        installments: list[tuple[int, str, str, str]] | None = None,
        name: str | None = None,
        class_id: str | None = None,
    ):
        items = items or [("TUITION", "30000.00"), ("EXAM", "5000.00")]
        installments = installments or [
            (1, "Term 1", "2026-04-15", "15000.00"),
            (2, "Term 2", "2026-08-15", "20000.00"),
        ]
        body = {
            "school_id": self.school["id"],
            "branch_id": self.branch["id"],
            "academic_year_id": self.year["id"],
            "class_id": class_id or self.klass["id"],
            "name": name or _uid("Fee Plan"),
            "payment_schedule": "term",
            "items": [
                {"fee_component_id": self.components[code], "amount": amount}
                for code, amount in items
            ],
            "installments": [
                {"sequence": seq, "name": iname, "due_date": due, "amount": amount}
                for seq, iname, due, amount in installments
            ],
        }
        response = self.post("/api/v1/fee-structures", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def assign(self, student: dict, structure: dict, **overrides):
        body = {"student_id": student["id"], "fee_structure_id": structure["id"]}
        body.update(overrides)
        response = self.post("/api/v1/fee-assignments", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def installments(self, student: dict):
        response = self.get("/api/v1/fee-installments", params={"student_id": student["id"]})
        assert response.status_code == 200, response.text
        return response.json()["items"]

    def pay(self, student: dict, amount: str | Decimal, **overrides):
        body = {
            "student_id": student["id"],
            "amount": str(amount),
            "method": "cash",
            "idempotency_key": _uid("idem"),
        }
        body.update(overrides)
        response = self.post("/api/v1/payments", json=body)
        assert response.status_code == 201, response.text
        return response.json()

    def ledger(self, student: dict):
        response = self.get(f"/api/v1/students/{student['id']}/ledger")
        assert response.status_code == 200, response.text
        return response.json()


def create_org(
    client: TestClient,
    *,
    email: str | None = None,
    password: str = "Password123",
    school_name: str | None = None,
) -> Org:
    suffix = uuid.uuid4().hex[:8]
    email = email or f"owner-{suffix}@example.com"
    school_name = school_name or f"Sunrise School {suffix}"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "owner_full_name": "Test Owner",
            "email": email,
            "password": password,
            "tenant_name": f"Sunrise Academy {suffix}",
            "school_name": school_name,
            "phone": "9876543210",
            "timezone": "Asia/Kolkata",
            "currency": "INR",
        },
    )
    assert response.status_code == 201, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200, me.text

    schools = client.get("/api/v1/schools", headers=headers).json()
    branches = client.get("/api/v1/branches", headers=headers).json()
    years = client.get("/api/v1/academic-years", headers=headers).json()
    school = schools[0]
    branch = next(b for b in branches if b["school_id"] == school["id"])
    year = next(y for y in years if y["school_id"] == school["id"])

    klass_response = client.post(
        "/api/v1/classes",
        headers=headers,
        json={
            "school_id": school["id"],
            "branch_id": branch["id"],
            "academic_year_id": year["id"],
            "name": "Grade 5",
            "section": "A",
        },
    )
    assert klass_response.status_code == 201, klass_response.text

    components_response = client.get(
        "/api/v1/fee-components", headers=headers, params={"school_id": school["id"]}
    )
    assert components_response.status_code == 200, components_response.text
    components = {c["code"]: c["id"] for c in components_response.json()}

    return Org(
        client=client,
        headers=headers,
        email=email,
        password=password,
        tenant_id=me.json()["user"]["tenant_id"],
        school=school,
        branch=branch,
        year=year,
        klass=klass_response.json(),
        components=components,
    )
