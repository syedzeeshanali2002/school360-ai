from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.deps import TenantScope
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.tenant import Branch, School


def scoped_tenant(scope: TenantScope) -> uuid.UUID:
    return scope.assert_tenant()


def get_school(db: Session, scope: TenantScope, school_id: uuid.UUID) -> School:
    tenant_id = scoped_tenant(scope)
    school = db.get(School, school_id)
    if school is None or school.tenant_id != tenant_id:
        raise NotFoundError("School")
    if scope.school_id and not scope.is_super_admin and school.id != scope.school_id:
        # branch/user scoped users can only see their own school
        if scope.branch_ids is not None:
            raise ForbiddenError("You do not have access to this school")
    return school


def get_branch(db: Session, scope: TenantScope, branch_id: uuid.UUID) -> Branch:
    tenant_id = scoped_tenant(scope)
    branch = db.get(Branch, branch_id)
    if branch is None or branch.tenant_id != tenant_id:
        raise NotFoundError("Branch")
    if not scope.branch_allowed(branch.id):
        raise ForbiddenError("You do not have access to this branch")
    return branch


def apply_branch_scope(stmt, scope: TenantScope, column):
    if scope.branch_ids is not None:
        stmt = stmt.where(column.in_(scope.branch_ids))
    return stmt
