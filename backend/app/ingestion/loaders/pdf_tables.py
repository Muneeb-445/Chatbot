"""Read tables from PDF pages with pdfplumber.

pdfplumber needs far more CPU time than reading plain text, so the PDF loader only uses it
on pages whose drawn lines form a grid.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pdfplumber

Row = list[str]

_MAX_COLUMN_NAME = 80  # characters; longer cells in the first row are data


@dataclass
class Table:
    left: float
    top: float  # measured from the top of the page
    right: float
    bottom: float
    rows: list[Row]


class TableReader:
    """Opens the PDF only when the first table page is read."""

    def __init__(self, path: Path):
        self._path = path
        self._pdf: pdfplumber.PDF | None = None

    def read(self, page_index: int) -> list[Table]:
        if self._pdf is None:
            self._pdf = pdfplumber.open(self._path)
        page = self._pdf.pages[page_index]
        try:
            tables = []
            for found in page.find_tables():
                rows = [[_tidy(cell) for cell in row] for row in found.extract()]
                rows = [row for row in rows if any(row)]
                # Anything smaller is usually a text box or highlighted text
                if sum(_filled(row) >= 2 for row in rows) >= 2:
                    tables.append(Table(*found.bbox, rows))
            return sorted(tables, key=lambda table: table.top)
        finally:
            page.close()  # free the page's memory

    def close(self) -> None:
        if self._pdf is not None:
            self._pdf.close()


def _tidy(cell: str | None) -> str:
    # A bullet would start a new paragraph and separate the text from its row
    return " ".join((cell or "").replace("•", "-").split())


def _filled(row: Row) -> int:
    return sum(map(bool, row))


def split_header(rows: list[Row], previous_header: Row | None) -> tuple[list[str], Row, list[Row]]:
    """Return (title lines, column names, data rows).

    previous_header is given when the table may continue from the page before.
    """
    titles: list[str] = []
    rows = list(rows)
    while len(rows) > 1 and _filled(rows[0]) == 1:  # a title across all columns
        titles.append("".join(rows.pop(0)))
    if previous_header and len(previous_header) == len(rows[0]):
        return titles, previous_header, rows[1:] if rows[0] == previous_header else rows
    if max(map(len, rows[0])) > _MAX_COLUMN_NAME:
        return titles, [""] * len(rows[0]), rows
    if len(rows) > 2 and _is_second_header(rows[0], rows[1]):
        return titles, _combine_headers(rows[0], rows[1]), rows[2:]
    return titles, rows[0], rows[1:]


def _is_second_header(first: Row, second: Row) -> bool:
    """Whether the second row names parts of a wide column: "Time frame" -> "short", "long"."""
    return (
        bool(first[0])
        and not second[0]
        and any(below and not above for above, below in zip(first, second))
        and max(map(len, second)) <= 20
    )


def _combine_headers(first: Row, second: Row) -> Row:
    names: Row = []
    wide = ""
    for above, below in zip(first, second):
        wide = above or wide
        names.append(f"{wide} {below}" if below else above)
    return names


def row_text(header: Row, row: Row) -> str:
    """Write a row with its column names. Empty cells are left out."""
    if _filled(row) == 1:  # the title of the rows below it
        return "".join(row)
    return " | ".join(
        f"{name}: {cell}" if name and name != cell else cell
        for name, cell in zip(header, row)
        if cell
    )
