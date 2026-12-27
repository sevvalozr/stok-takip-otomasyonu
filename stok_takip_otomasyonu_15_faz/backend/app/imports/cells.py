import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal

from app.core.clock import today

_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")
_THOUSANDS = re.compile(r"-?\d{1,3}(?:\.\d{3})+")
_FORMULA_PREFIX = re.compile(r"^[=+\-@\s]*[=+\-@]\s*")
_MAX_NUMBER = Decimal(10) ** 11
_FIRST_DATE = date(2000, 1, 1)


class CellError(Exception):
    """Hücre geçersiz; mesaj satır raporunda gösterilir."""


def is_empty(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _plain(value: object) -> str:
    # Excel sayıları: 8690000000001.0 biçimindeki barkod tam sayıya çevrilir.
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        # Excel hesaplarındaki 12.299999999999999 gibi kayan nokta artıkları giderilir.
        return format(Decimal(repr(round(value, 9))), "f")
    return str(value).strip()


def parse_text(value: object, max_length: int) -> tuple[str, bool]:
    """(metin, formül öneki temizlendi mi) döndürür."""
    text = _plain(value)
    if "\ufffd" in text or any(unicodedata.category(c) in ("Cc", "Cs") for c in text):
        raise CellError("Geçersiz karakter içeriyor")
    cleaned = _FORMULA_PREFIX.sub("", text)
    if not cleaned:
        raise CellError("Geçerli bir metin değil")
    if len(cleaned) > max_length:
        raise CellError(f"En fazla {max_length} karakter olabilir")
    return cleaned, cleaned != text


def parse_number(value: object, places: int, *, allow_zero: bool = True) -> Decimal:
    if isinstance(value, bool | date):
        raise CellError("Sayı değil")
    text = _plain(value)
    if isinstance(value, str) and _THOUSANDS.fullmatch(text):
        raise CellError("Belirsiz sayı: binlik ayırıcı kullanmayın, ondalık için virgül kullanın")
    if not _NUMBER.fullmatch(text):
        raise CellError("Sayı değil")
    number = Decimal(text.replace(",", "."))
    if number < 0:
        raise CellError("Negatif olamaz")
    if number == 0 and not allow_zero:
        raise CellError("Sıfırdan büyük olmalı")
    if number >= _MAX_NUMBER:
        raise CellError("Çok büyük")
    if number != round(number, places):
        raise CellError(f"En fazla {places} ondalık basamak olabilir")
    return number


def parse_date(value: object) -> date:
    if isinstance(value, datetime):
        parsed = value.date()
    elif isinstance(value, date):
        parsed = value
    else:
        text = _plain(value)
        try:
            pattern = "%d.%m.%Y" if "." in text else "%Y-%m-%d"
            parsed = datetime.strptime(text, pattern).date()
        except ValueError:
            raise CellError("Tarih GG.AA.YYYY veya YYYY-AA-GG biçiminde olmalı") from None
    if parsed > today():
        raise CellError("Gelecek tarih olamaz")
    if parsed < _FIRST_DATE:
        raise CellError("2000 yılından önce olamaz")
    return parsed
