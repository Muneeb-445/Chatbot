"""PDF validation and text extraction.

PDFium reads the text of every page, using little CPU time. Slower tools run only on the
pages that need them: pdfplumber for tables and OCR for scans.

PDFium is not thread-safe: load one PDF at a time.
"""

from __future__ import annotations

import ctypes
import io
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from pypdf import PasswordType, PdfReader

from app.core.config import get_settings
from app.ingestion.loaders.base import LoadedDocument
from app.ingestion.loaders.pdf_tables import Row, Table, TableReader, row_text, split_header
from app.integrations import ocr

_HEADING_SCALE = 1.08  # headings are at least this much larger than normal text
_MAX_HEADING_WORDS = 15
_NUMBERED_HEADING = re.compile(r"\d+(?:\.\d+)+\.?\s+[^\W\d_]")
_MIN_GRID_LINES = 3  # in each direction, including the outer border
_MAX_SCAN_CHARS = 25  # a scan may still have a little real text, such as a page number
_MIN_SCAN_AREA = 0.4  # part of the page covered by images
_OCR_DPI = 150
_DARK = 160  # gray level, from 0 (black) to 255 (white)
_MIN_DARK_PIXELS = 20  # at 72 DPI; fewer means that nothing is written on the page


@dataclass
class _Line:
    text: str
    size: float
    bold: bool
    x: float
    y: float  # measured from the top of the page


def has_pdf_signature(content: bytes) -> bool:
    return content.startswith(b"%PDF-")


def is_readable_pdf(content: bytes) -> bool:
    try:
        PdfReader(io.BytesIO(content))
    except Exception:
        return False
    return True


def needs_password(content: bytes) -> bool:
    """Whether a readable PDF can only be opened with a password."""
    reader = PdfReader(io.BytesIO(content))
    return reader.is_encrypted and reader.decrypt("") == PasswordType.NOT_DECRYPTED


def load_pdf(path: Path) -> LoadedDocument:
    """Extract the text of every page, with headings and tables marked."""
    max_ocr_pages = get_settings().MAX_OCR_PAGES
    pdf = pdfium.PdfDocument(path)
    tables = TableReader(path)
    try:
        page_lines: list[list[_Line]] = []
        page_tables: list[list[Table]] = []
        scans: dict[int, str] = {}  # page index -> OCR text
        for index in range(len(pdf)):
            page = pdf[index]
            page_lines.append(_read_lines(page))
            if _is_scan(page, page_lines[-1]):
                use_ocr = len(scans) < max_ocr_pages
                scans[index] = _read_scan(page) if use_ocr else ""
                page_tables.append([])
            else:
                page_tables.append(tables.read(index) if _has_grid(page) else [])
            page.close()
    finally:
        tables.close()
        pdf.close()

    body_size, body_bold = _body_style(page_lines)
    pages = []
    header: Row | None = None  # column names of a table that may continue on the next page
    for lines, found in zip(page_lines, page_tables):
        text, header = _page_text(lines, found, header, body_size, body_bold)
        pages.append(text)
    for index, text in scans.items():
        pages[index] = f"{pages[index]}\n{text}".strip()
    return LoadedDocument(
        page_count=len(pages),
        pages=pages,
        unreadable_pages=[index + 1 for index, text in scans.items() if not text],
    )


def _is_scan(page: pdfium.PdfPage, lines: list[_Line]) -> bool:
    """Whether a page is mostly images, with almost no text of its own."""
    if sum(len(line.text) for line in lines) > _MAX_SCAN_CHARS:
        return False
    covered = 0.0
    for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE]):
        left, bottom, right, top = image.get_bounds()
        covered += (right - left) * (top - bottom)
    if covered < page.get_width() * page.get_height() * _MIN_SCAN_AREA:
        return False
    return not _is_blank(page)


def _is_blank(page: pdfium.PdfPage) -> bool:
    """Whether a page is empty or only has a pale background picture."""
    bitmap = page.render(scale=min(1, 1500 / max(page.get_width(), page.get_height())))
    try:
        histogram = bitmap.to_pil().convert("L").histogram()
    finally:
        bitmap.close()
    return sum(histogram[:_DARK]) < _MIN_DARK_PIXELS


def _read_scan(page: pdfium.PdfPage) -> str:
    # Very large pages are rendered smaller, so they cannot use up the memory
    scale = min(_OCR_DPI / 72, 2500 / max(page.get_width(), page.get_height()))
    bitmap = page.render(scale=scale)
    try:
        return ocr.read_text(bitmap.to_pil())
    finally:
        bitmap.close()


