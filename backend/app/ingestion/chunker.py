"""Recursive chunking: split at the largest natural break that fits the embedding model.

Sections and paragraphs stay whole when possible. Longer ones are split into sentences, and longer
sentences into words. The embedding model ignores text past 256 tokens, so chunks are
measured in its tokens.
"""

import re

from app.integrations.embeddings import count_tokens

MAX_CHUNK_TOKENS = 150
MAX_HEADING_TOKENS = 40
MIN_CHUNK_TOKENS = 40  # smaller chunks are joined to a neighbour when both fit

_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")

# A piece of text and its number of tokens
Piece = tuple[str, int]


def chunk_text(text: str) -> list[str]:
    """Split one page of text into chunks of at most MAX_CHUNK_TOKENS.

    A paragraph that starts with "# " is a heading. It starts a new chunk and is repeated
    in every chunk of its section, so each chunk says what it is about.
    """
    chunks: list[Piece] = []
    heading: Piece | None = None
    section: list[Piece] = []
    for paragraph in _measure(_PARAGRAPH_BREAK.split(text)):
        if paragraph[0].startswith("# "):
            chunks += _chunk_section(heading, section)
            heading, section = _measure([paragraph[0][2:]])[0], []
        else:
            section.append(paragraph)
    chunks += _chunk_section(heading, section)
    return [chunk for chunk, _ in _join_small(chunks)]


def _chunk_section(heading: Piece | None, paragraphs: list[Piece]) -> list[Piece]:
    if heading and heading[1] > MAX_HEADING_TOKENS:
        heading, paragraphs = None, [heading, *paragraphs]  # too long to repeat
    if heading and not paragraphs:
        return [heading]
    limit = MAX_CHUNK_TOKENS - (heading[1] if heading else 0)

    chunks: list[Piece] = []
    pending: list[Piece] = []  # short paragraphs waiting to share a chunk
    for paragraph in paragraphs:
        if paragraph[1] > limit:
            chunks += _pack(pending, limit) + _split_paragraph(paragraph[0], limit)
            pending = []
        else:
            pending.append(paragraph)
    chunks += _pack(pending, limit)
    return [_join([heading, chunk]) for chunk in chunks] if heading else chunks


def _measure(texts: list[str]) -> list[Piece]:
    """Tidy whitespace, drop empty texts, and count tokens."""
    cleaned = [tidy for text in texts if (tidy := " ".join(text.split()))]
    return list(zip(cleaned, count_tokens(cleaned)))


def _join(pieces: list[Piece]) -> Piece:
    # Tokens never span whitespace, so the counts add up
    return " ".join(text for text, _ in pieces), sum(tokens for _, tokens in pieces)


def _pack(pieces: list[Piece], limit: int, overlap: bool = False) -> list[Piece]:
    """Fill chunks with whole pieces, optionally repeating the last piece in the next one."""
    chunks: list[Piece] = []
    current: list[Piece] = []
    for piece in pieces:
        if current and _join([*current, piece])[1] > limit:
            chunks.append(_join(current))
            last = current[-1]
            current = [last] if overlap and last[1] + piece[1] <= limit else []
        current.append(piece)
    if current:
        chunks.append(_join(current))
    return chunks


def _split_paragraph(paragraph: str, limit: int) -> list[Piece]:
    sentences: list[Piece] = []
    for sentence in _measure(_SENTENCE_END.split(paragraph)):
        if sentence[1] > limit:
            sentences += _split_sentence(sentence[0], limit)
        else:
            sentences.append(sentence)
    return _pack(sentences, limit, overlap=True)


def _split_sentence(sentence: str, limit: int) -> list[Piece]:
    words: list[str] = []
    for word, tokens in _measure(sentence.split()):
        if tokens > limit:  # e.g. the dotted lines in a table of contents
            words += [word[i : i + limit] for i in range(0, len(word), limit)]
        else:
            words.append(word)
    return _pack(_measure(words), limit)


def _join_small(chunks: list[Piece]) -> list[Piece]:
    joined: list[Piece] = []
    for chunk in chunks:
        if joined and min(joined[-1][1], chunk[1]) < MIN_CHUNK_TOKENS:
            combined = _join([joined[-1], chunk])
            if combined[1] <= MAX_CHUNK_TOKENS:
                joined[-1] = combined
                continue
        joined.append(chunk)
    return joined
