import base64
import binascii
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter, ValidationError
from pydantic_core import to_json
from sqlalchemy import Select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.schemas.base import StrictRequest


class InvalidCursorError(Exception):
    pass


class CursorQuery(StrictRequest):
    limit: int = Field(default=50, ge=1, le=100)
    cursor: str | None = Field(
        default=None, max_length=300, description="Önceki yanıttaki `next_cursor`"
    )


class Page[T](BaseModel):
    """`next_cursor` boşsa başka sayfa yoktur."""

    items: list[T]
    next_cursor: str | None


def encode_cursor(values: Sequence[object]) -> str:
    return base64.urlsafe_b64encode(to_json(values)).decode().rstrip("=")


def decode_cursor(cursor: str, types: Sequence[type]) -> tuple[Any, ...]:
    """İmleç istemciden gelir: tür denetiminden geçmeden sorguya girmez."""
    fields = tuple(AwareDatetime if item is datetime else item for item in types)
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        values: tuple[Any, ...] = TypeAdapter(tuple[fields]).validate_json(raw)  # type: ignore[valid-type]
        return tuple(v.astimezone(UTC) if isinstance(v, datetime) else v for v in values)
    except (binascii.Error, ValueError, ValidationError, OverflowError) as error:
        raise InvalidCursorError from error


async def fetch_page[T](
    session: AsyncSession,
    statement: Select[T],
    query: CursorQuery,
    order_by: Sequence[InstrumentedAttribute[Any]],
    *,
    descending: bool = True,
) -> tuple[Sequence[T], str | None]:
    """Son görülen satırdan devam eder; `order_by` benzersiz bir sütunla bitmelidir."""
    if query.cursor is not None:
        values = decode_cursor(query.cursor, [column.type.python_type for column in order_by])
        position = tuple_(*order_by)
        statement = statement.where(position < values if descending else position > values)
    ordering = [column.desc() if descending else column.asc() for column in order_by]
    rows = (await session.scalars(statement.order_by(*ordering).limit(query.limit + 1))).all()
    items = rows[: query.limit]
    if len(rows) <= query.limit:
        return items, None
    return items, encode_cursor([getattr(items[-1], column.key) for column in order_by])
