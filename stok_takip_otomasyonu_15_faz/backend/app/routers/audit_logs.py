from typing import Annotated

from fastapi import APIRouter, Query

from app.auth.dependencies import AdminUser
from app.core.pagination import Page
from app.schemas.audit_logs import AuditLogQuery, AuditLogResponse
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("")
async def list_audit_logs(
    admin: AdminUser, query: Annotated[AuditLogQuery, Query()]
) -> Page[AuditLogResponse]:
    logs, next_cursor = await audit_service.list_audit_logs(admin.tenant_id, query)
    items = [AuditLogResponse.model_validate(log) for log in logs]
    return Page(items=items, next_cursor=next_cursor)
