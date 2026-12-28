"""Tüm günlük satırları yazılmadan önce gizli ve kişisel değerlerden arındırılır."""

import logging
import re
from typing import Any

HIDDEN = "[gizli]"
_SECRET_NAMES = (
    r"password|passwd|parola|secret|token|authorization|cookie|api[_-]?key|passphrase|dsn"
)
_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    # postgresql://kullanıcı:parola@sunucu
    (re.compile(r"(\w+://[^\s:/@]*):[^\s@/]+@"), rf"\1:{HIDDEN}@"),
    (re.compile(r"\b(Bearer|Basic)\s+[\w.~+/=-]+", re.IGNORECASE), rf"\1 {HIDDEN}"),
    # JWT
    (re.compile(r"\beyJ[\w-]+\.[\w-]+(?:\.[\w-]*)?"), HIDDEN),
    # parola=..., "token": "..."
    (
        re.compile(
            rf"""(?i)([\w-]*(?:{_SECRET_NAMES})[\w-]*["']?\s*[=:]\s*)(?!\[gizli\])"""
            r"""("[^"]*"|'[^']*'|[^\s,;&}}\])]+)"""
        ),
        rf"\1{HIDDEN}",
    ),
    (re.compile(r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+"), "[e-posta]"),
)


def mask(text: str) -> str:
    for pattern, replacement in _RULES:
        text = pattern.sub(replacement, text)
    return text


class MaskingFormatter(logging.Formatter):
    """Hata izleri dahil, satırın son halini maskeler."""

    def format(self, record: logging.LogRecord) -> str:
        return mask(super().format(record))


LOG_CONFIG: dict[str, Any] = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "masked": {
            "()": "app.core.logs.MaskingFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "masked",
            "stream": "ext://sys.stdout",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"uvicorn": {"level": "INFO"}, "httpx": {"level": "WARNING"}},
}
