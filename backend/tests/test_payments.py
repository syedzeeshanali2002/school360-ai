from __future__ import annotations

from decimal import Decimal

from tests.helpers import create_org


def test_idempotency_key_returns_same_payment(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())

    first = org.pay(student, "5000.00", idempotency_key="same-key")
    replay = org.pay(student, "5000.00", idempotency_key="same-key")
    assert replay["id"] == first["id"]
    ledger = org.ledger(student)
    assert ledger["total_paid"] == "5000.00"


def test_explicit_allocations_are_honoured(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    installments = {i["sequence"]: i for i in org.installments(student)}

    payment = org.pay(
        student,
        "20000.00",
        allocations=[
            {"fee_installment_id": installments[2]["id"], "amount": "20000.00"},
        ],
    )
    assert len(payment["allocations"]) == 1
    assert payment["allocations"][0]["fee_installment_id"] == installments[2]["id"]
    fresh = {i["sequence"]: i for i in org.installments(student)}
    assert fresh[1]["paid_amount"] == "0.00"
    assert fresh[2]["status"] == "paid"


def test_allocation_above_balance_is_rejected(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    first = org.installments(student)[0]
    response = org.post(
        "/api/v1/payments",
        json={
            "student_id": student["id"],
            "amount": "16000.00",
            "method": "cash",
            "allocations": [{"fee_installment_id": first["id"], "amount": "16000.00"}],
        },
    )
    assert response.status_code == 422
    assert org.ledger(student)["total_paid"] == "0.00"


def test_refund_reverses_allocation_and_status(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    payment = org.pay(student, "10000.00")

    refund = org.post(
        f"/api/v1/payments/{payment['id']}/refund",
        json={"amount": "4000.00", "reason": "Partial withdrawal"},
    )
    assert refund.status_code == 201, refund.text
    assert refund.json()["amount"] == "4000.00"

    detail = org.get(f"/api/v1/payments/{payment['id']}").json()
    assert detail["status"] == "partially_refunded"
    assert detail["refunded_amount"] == "4000.00"
    ledger = org.ledger(student)
    assert ledger["total_paid"] == "6000.00"
    assert ledger["total_balance"] == "29000.00"


def test_refund_cannot_exceed_payment(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    payment = org.pay(student, "1000.00")

    over = org.post(
        f"/api/v1/payments/{payment['id']}/refund", json={"amount": "1001.00"}
    )
    assert over.status_code == 400


def test_online_mock_order_and_verification(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())

    order = org.post(
        "/api/v1/payments/online/create-order",
        json={"student_id": student["id"], "amount": "15000.00"},
    )
    assert order.status_code == 200, order.text
    order_payload = order.json()
    assert order_payload["mock"] is True

    bad = org.post(
        "/api/v1/payments/online/verify",
        json={
            "internal_payment_id": order_payload["internal_payment_id"],
            "razorpay_order_id": order_payload["order_id"],
            "razorpay_payment_id": "pay_mock_1",
            "razorpay_signature": "wrong",
        },
    )
    assert bad.status_code == 400

    verified = org.post(
        "/api/v1/payments/online/verify",
        json={
            "internal_payment_id": order_payload["internal_payment_id"],
            "razorpay_order_id": order_payload["order_id"],
            "razorpay_payment_id": "pay_mock_1",
            "razorpay_signature": "mock-signature",
        },
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "success"
    assert org.ledger(student)["total_paid"] == "15000.00"


def test_receipt_available_for_successful_payment(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    payment = org.pay(student, "1000.00")

    receipt = org.get(f"/api/v1/payments/{payment['id']}/receipt")
    assert receipt.status_code == 200
    assert receipt.headers["content-type"] == "application/pdf"
    assert receipt.content.startswith(b"%PDF")
