from __future__ import annotations

from tests.helpers import create_org


def _prepare(client):
    org = create_org(client)
    student = org.student()
    org.assign(student, org.structure())
    org.pay(student, "10000.00")
    return org, student


def test_student_fee_report_csv(client):
    org, student = _prepare(client)
    response = org.get(
        "/api/v1/reports/student_fees",
        params={"school_id": org.school["id"], "fmt": "csv"},
    )
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "attachment" in response.headers["content-disposition"]
    text = response.content.decode()
    assert "Admission No" in text
    assert student["admission_no"] in text


def test_student_fee_report_xlsx(client):
    org, _ = _prepare(client)
    response = org.get(
        "/api/v1/reports/student_fees",
        params={"school_id": org.school["id"], "fmt": "xlsx"},
    )
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]
    assert response.content.startswith(b"PK")


def test_student_fee_report_pdf(client):
    org, _ = _prepare(client)
    response = org.get(
        "/api/v1/reports/student_fees",
        params={"school_id": org.school["id"], "fmt": "pdf"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_unknown_report_kind_is_rejected(client):
    org, _ = _prepare(client)
    response = org.get(
        "/api/v1/reports/not_a_report",
        params={"school_id": org.school["id"], "fmt": "csv"},
    )
    assert response.status_code == 422
