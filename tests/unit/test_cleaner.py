"""Cleaning rules for extracted text, including what must not be changed."""

import time

import pytest

from app.ingestion.cleaner import clean_pages


def _clean(text: str) -> str:
    return clean_pages([text])[0]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("oﬃce ﬁnance Ａ４", "office finance A4"),
        ("10 m² and 5¼ and CO₂", "10 m² and 5¼ and CO₂"),
        ("a\x00b\x07c\u200bd\ufeff", "abcd"),
        ("no\u00a0break", "no break"),
        ("\uf0b7 First point", "• First point"),
        ("bad \ud800 and \ue123 text", "bad and text"),
        ("cafe\u0301", "café"),
        ("می\u200cخواهم", "می\u200cخواهم"),
        ("price ´ 5", "price ´ 5"),
    ],
)
def test_characters(raw, expected):
    assert _clean(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("ask for reim-\nbursement today", "ask for reimbursement today"),
        ("trans\u00ad\nport", "transport"),
        ("it is non-\nrefundable", "it is non-refundable"),
        ("state-of-\nthe-art", "state-of-the-art"),
        ("the Anglo-\nSaxon", "the Anglo-Saxon"),
        ("a decision-\nmaker and a decision-maker", "a decision-maker and a decision-maker"),
        ("pages 10-\n20", "pages 10- 20"),
    ],
)
def test_words_split_across_lines(raw, expected):
    assert _clean(raw) == expected


def test_headers_are_kept_once_and_page_numbers_removed():
    pages = [f"ACME Report\nText about topic {t}\nmore {t}\nPage {i} of 4" for i, t in enumerate("abcd", 1)]

    assert clean_pages(pages) == [
        "ACME Report Text about topic a more a",
        "Text about topic b more b",
        "Text about topic c more c",
        "Text about topic d more d",
    ]


def test_bare_page_numbers_may_start_anywhere():
    assert clean_pages([f"Body {t} here\n- {n} -" for n, t in ((7, "a"), (8, "b"), (9, "c"))]) == [
        "Body a here",
        "Body b here",
        "Body c here",
    ]


@pytest.mark.parametrize(
    "pages",
    [
        ["Week 1\nplan a", "Week 2\nplan b", "Week 3\nplan c"],  # numbered titles
        ["Rent\n500", "Food\n120", "Travel\n75"],  # amounts, not page numbers
        ["Intro\nSame ending", "Other\nSame ending"],  # too few pages to be sure
        ["Year\n2024"],
    ],
)
def test_content_that_looks_like_a_header_is_kept(pages):
    assert clean_pages(pages) == [" ".join(page.split()) for page in pages]


def test_dotted_and_underlined_leaders_are_removed():
    assert _clean("Summary ............ 9\nName: ________ Wait...") == "Summary 9 Name: Wait..."


def test_wrapped_lines_are_joined_and_paragraphs_separated():
    text = (
        "REFUND POLICY\n"
        "Customers may ask for their money back within thirty\n"
        "days of the purchase.\n"
        "Subscriptions cannot be refunded after they have been\n"
        "activated.\n \n"
        "• first point\n"
        "• second point\n"
        "2.1 Shipping"
    )

    assert _clean(text).split("\n\n") == [
        "REFUND POLICY Customers may ask for their money back within thirty days of the purchase.",
        "Subscriptions cannot be refunded after they have been activated.",
        "• first point",
        "• second point",
        "2.1 Shipping",
    ]


def test_paragraphs_are_found_when_a_page_is_one_line():
    text = "First part. Still first.  Second part.  • point one • point two  2.4.1 Introduction"

    assert _clean(text).split("\n\n") == [
        "First part. Still first.",
        "Second part.",
        "• point one",
        "• point two",
        "2.4.1 Introduction",
    ]


def test_empty_pages_keep_their_place():
    assert clean_pages(["", "text", " \n "]) == ["", "text", ""]
    assert clean_pages([]) == []


@pytest.mark.parametrize("piece", [" ", "a", "a-", ". ", "1.", "• ", "\n", " \n", "page ", "-", "\u00ad\n"])
def test_strange_input_is_cleaned_quickly(piece):
    """A PDF must not be able to block processing with slow patterns."""
    started = time.perf_counter()

    clean_pages([piece * 50_000 + "x", piece * 50_000 + "5"])

    assert time.perf_counter() - started < 5
