import codecs
import csv
import io
import zlib
from collections.abc import Generator
from contextlib import closing
from typing import BinaryIO
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from defusedxml import DefusedXmlException
from openpyxl import load_workbook

from app.imports.files import FileType, ImportFileError

Row = tuple[int, tuple[object, ...]]
MAX_ROWS = 500_000
_MAX_SHEET_LINES = 1_048_576  # Excel'in kendi sınırı
_MAX_COLUMNS = 50


def _encoding(file: BinaryIO) -> str:
    """UTF-8 değilse Türkçe Windows kod sayfası (Excel'in eski CSV biçimi) varsayılır."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        while chunk := file.read(1024 * 1024):
            decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError:
        return "cp1254"
    finally:
        file.seek(0)
    return "utf-8-sig"


def _read_csv(file: BinaryIO) -> Generator[Row]:
    text = io.TextIOWrapper(file, encoding=_encoding(file), errors="replace", newline="")
    try:
        header = text.readline(64 * 1024)
        delimiter = max(";,\t", key=header.count)
        text.seek(0)
        reader = csv.reader(text, delimiter=delimiter)
        for values in reader:
            yield reader.line_num, tuple(values)
    except csv.Error as error:
        raise ImportFileError(f"CSV dosyası okunamadı (satır {reader.line_num}).") from error
    finally:
        text.detach()


def _read_xlsx(file: BinaryIO) -> Generator[Row]:
    try:
        # data_only: formül hücrelerinin kendisi değil, kayıtlı sonucu okunur.
        workbook = load_workbook(file, read_only=True, data_only=True, keep_links=False)
        try:
            sheet = workbook.worksheets[0]
            # Dosyanın bildirdiği boyuta güvenilmez.
            sheet.reset_dimensions()
            for line, values in enumerate(sheet.iter_rows(values_only=True), start=1):
                # Küçük bir dosya sahte satır/sütun numarasıyla milyarlarca boş hücre bildirebilir.
                if line > _MAX_SHEET_LINES:
                    raise ImportFileError("Excel sayfasında çok fazla satır var.")
                if len(values) > _MAX_COLUMNS:
                    raise ImportFileError(
                        f"Excel sayfası en fazla {_MAX_COLUMNS} sütun içerebilir."
                    )
                yield line, values
        finally:
            workbook.close()
    except (
        DefusedXmlException,
        ParseError,
        BadZipFile,
        zlib.error,
        RuntimeError,
        OverflowError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        AttributeError,
        EOFError,
    ) as error:
        raise ImportFileError("Excel dosyası okunamadı.") from error


def read_rows(file: BinaryIO, file_type: FileType) -> Generator[Row]:
    """(satır numarası, hücreler) üretir; boş satırları atlar, dosyayı belleğe almaz."""
    count = 0
    source = _read_csv(file) if file_type is FileType.CSV else _read_xlsx(file)
    with closing(source):
        for line, values in source:
            if all(value is None or value == "" for value in values):
                continue
            count += 1
            if count > MAX_ROWS + 1:  # başlık satırı dahil
                raise ImportFileError(f"Dosya en fazla {MAX_ROWS} satır içerebilir.")
            yield line, values
