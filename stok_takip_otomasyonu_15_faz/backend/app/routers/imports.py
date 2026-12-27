import unicodedata
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from starlette.datastructures import UploadFile

from app.auth.dependencies import StockEditor
from app.core.rate_limit import IMPORT_LIMIT, enforce_limit
from app.imports.files import MAX_FILE_BYTES, FileType, ImportFileError
from app.imports.templates import build_template
from app.models import ImportKind
from app.schemas.base import PageQuery
from app.schemas.imports import DataImportResponse, ImportQuery, ImportReportResponse
from app.services import import_service

router = APIRouter(prefix="/imports", tags=["imports"])

_MEDIA_TYPES = {
    FileType.CSV: "text/csv; charset=utf-8",
    FileType.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
_UPLOAD_SCHEMA: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file"],
                    "properties": {"file": {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


def _display_name(name: str | None) -> str:
    printable = "".join(c for c in name or "" if unicodedata.category(c)[0] != "C")
    return printable[-255:] or "adsiz"


@router.get("/templates/{kind}.{file_type}")
async def download_template(user: StockEditor, kind: ImportKind, file_type: FileType) -> Response:
    return Response(
        build_template(kind, file_type),
        media_type=_MEDIA_TYPES[file_type],
        headers={"Content-Disposition": f'attachment; filename="{kind}-sablon.{file_type}"'},
    )


@router.post("/{kind}", openapi_extra=_UPLOAD_SCHEMA)
async def import_file(
    request: Request, user: StockEditor, kind: ImportKind, query: Annotated[ImportQuery, Query()]
) -> ImportReportResponse:
    # Gövde parametre olarak tanımlanmaz: FastAPI onu yetki denetiminden önce okurdu.
    await enforce_limit("import", str(user.user_id), IMPORT_LIMIT)
    async with request.form(max_files=1, max_fields=0) as form:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, "`file` alanında bir dosya gönderin."
            )
        if upload.size is None or upload.size > MAX_FILE_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "Dosya en fazla 50 MB olabilir.")
        try:
            report, import_id = await import_service.run_import(
                user.actor,
                kind,
                upload.file,
                _display_name(upload.filename),
                dry_run=query.dry_run,
            )
        except ImportFileError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
    response = ImportReportResponse.model_validate(report)
    return response.model_copy(update={"import_id": import_id, "dry_run": query.dry_run})


@router.get("")
async def list_imports(
    user: StockEditor, page: Annotated[PageQuery, Query()]
) -> list[DataImportResponse]:
    imports = await import_service.list_imports(user.tenant_id, page)
    return [DataImportResponse.model_validate(item) for item in imports]
