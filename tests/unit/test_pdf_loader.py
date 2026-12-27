"""PDF extraction: reading order, headings, tables, scans, and passwords."""

import io

import pytest
from helpers import make_pdf, make_scan, make_simple_pdf, pdf_text
from pypdf import PdfReader, PdfWriter

from app.core.config import get_settings
from app.ingestion.loaders import pdf as pdf_loader
from app.ingestion.loaders.pdf_tables import row_text, split_header

BODY = "".join(pdf_text(72, 600 - 14 * i, f"Normal text on line {i} of this page.") for i in range(8))


@pytest.fixture()
def load(tmp_path):
    def _load(content: bytes):
        path = tmp_path / "file.pdf"
        path.write_bytes(content)
        return pdf_loader.load_pdf(path)

    return _load


@pytest.fixture()
def fake_ocr(monkeypatch):
    """Replace the slow OCR models. Returns the list of images they were given."""
    images = []

    def read_text(image):
        images.append(image)
        return f"scanned text {len(images)}"

    monkeypatch.setattr(pdf_loader.ocr, "read_text", read_text)
    return images


def _grid(rows: list[list[str]], top: int = 700, row_height: int = 20, width: int = 110) -> str:
    height, total = row_height * len(rows), width * len(rows[0])
    lines = [f"72 {top - row_height * i} m {72 + total} {top - row_height * i} l S\n" for i in range(len(rows) + 1)]
    lines += [f"{72 + width * i} {top} m {72 + width * i} {top - height} l S\n" for i in range(len(rows[0]) + 1)]
    cells = [
        pdf_text(76 + width * c, top - row_height * r - 14, cell)
        for r, row in enumerate(rows)
        for c, cell in enumerate(row)
        if cell
    ]
    return "".join(lines + cells)


def test_headings_are_found_by_size_boldness_and_number(load):
    page = (
        pdf_text(72, 720, "Refund Policy", size=16)
        + pdf_text(72, 690, "Who can ask", bold=True)
        + pdf_text(72, 660, "2.1 Time limits")
        + BODY
    )

    lines = load(make_pdf([page])).pages[0].split("\n")

    assert lines[:4] == [
        "# Refund Policy",
        "# Who can ask",
        "# 2.1 Time limits",
        "Normal text on line 0 of this page.",
    ]


def test_columns_are_read_one_after_the_other(load):
    left = "".join(pdf_text(72, 700 - 14 * i, f"left {i}") for i in range(3))
    right = "".join(pdf_text(320, 700 - 14 * i, f"right {i}") for i in range(3))

    text = load(make_pdf([left + right])).pages[0]

    assert text.split() == "left 0 left 1 left 2 right 0 right 1 right 2".split()


def test_table_rows_keep_their_column_names_and_position(load):
    table = _grid([["Plan", "Price", "Support"], ["Basic", "$10", ""], ["Pro", "$25", "Email"]])
    page = pdf_text(72, 740, "Our prices are below.") + table + BODY

    text = load(make_pdf([page])).pages[0]

    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    assert paragraphs[0].strip() == "Our prices are below."
    assert [p.strip() for p in paragraphs[1:3]] == [
        "Plan: Basic | Price: $10",
        "Plan: Pro | Price: $25 | Support: Email",
    ]
    assert paragraphs[3].strip().startswith("Normal text on line 0")
    assert text.count("Basic") == 1


def test_table_continued_on_the_next_page_keeps_its_column_names(load):
    first = _grid([["Plan", "Price"], ["Basic", "$10"]])
    second = _grid([["Team", "$60"], ["Large", "$90"]])

    text = load(make_pdf([BODY.replace("600", "760") + first, second])).pages[1]

    assert "Plan: Team | Price: $60" in text
    assert "Plan: Large | Price: $90" in text


def test_pages_without_a_grid_do_not_use_the_slow_table_reader(load, monkeypatch):
    monkeypatch.setattr(pdf_loader.TableReader, "read", lambda *args: pytest.fail("not needed"))
    underlines = "72 598 m 300 598 l S\n72 584 m 300 584 l S\n72 570 m 300 570 l S\n"

    assert "line 7" in load(make_pdf([BODY + underlines])).pages[0]


def test_split_header():
    rows = [["Prices", "", ""], ["Plan", "Time", ""], ["", "short", "long"], ["Pro", "X", "Y"]]
    titles, header, data = split_header(rows, None)
    assert (titles, header, data) == (["Prices"], ["Plan", "Time short", "Time long"], [["Pro", "X", "Y"]])

    long_cell = "This is a full sentence, so the first row holds data and not column names. " * 2
    assert split_header([["a", long_cell], ["b", "c"]], None)[1] == ["", ""]
    assert split_header([["a", "b"], ["c", "d"]], ["a", "b"])[2] == [["c", "d"]]


def test_row_with_one_cell_is_a_title():
    assert row_text(["No", "Name"], ["Conservation", ""]) == "Conservation"


def test_only_scanned_pages_use_ocr(load, fake_ocr):
    writer = PdfWriter()
    for content in (make_pdf([BODY]), make_scan("anything"), make_pdf([""])):
        writer.append(PdfReader(io.BytesIO(content)))
    out = io.BytesIO()
    writer.write(out)

    loaded = load(out.getvalue())

    assert loaded.page_count == 3
    assert "line 0" in loaded.pages[0]
    assert loaded.pages[1:] == ["scanned text 1", ""]
    assert loaded.unreadable_pages == []  # an empty page is not a problem
    assert len(fake_ocr) == 1


def test_blank_scans_are_skipped_without_a_warning(load, fake_ocr):
    loaded = load(make_scan(""))

    assert (loaded.pages, loaded.unreadable_pages, fake_ocr) == ([""], [], [])


def test_ocr_stops_at_the_page_limit(load, fake_ocr, monkeypatch):
    monkeypatch.setenv("MAX_OCR_PAGES", "2")
    get_settings.cache_clear()
    try:
        loaded = load(make_scan("anything", pages=4))
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()

    assert loaded.pages == ["scanned text 1", "scanned text 2", "", ""]
    assert loaded.unreadable_pages == [3, 4]


def test_ocr_reads_real_text(load):
    text = load(make_scan("Vacation policy: 20 paid days per year")).pages[0]

    assert "20 paid days per year" in text


def test_needs_password():
    writer = PdfWriter(clone_from=io.BytesIO(make_simple_pdf("hello")))
    writer.encrypt("secret", algorithm="AES-256")
    locked = io.BytesIO()
    writer.write(locked)

    assert pdf_loader.needs_password(locked.getvalue())
    assert not pdf_loader.needs_password(make_simple_pdf("hello"))


def test_pdf_with_only_an_owner_password_can_be_read(load):
    writer = PdfWriter(clone_from=io.BytesIO(make_simple_pdf("open to all readers")))
    writer.encrypt(user_password="", owner_password="secret", algorithm="AES-256")
    out = io.BytesIO()
    writer.write(out)

    assert not pdf_loader.needs_password(out.getvalue())
    assert "open to all readers" in load(out.getvalue()).pages[0]
