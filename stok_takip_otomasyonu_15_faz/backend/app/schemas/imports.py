from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models import ImportKind
from app.schemas.base import StrictRequest


class ImportQuery(StrictRequest):
    dry_run: bool = False


class IssueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int
    column: str
    message: str


class ImportReportResponse(BaseModel):
    """`errors` ve `warnings` ilk 1.000 kaydı içerir; sayılar tamdır."""

    model_config = ConfigDict(from_attributes=True)

    import_id: UUID | None = None
    dry_run: bool = False
    total_rows: int
    created_count: int
    updated_count: int
    unchanged_count: int
    error_count: int
    warning_count: int
    errors: list[IssueResponse]
    warnings: list[IssueResponse]


class DataImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: ImportKind
    file_name: str
    user_id: UUID
    total_rows: int
    created_count: int
    updated_count: int
    error_count: int
    created_at: datetime
