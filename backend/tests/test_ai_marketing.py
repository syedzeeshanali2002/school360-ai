from __future__ import annotations

from tests.helpers import create_org


def test_ai_answer_is_grounded_in_real_fee_data(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    org.pay(student, "10000.00")

    response = org.post(
        "/api/v1/ai/ask",
        json={"question": "How much fee is outstanding?", "school_id": org.school["id"]},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["intent"] == "outstanding"
    assert "25000" in payload["answer"]
    assert payload["data"]["outstanding"] == "25000.00"


def test_ai_requires_tenant_data_only(client):
    org_a = create_org(client)
    org_b = create_org(client)
    student = org_a.student()
    org_a.assign(student, org_a.structure())

    response = org_b.post(
        "/api/v1/ai/ask",
        json={"question": "How much fee is outstanding?", "school_id": org_b.school["id"]},
    )
    assert response.status_code == 200
    assert response.json()["data"]["outstanding"] == "0.00"


def test_ai_marketing_content_requires_human_approval(client):
    org = create_org(client)
    created = org.post(
        "/api/v1/marketing/ai/content",
        json={
            "school_id": org.school["id"],
            "artifact_type": "social_caption",
            "prompt": "Admissions open for Grade 5",
        },
    )
    assert created.status_code == 201, created.text
    artifact = created.json()
    assert artifact["status"] == "pending_approval"
    assert artifact["content"]

    pending = org.get(
        "/api/v1/marketing/ai/artifacts",
        params={"school_id": org.school["id"], "status": "pending_approval"},
    )
    assert pending.status_code == 200
    assert any(a["id"] == artifact["id"] for a in pending.json())

    approved = org.post(
        f"/api/v1/marketing/ai/artifacts/{artifact['id']}/approve",
        json={"approved": True},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


def test_poster_generation_and_rejection(client):
    org = create_org(client)
    created = org.post(
        "/api/v1/marketing/ai/poster",
        json={
            "school_id": org.school["id"],
            "prompt": "Admissions poster",
            "poster_type": "admission",
        },
    )
    assert created.status_code == 201, created.text
    artifact = created.json()
    assert artifact["image_url"]
    rejected = org.post(
        f"/api/v1/marketing/ai/artifacts/{artifact['id']}/approve",
        json={"approved": False},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
