from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1._common import scoped_tenant
from app.core.audit import record_audit
from app.core.deps import TenantScope, get_current_user, get_scope, require_permissions
from app.core.exceptions import ValidationAppError
from app.db.session import get_db
from app.models.audit import AIQueryLog
from app.models.user import User
from app.schemas.ai import AskRequest, AskResponse
from app.services import ai_service

router = APIRouter()


@router.post("/ai/ask", response_model=AskResponse)
def ask_finance(
    payload: AskRequest,
    user: User = Depends(require_permissions("ai:finance")),
    scope: TenantScope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    tenant_id = scoped_tenant(scope)
    school_id = payload.school_id or scope.school_id
    if school_id is None:
        raise ValidationAppError("school_id is required for AI analysis")
    if scope.branch_ids is not None and payload.branch_id and payload.branch_id not in scope.branch_ids:
        raise ValidationAppError("You do not have access to this branch")
    started = time.perf_counter()
    result = ai_service.ask(
        db, tenant_id=tenant_id, school_id=school_id, question=payload.question, branch_id=payload.branch_id
    )
    latency_ms = int((time.perf_counter() - started) * 1000)
    log = AIQueryLog(
        tenant_id=tenant_id,
        school_id=school_id,
        user_id=user.id,
        question=payload.question,
        intent=result["intent"],
        params={
            "branch_id": str(payload.branch_id) if payload.branch_id else None,
            "date_from": payload.date_from.isoformat() if payload.date_from else None,
            "date_to": payload.date_to.isoformat() if payload.date_to else None,
        },
        answer=result["answer"],
        data=result["data"],
        provider=result["provider"],
        latency_ms=latency_ms,
    )
    db.add(log)
    record_audit(db, user=user, action="ai.ask", entity_type="ai_query", entity_id=log.id, after={"intent": result["intent"]})
    db.commit()
    return AskResponse(**result)
