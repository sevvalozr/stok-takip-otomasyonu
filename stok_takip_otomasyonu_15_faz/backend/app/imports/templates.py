import csv
import io

from openpyxl import Workbook

from app.imports.files import FileType
from app.imports.tables import COLUMNS
from app.models import ImportKind


def build_template(kind: ImportKind, file_type: FileType) -> bytes:
    """Başlık ve bir örnek satır içeren şablon; Türkçe Excel'de doğrudan açılır."""
    rows = [
        [column.header for column in COLUMNS[kind]],
        [column.example for column in COLUMNS[kind]],
    ]
    if file_type is FileType.CSV:
        text = io.StringIO()
        csv.writer(text, delimiter=";").writerows(rows)
        return text.getvalue().encode("utf-8-sig")
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(kind.value)
    for row in rows:
        sheet.append(row)
    output = io.BytesIO()
    workbook.save(output)
    return output.getvalue()
