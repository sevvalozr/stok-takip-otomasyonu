from collections.abc import Sequence
from contextlib import closing
from typing import BinaryIO
from uuid import UUID

from anyio import to_thread
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import CACHE_STALE, tenant_session
from app.imports import product_writer, sales_writer
from app.imports.files import detect_file_type, file_hash
from app.imports.report import ImportReport
from app.imports.tables import Record, parse_chunks
from app.models import DataImport, ImportKind
from app.schemas.base import PageQuery
from app.services import audit_service
from app.services.audit_service import Actor, AuditAction
from app.services.errors import ConflictError

_LOCK = text("SELECT pg_try_advisory_xact_lock(hashtextextended('import:' || :tenant_id, 0))")


class _PreviewRollback(Exception):
    """Önizlemede yapılan her şeyi geri alır."""


async def _copy(
    session: AsyncSession, table: str, columns: Sequence[str], records: list[Record]
) -> None:
    connection = await (await session.connection()).get_raw_connection()
    driver = connection.driver_connection
    assert driver is not None
    await driver.copy_records_to_table(
        table, schema_name="pg_temp", columns=columns, records=records
    )


async def _reject_repeated_sales_file(session: AsyncSession, digest: str) -> None:
    previous = await session.scalar(
        select(DataImport.created_at).where(
            DataImport.file_hash == digest,
            DataImport.kind == ImportKind.SALES,
            DataImport.created_count > 0,
        )
    )
    if previous is not None:
        raise ConflictError(
            f"Bu satış dosyası {previous:%d.%m.%Y} tarihinde zaten aktarıldı. "
            "Yalnızca eksik satırları içeren yeni bir dosya yükleyin."
        )


async def run_import(
    actor: Actor, kind: ImportKind, file: BinaryIO, file_name: str, *, dry_run: bool
) -> tuple[ImportReport, UUID | None]:
    """Geçerli satırları tek transaction'da aktarır.

    Önizleme aynı adımları çalıştırıp geri alır; bu yüzden rapor gerçek aktarımla aynıdır.
    """
    file_type = await to_thread.run_sync(detect_file_type, file)
    digest = await to_thread.run_sync(file_hash, file)
    report = ImportReport()
    data_import: DataImport | None = None
    is_products = kind is ImportKind.PRODUCTS
    writer = product_writer if is_products else sales_writer
    try:
        async with tenant_session(actor.tenant_id) as session:
            if not await session.scalar(_LOCK, {"tenant_id": str(actor.tenant_id)}):
                raise ConflictError("Firmanız için başka bir aktarım sürüyor.")
            if not is_products:
                await _reject_repeated_sales_file(session, digest)

            await session.execute(text(writer.CREATE_STAGING))
            with closing(parse_chunks(file, file_type, kind, report)) as chunks:
                while (chunk := await to_thread.run_sync(next, chunks, None)) is not None:
                    await _copy(session, f"import_{kind.value}", writer.STAGING_COLUMNS, chunk)
            if is_products:
                await product_writer.apply_products(session, actor, report)
            else:
                await sales_writer.apply_sales(session, actor, report)
            report.finish()
            if dry_run:
                raise _PreviewRollback

            data_import = DataImport(
                tenant_id=actor.tenant_id,
                user_id=actor.user_id,
                kind=kind,
                file_name=file_name,
                file_hash=digest,
                total_rows=report.total_rows,
                created_count=report.created_count,
                updated_count=report.updated_count,
                error_count=report.error_count,
            )
            session.add(data_import)
            # Satırlar SQL ile yazıldığı için değişiklik ORM'den anlaşılmaz.
            session.info[CACHE_STALE] = True
            await session.flush()
            summary = {
                "kind": kind,
                "file_name": file_name,
                "created_count": report.created_count,
                "updated_count": report.updated_count,
                "error_count": report.error_count,
            }
            audit_service.record(
                session, actor, AuditAction.DATA_IMPORT, data_import.id, new=summary
            )
    except _PreviewRollback:
        pass
    except IntegrityError as error:
        # Aktarım sürerken aynı SKU veya barkod başka bir istekle eklendi.
        raise ConflictError("Ürünler aktarım sırasında değişti. Lütfen tekrar deneyin.") from error
    return report, data_import.id if data_import else None


async def list_imports(tenant_id: UUID, page: PageQuery) -> Sequence[DataImport]:
    async with tenant_session(tenant_id) as session:
        imports = await session.scalars(
            select(DataImport)
            .order_by(DataImport.created_at.desc(), DataImport.id.desc())
            .limit(page.limit)
            .offset(page.offset)
        )
        return imports.all()