def _read_lines(page: pdfium.PdfPage) -> list[_Line]:
    text_page = page.get_textpage()
    height = page.get_height()
    lines: list[_Line] = []
    codes: list[int] = []
    visible: list[int] = []  # positions of characters that are not spaces
    count = text_page.count_chars()
    for i in range(count + 1):
        code = pdfium_c.FPDFText_GetUnicode(text_page, i) if i < count else 10
        if code not in (10, 13):
            codes.append(code)
            if code > 32:
                visible.append(i)
            continue
        if visible:
            lines.append(_make_line(text_page, codes, visible, height))
        codes, visible = [], []
    text_page.close()
    return lines


def _make_line(text_page, codes: list[int], visible: list[int], height: float) -> _Line:
    # PDFium returns UTF-16 code units
    text = b"".join((code & 0xFFFF).to_bytes(2, "little") for code in codes)
    middle = visible[len(visible) // 2]
    box = pdfium_c.FS_RECTF()
    pdfium_c.FPDFText_GetLooseCharBox(text_page, middle, box)
    matrix = pdfium_c.FS_MATRIX()
    pdfium_c.FPDFText_GetMatrix(text_page, middle, matrix)
    scale = (matrix.c**2 + matrix.d**2) ** 0.5
    return _Line(
        # PDFium marks a word split across lines with \x02; the cleaner joins such words
        text=text.decode("utf-16-le", "replace").strip().replace("\x02", "-\n"),
        size=round(pdfium_c.FPDFText_GetFontSize(text_page, middle) * scale, 1),
        bold=_is_bold(text_page, visible[0]) and _is_bold(text_page, visible[-1]),
        x=(box.left + box.right) / 2,
        y=height - (box.top + box.bottom) / 2,
    )


def _is_bold(text_page, index: int) -> bool:
    name = ctypes.create_string_buffer(128)
    flags = ctypes.c_int()
    pdfium_c.FPDFText_GetFontInfo(text_page, index, name, len(name), flags)
    return b"bold" in name.value.lower()


def _has_grid(page: pdfium.PdfPage) -> bool:
    """Whether drawn lines or boxes could form a table with several rows and columns."""
    rows, columns = set(), set()
    for item in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_PATH]):
        left, bottom, right, top = item.get_bounds()
        if right - left > 15:
            rows |= {round(bottom / 3), round(top / 3)}
        if top - bottom > 8:
            columns |= {round(left / 3), round(right / 3)}
    return len(rows) >= _MIN_GRID_LINES and len(columns) >= _MIN_GRID_LINES


def _body_style(page_lines: list[list[_Line]]) -> tuple[float, bool]:
    """Return the size and boldness that most of the text has."""
    styles: Counter = Counter()
    for lines in page_lines:
        for line in lines:
            styles[line.size, line.bold] += len(line.text)
    return styles.most_common(1)[0][0] if styles else (0.0, False)


def _is_heading(line: _Line, body_size: float, body_bold: bool) -> bool:
    words = line.text.split()
    if len(words) > _MAX_HEADING_WORDS or line.text[-1] in ".,;" or "...." in line.text:
        return False
    if not re.search(r"[^\W\d_]{2}", line.text):
        return False
    return (
        line.size >= body_size * _HEADING_SCALE
        or (line.bold and not body_bold and line.size >= body_size)
        or (line.text.isupper() and line.size > body_size)
        or bool(_NUMBERED_HEADING.match(line.text))
    )


def _page_text(
    lines: list[_Line],
    tables: list[Table],
    header: Row | None,
    body_size: float,
    body_bold: bool,
) -> tuple[str, Row | None]:
    """Write a page as text. Also returns the column names of a table at its end."""
    owners = [_owner(line, tables) for line in lines]
    written: set[int] = set()
    output: list[str] = []
    last_header: Row | None = None
    previous: _Line | None = None  # the line before, when it was a heading
    for position, (line, owner) in enumerate(zip(lines, owners)):
        if owner is not None:
            previous = None
            if owner not in written:
                written.add(owner)
                titles, last_header, rows = split_header(
                    tables[owner].rows, header if position == 0 else None
                )
                output += ["", *titles]
                for row in rows:
                    output += ["", row_text(last_header, row)]
                output.append("")
            continue
        last_header = None
        if _is_heading(line, body_size, body_bold):
            if previous and (previous.size, previous.bold) == (line.size, line.bold):
                output[-1] += f" {line.text}"  # a heading over several lines
            else:
                output.append(f"# {line.text}")
            previous = line
        else:
            output.append(line.text)
            previous = None
    return "\n".join(output), last_header


def _owner(line: _Line, tables: list[Table]) -> int | None:
    """Return the position of the table that contains a line."""
    for i, table in enumerate(tables):
        if table.left <= line.x <= table.right and table.top <= line.y <= table.bottom:
            return i
    return None
