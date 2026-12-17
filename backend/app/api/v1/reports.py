from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.v1._common import scoped_tenant
from app.core.deps import TenantScope, get_scope, require_permissions
from app.core.exceptions import ValidationAppError
from app.db.session import get_db
from app.services import report_service

router = APIRouter()

REPORT_KINDS = {
    "student_fees",
    "outstanding",
    "payments",
    "expenses",
    "revenue",
    "branch_summary",
    "leads",
}


@router.get("/reports/{kind}")
def download_report(
    kind: str,
    fmt: str = Query("csv", pattern="^(csv|xlsx|pdf)$"),
    school_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    _=Depends(require_permissions("report:read")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    if kind not in REPORT_KINDS:
        raise ValidationAppError(f"Unknown report kind. Choose from {sorted(REPORT_KINDS)}")
    content, filename, media_type = report_service.generate_report(
        db,
        kind=kind,
        fmt=fmt,
        tenant_id=scoped_tenant(scope),
        school_id=school_id or scope.school_id,
        branch_id=branch_id,
        date_from=date_from,
        date_to=date_to,
    )
    return StreamingResponse(
        iter([content]),
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
