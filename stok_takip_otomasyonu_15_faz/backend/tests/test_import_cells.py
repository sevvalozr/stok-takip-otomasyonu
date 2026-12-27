from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.imports.cells import CellError, parse_date, parse_number, parse_text


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("12,50", "12.50"),
        ("12.5", "12.5"),
        (" 7 ", "7"),
        (3, "3"),
        (12.5, "12.5"),
        (12.299999999999999, "12.3"),
        ("1234,5", "1234.5"),
    ],
)
def test_parse_number(value: object, expected: str) -> None:
    assert parse_number(value, 3) == Decimal(expected)


@pytest.mark.parametrize(
    "value",
    [
        "1.234",
        "1.234,50",
        "1,234.5",
        "-1",
        "abc",
        "=1+1",
        "1e5",
        "NaN",
        "0,0001",
        10**11,
        True,
        "٣٫٥",
    ],
)
def test_invalid_number(value: object) -> None:
    with pytest.raises(CellError):
        parse_number(value, 3)


def test_parse_date() -> None:
    expected = date(2025, 12, 31)
    valid: list[object] = ["31.12.2025", "2025-12-31", datetime(2025, 12, 31, 10), expected]
    future = date.today() + timedelta(days=2)
    invalid: list[object] = ["31.02.2025", "12/31/2025", 45000, "1999-12-31", future]
    for value in valid:
        assert parse_date(value) == expected
    for value in invalid:
        with pytest.raises(CellError):
            parse_date(value)


@pytest.mark.parametrize(
    "value", ["=SUM(A1)", "+SUM(A1)", "-SUM(A1)", "@SUM(A1)", "\t=SUM(A1)", "=-+@ SUM(A1)"]
)
def test_formula_prefix_is_removed(value: str) -> None:
    assert parse_text(value, 50) == ("SUM(A1)", True)


def test_parse_text() -> None:
    assert parse_text(" A-1 = B ", 50) == ("A-1 = B", False)
    assert parse_text(8690000000001.0, 50) == ("8690000000001", False)
    for value in ("==", "a\x00b", "x" * 51, "a\ufffd"):
        with pytest.raises(CellError):
            parse_text(value, 50)
