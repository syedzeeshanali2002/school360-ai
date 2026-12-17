from __future__ import annotations

from tests.helpers import create_org


def test_overdue_due_reminder_is_queued_once(client):
    org = create_org(client)
    student = org.student(
        parents=[
            {
                "full_name": "Rohit Sharma",
                "phone": "9998887776",
                "whatsapp_opted_in": True,
            }
        ]
    )
    structure = org.structure(items=[("TUITION", "10000.00")], installments=[(1, "Annual", "2026-07-01", "10000.00")])
    org.assign(student, structure)

    first = org.post(
        "/api/v1/reminders/dispatch",
        params={"school_id": org.school["id"], "run_for_date": "2026-06-01"},
    )
    assert first.status_code == 200, first.text
    assert first.json()["queued"] == 1

    second = org.post(
        "/api/v1/reminders/dispatch",
        params={"school_id": org.school["id"], "run_for_date": "2026-06-01"},
    )
    assert second.status_code == 200
    assert second.json()["queued"] == 0

    logs = org.get("/api/v1/reminders/logs", params={"school_id": org.school["id"]})
    assert logs.status_code == 200
    items = logs.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] in ("sent", "queued")
    assert items[0]["recipient"] == "9998887776"


def test_opted_out_parents_are_skipped(client):
    org = create_org(client)
    student = org.student(
        parents=[
            {
                "full_name": "No Consent",
                "phone": "9998887770",
                "whatsapp_opted_in": False,
            }
        ]
    )
    structure = org.structure(items=[("TUITION", "10000.00")], installments=[(1, "Annual", "2026-07-01", "10000.00")])
    org.assign(student, structure)

    response = org.post(
        "/api/v1/reminders/dispatch",
        params={"school_id": org.school["id"], "run_for_date": "2026-06-01"},
    )
    assert response.status_code == 200
    assert response.json()["queued"] == 0
    assert any(d.get("reason") == "not_opted_in" for d in response.json()["details"])


def test_paused_installment_is_not_reminded(client):
    org = create_org(client)
    student = org.student()
    structure = org.structure(items=[("TUITION", "10000.00")], installments=[(1, "Annual", "2026-07-01", "10000.00")])
    org.assign(student, structure)
    installment = org.installments(student)[0]

    paused = org.post(
        "/api/v1/reminders/pause",
        json={"installment_id": installment["id"], "paused": True},
    )
    assert paused.status_code == 200

    response = org.post(
        "/api/v1/reminders/dispatch",
        params={"school_id": org.school["id"], "run_for_date": "2026-06-01"},
    )
    assert response.status_code == 200
    assert response.json()["queued"] == 0
