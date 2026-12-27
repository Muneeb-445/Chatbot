"""Recursive chunking, measured with the real embedding model's tokenizer."""

import pytest

from app.ingestion.chunker import MAX_CHUNK_TOKENS, chunk_text
from app.integrations.embeddings import count_tokens


def _sentences(topic: str, count: int) -> list[str]:
    return [f"The {topic} rule number {i} applies to every customer order." for i in range(count)]


def test_short_text_is_one_chunk_with_tidy_whitespace():
    assert chunk_text("Hello   world.\nSecond\tline.") == ["Hello world. Second line."]


@pytest.mark.parametrize("text", ["", "  \n\n \t "])
def test_empty_text_has_no_chunks(text):
    assert chunk_text(text) == []


def test_paragraphs_are_not_split_when_they_fit():
    refund = " ".join(_sentences("refund", 9))
    shipping = " ".join(_sentences("shipping", 9))

    assert chunk_text(f"{refund}\n \n{shipping}") == [refund, shipping]


def test_long_paragraph_is_split_between_sentences_with_one_repeated():
    sentences = _sentences("refund", 40)

    chunks = chunk_text(" ".join(sentences))

    assert len(chunks) > 1
    for previous, current in zip(chunks, chunks[1:]):
        repeated = current.split(". ")[0] + "."
        assert repeated in sentences and previous.endswith(repeated)
    assert all(any(s in chunk for chunk in chunks) for s in sentences)


def test_headings_start_a_chunk_and_are_repeated_in_long_sections():
    refund, shipping = _sentences("refund", 30), " ".join(_sentences("shipping", 8))

    chunks = chunk_text(f"# Refund Policy\n\n{' '.join(refund)}\n\n# Shipping\n\n{shipping}")

    assert len(chunks) > 2
    assert all(chunk.startswith("Refund Policy The refund") for chunk in chunks[:-1])
    assert chunks[-1] == f"Shipping {shipping}"
    assert max(count_tokens(chunks)) <= MAX_CHUNK_TOKENS


def test_very_long_heading_does_not_break_the_limit():
    chunks = chunk_text("# " + "word " * 400 + "\n\nSome text.")

    assert max(count_tokens(chunks)) <= MAX_CHUNK_TOKENS
    assert chunks[-1].endswith("Some text.")


def test_small_pieces_are_joined():
    assert chunk_text("Refund Policy\n\nCustomers get 30 days.\n\nPage 1") == [
        "Refund Policy Customers get 30 days. Page 1"
    ]


@pytest.mark.parametrize(
    "text",
    [
        "word " * 1000,
        "." * 1000,
        "Contents " + "." * 400 + " 9",
        "x1y2-" * 300,
        "日本語" * 200,
        "\n\n".join(" ".join(_sentences("mixed", n)) for n in (1, 30, 2, 12)),
    ],
)
def test_chunks_never_exceed_the_limit_or_lose_text(text):
    chunks = chunk_text(text)

    assert max(count_tokens(chunks)) <= MAX_CHUNK_TOKENS
    assert set("".join(text.split())) == set("".join("".join(chunks).split()))
    assert len("".join("".join(chunks).split())) >= len("".join(text.split()))
