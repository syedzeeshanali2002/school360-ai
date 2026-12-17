from __future__ import annotations

from decimal import Decimal

from tests.helpers import create_org


def _entries(org, **params):
    response = org.get("/api/v1/journal-entries", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_payment_expense_revenue_create_balanced_entries(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    org.pay(student, "10000.00")

    expense = org.post(
        "/api/v1/expenses",
        json={
            "school_id": org.school["id"],
            "branch_id": org.branch["id"],
            "amount": "5000.00",
            "expense_date": "2026-06-01",
            "vendor": "Power Co",
            "status": "paid",
        },
    )
    assert expense.status_code == 201, expense.text

    revenue = org.post(
        "/api/v1/revenue",
        json={
            "school_id": org.school["id"],
            "branch_id": org.branch["id"],
            "amount": "2000.00",
            "entry_date": "2026-06-02",
            "source": "Donation",
            "status": "received",
        },
    )
    assert revenue.status_code == 201, revenue.text

    entries = _entries(org)
    assert {e["source_type"] for e in entries} == {"payment", "expense", "revenue"}
    for entry in entries:
        lines = entry["lines"]
        total_debit = sum(Decimal(line["debit"]) for line in lines)
        total_credit = sum(Decimal(line["credit"]) for line in lines)
        assert total_debit == total_credit
        assert Decimal(entry["total_debit"]) == Decimal(entry["total_credit"])


def test_refund_creates_reversing_entry(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    payment = org.pay(student, "10000.00")
    refund = org.post(
        f"/api/v1/payments/{payment['id']}/refund", json={"amount": "2500.00"}
    )
    assert refund.status_code == 201

    entries = _entries(org)
    source_types = {e["source_type"] for e in entries}
    assert "payment" in source_types and "refund" in source_types
    refund_entry = next(e for e in entries if e["source_type"] == "refund")
    assert Decimal(refund_entry["total_debit"]) == Decimal("2500.00")
    assert Decimal(refund_entry["total_credit"]) == Decimal("2500.00")


def test_unpaid_expense_is_not_journalised(client):
    org = create_org(client)
    expense = org.post(
        "/api/v1/expenses",
        json={
            "school_id": org.school["id"],
            "branch_id": org.branch["id"],
            "amount": "1000.00",
            "expense_date": "2026-06-01",
            "status": "pending",
        },
    )
    assert expense.status_code == 201
    assert _entries(org) == []
