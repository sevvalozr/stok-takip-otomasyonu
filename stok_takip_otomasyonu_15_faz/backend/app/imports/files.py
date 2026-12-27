import hashlib
import zipfile
from enum import StrEnum
from typing import BinaryIO

MAX_FILE_BYTES = 50 * 1024 * 1024
MAX_UNPACKED_BYTES = 400 * 1024 * 1024
MAX_SHARED_STRINGS_BYTES = 100 * 1024 * 1024
MAX_OTHER_PARTS_BYTES = 10 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 1000
_TEXT_CONTROLS = frozenset(b"\t\n\r")


class ImportFileError(Exception):
    """Dosyanın tamamı reddedildi; mesaj kullanıcıya gösterilir."""


class FileType(StrEnum):
    CSV = "csv"
    XLSX = "xlsx"


def _check_xlsx(file: BinaryIO) -> None:
    try:
        with zipfile.ZipFile(file) as archive:
            entries = archive.infolist()
    except (zipfile.BadZipFile, NotImplementedError, ValueError) as error:
        raise ImportFileError("Excel dosyası bozuk.") from error

    names = {entry.filename for entry in entries}
    if not {"[Content_Types].xml", "xl/workbook.xml"} <= names:
        raise ImportFileError("Dosya geçerli bir .xlsx dosyası değil.")
    if any("vbaproject" in name.lower() for name in names):
        raise ImportFileError("Makro içeren Excel dosyaları kabul edilmez.")

    # Zip bombası: okuyucu da bildirilen boyuttan fazlasını açmaz.
    sheets = sum(e.file_size for e in entries if e.filename.startswith("xl/worksheets/"))
    strings = sum(e.file_size for e in entries if e.filename == "xl/sharedStrings.xml")
    media = sum(e.file_size for e in entries if e.filename.startswith("xl/media/"))
    total = sum(e.file_size for e in entries)
    if (
        len(entries) > MAX_ARCHIVE_ENTRIES
        or total > MAX_UNPACKED_BYTES
        or strings > MAX_SHARED_STRINGS_BYTES
        or total - sheets - strings - media > MAX_OTHER_PARTS_BYTES
    ):
        raise ImportFileError("Excel dosyasının açılmış boyutu çok büyük.")


def detect_file_type(file: BinaryIO) -> FileType:
    """Türü uzantıya veya istemcinin bildirdiğine göre değil, içeriğe göre belirler."""
    file.seek(0)
    head = file.read(64 * 1024)
    file.seek(0)
    if not head:
        raise ImportFileError("Dosya boş.")
    if head.startswith(b"PK"):
        _check_xlsx(file)
        file.seek(0)
        return FileType.XLSX
    if head.startswith(b"%PDF") or any(b < 32 and b not in _TEXT_CONTROLS for b in head):
        raise ImportFileError("Yalnızca .csv ve .xlsx dosyaları kabul edilir.")
    return FileType.CSV


def file_hash(file: BinaryIO) -> str:
    file.seek(0)
    digest = hashlib.sha256()
    while chunk := file.read(1024 * 1024):
        digest.update(chunk)
    file.seek(0)
    return digest.hexdigest()
