from __future__ import annotations

from decimal import Decimal

from tests.helpers import create_org


def _base_structure_body(org, items, installments):
    return {
        "school_id": org.school["id"],
        "branch_id": org.branch["id"],
        "academic_year_id": org.year["id"],
        "class_id": org.klass["id"],
        "name": "Mismatched Structure",
        "payment_schedule": "term",
        "items": [
            {"fee_component_id": org.components[code], "amount": amount}
            for code, amount in items
        ],
        "installments": [
            {"sequence": seq, "name": name, "due_date": due, "amount": amount}
            for seq, name, due, amount in installments
        ],
    }


def test_fee_structure_totals_must_match(client):
    org = create_org(client)
    body = _base_structure_body(
        org,
        items=[("TUITION", "10000.00")],
        installments=[(1, "Term 1", "2026-04-15", "9999.00")],
    )
    response = org.post("/api/v1/fee-structures", json=body)
    assert response.status_code == 422
    assert "must equal" in response.json()["detail"]


def test_assignment_is_unique_per_academic_year(client):
    org = create_org(client)
    student = org.student()
    structure = org.structure()
    org.assign(student, structure)
    again = org.post(
        "/api/v1/fee-assignments",
        json={"student_id": student["id"], "fee_structure_id": structure["id"]},
    )
    assert again.status_code == 409


def test_negotiated_fee_reduces_payable_across_installments(client):
    org = create_org(client)
    student = org.student()
    assignment = org.assign(student, org.structure(), negotiated_total="30000.00")

    assert assignment["total_amount"] == "35000.00"
    assert assignment["discount_amount"] == "5000.00"
    assert assignment["net_payable"] == "30000.00"

    ledger = org.ledger(student)
    assert ledger["total_assigned"] == "35000.00"
    assert ledger["total_discount"] == "5000.00"
    assert ledger["total_balance"] == "30000.00"
    assert sum(Decimal(i["discount_amount"]) for i in ledger["installments"]) == Decimal("5000.00")
    assert all(Decimal(i["discount_amount"]) <= Decimal(i["amount"]) for i in ledger["installments"])


def test_negotiated_fee_cannot_exceed_plan_total(client):
    org = create_org(client)
    student = org.student()
    response = org.post(
        "/api/v1/fee-assignments",
        json={
            "student_id": student["id"],
            "fee_structure_id": org.structure()["id"],
            "negotiated_total": "40000.00",
        },
    )
    assert response.status_code == 422
    assert "greater than" in response.json()["detail"]


def test_payment_cannot_exceed_negotiated_total(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure(), negotiated_total="30000.00")

    response = org.post(
        "/api/v1/payments",
        json={
            "student_id": student["id"],
            "amount": "31000.00",
            "method": "cash",
            "idempotency_key": "negotiated-overpay-1",
        },
    )
    assert response.status_code == 422
    assert org.ledger(student)["total_paid"] == "0.00"


def test_assignment_snapshot_immutable_after_structure_change(client, db):
    from sqlalchemy import select

    from app.models.fee import FeeStructureItem

    org = create_org(client)
    student = org.student()
    structure = org.structure()
    assignment = org.assign(student, structure)

    item = db.scalar(
        select(FeeStructureItem).where(FeeStructureItem.fee_structure_id == assignment["fee_structure_id"])
    )
    item.amount = Decimal("99999.00")
    db.commit()

    ledger = org.ledger(student)
    assert ledger["total_assigned"] == "35000.00"
    assert ledger["total_balance"] == "35000.00"


def test_partial_payments_then_full_settlement(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())

    org.pay(student, "10000.00")
    ledger = org.ledger(student)
    assert ledger["total_paid"] == "10000.00"
    assert ledger["total_balance"] == "25000.00"
    assert ledger["installments"][0]["status"] in ("partial", "overdue")

    org.pay(student, "25000.00")
    ledger = org.ledger(student)
    assert ledger["total_paid"] == "35000.00"
    assert ledger["total_balance"] == "0.00"
    assert {i["status"] for i in ledger["installments"]} == {"paid"}


def test_payment_spanning_installments_allocates_in_order(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())

    payment = org.pay(student, "20000.00")
    allocations = payment["allocations"]
    assert sum(Decimal(a["amount"]) for a in allocations) == Decimal("20000.00")
    installments = {i["name"]: i for i in org.installments(student)}
    assert installments["Term 1"]["status"] == "paid"
    assert installments["Term 2"]["paid_amount"] == "5000.00"


def test_overpayment_beyond_outstanding_is_rejected(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())

    response = org.post(
        "/api/v1/payments",
        json={
            "student_id": student["id"],
            "amount": "40000.00",
            "method": "cash",
            "idempotency_key": "overpay-1",
        },
    )
    assert response.status_code == 422
    ledger = org.ledger(student)
    assert ledger["total_paid"] == "0.00"
