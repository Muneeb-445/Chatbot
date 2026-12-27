"""Clean extracted text before chunking.

Fixes characters, joins words split across lines, removes repeated headers, footers and
page numbers, and marks paragraphs with blank lines. When a rule is unsure, the text is
kept: some noise in a chunk is better than lost content.
"""

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable
from functools import lru_cache

# Characters whose plain form means the same, such as "ﬁ" and full-width "Ａ".
# Superscripts and fractions are left out: "x²" must not become "x2".
_PLAIN_FORMS = {
    "<compat>", "<wide>", "<narrow>", "<noBreak>", "<font>",
    "<initial>", "<medial>", "<final>", "<isolated>",
}  # fmt: skip
_SYMBOL_FONT_BULLETS = "\uf0b7\uf0a7"
_JOINERS = "\u200c\u200d"  # part of the spelling in Urdu, Persian and Hindi

_LINE_BREAK = re.compile(r"\r\n?|[\x0b\x0c\x85\u2028\u2029]")
_SPLIT_WORD = re.compile(
    r"(?<![^\W\d_])(?<!-)([^\W\d_]+(?:-[^\W\d_]+)*)-[ \t]*\n[ \t]*([^\W\d_]+)"
)
_HYPHEN_PREFIXES = {"all", "co", "ex", "half", "high", "long", "low", "mid", "multi", "non",
                    "post", "pre", "self", "semi", "short", "well"}  # fmt: skip
_LEADERS = re.compile(r"[ \t]*(?:\.{4,}|(?:\. ){4,}|_{4,}|…{2,})[ \t]*")

_EDGE_LINES = 3  # headers and footers are looked for in this many lines at each edge
_MIN_REPEATS = 3
_MAX_PAGE_NUMBER_LINE = 200  # characters
_PAGE_NUMBER = re.compile(
    r"(?:\W*(?P<bare>\d+)\W*|.*\bpage\s+(?P<page>\d+)(?:\s*(?:of|/)\s*\d+)?\W*)", re.IGNORECASE
)

_BULLET = "•●▪■◦‣"
_PARAGRAPH_START = re.compile(rf"[{_BULLET}]|\d+(?:\.\d+)+\.?\s+[^\W\d_]")
_BREAK_IN_LINE = re.compile(
    rf"\s+(?=[{_BULLET}]\s)"  # before a bullet
    r"|(?<=[.!?:])\s{2,}(?=[^\W_a-z])"  # wide space between sentences
    r"|\s{2,}(?=\d+(?:\.\d+)+\.?\s+[A-Z])"  # wide space before "2.4.1 Introduction"
)


def clean_pages(pages: Iterable[str]) -> list[str]:
    """Clean a document's pages, keeping one entry per page."""
    texts = [_fix_characters(page) for page in pages]
    texts = _remove_headers_and_footers(texts)
    texts = _join_split_words(texts)
    return [_mark_paragraphs(_LEADERS.sub(" ", text)) for text in texts]


@lru_cache(maxsize=4096)
def _fix_character(char: str) -> str:
    if char in _SYMBOL_FONT_BULLETS:
        return "•"
    category = unicodedata.category(char)
    if category in ("Co", "Cs") or char == "\ufffd":
        return " "  # no meaning outside the PDF's own font, or not valid text
    if category in ("Cc", "Cf") and char not in _JOINERS:
        return ""
    if unicodedata.decomposition(char).split(" ")[0] in _PLAIN_FORMS:
        plain = unicodedata.normalize("NFKC", char)
        # Lone accents such as "´" would become a space and an accent
        return char if len(plain) > 1 and plain[0] == " " else plain
    return char


def _fix_characters(text: str) -> str:
    text = _LINE_BREAK.sub("\n", text)
    text = re.sub(r"\u00ad[ \t]*\n[ \t]*", "", text)  # soft hyphen: always a split word
    text = re.sub(r"[^\n\t -~]", lambda match: _fix_character(match[0]), text)
    # Long runs of whitespace carry no meaning and would make later patterns slow
    text = re.sub(r"[ \t]{2,}", "  ", text)
    text = re.sub(r"\n[ \t]*(?:\n[ \t]*)+", "\n\n", text)
    return unicodedata.normalize("NFC", text)


def _edge_lines(lines: list[str]) -> set[int]:
    """Return the positions of the first and last few non-empty lines."""
    filled = [i for i, line in enumerate(lines) if line.strip()]
    return set(filled[:_EDGE_LINES] + filled[-_EDGE_LINES:])


def _page_number_key(line: str, page_index: int) -> tuple[str, int] | None:
    """Return a key that is equal for the same page number line on every page."""
    match = _PAGE_NUMBER.fullmatch(line) if len(line) <= _MAX_PAGE_NUMBER_LINE else None
    if match is None:
        return None
    group = "bare" if match["bare"] else "page"
    if len(match[group]) > 5:
        return None
    around = line[: match.start(group)] + "#" + line[match.end(group) :]
    return around, int(match[group]) - page_index


def _remove_headers_and_footers(pages: list[str]) -> list[str]:
    """Remove page numbers, and all but the first copy of lines repeated on most pages."""
    documents = [page.split("\n") for page in pages]
    edges = [_edge_lines(lines) for lines in documents]
    repeats: Counter = Counter()
    for index, (lines, positions) in enumerate(zip(documents, edges)):
        keys = set()
        for i in positions:
            line = " ".join(lines[i].split())
            keys |= {line, _page_number_key(line, index)}
        repeats.update(keys - {None})

    filled = sum(bool(positions) for positions in edges)
    seen: set[str] = set()
    result = []
    for index, (lines, positions) in enumerate(zip(documents, edges)):
        kept = []
        for i, raw in enumerate(lines):
            line = " ".join(raw.split())
            if i in positions:
                number = _page_number_key(line, index)
                if number and repeats[number] >= 2 and repeats[number] > filled / 2:
                    continue
                if repeats[line] >= _MIN_REPEATS and repeats[line] > filled / 2:
                    if line in seen:
                        continue
                    seen.add(line)
            kept.append(raw)
        result.append("\n".join(kept))
    return result


def _join_split_words(pages: list[str]) -> list[str]:
    """Join "reim-" + "bursement", but keep the hyphen in "non-" + "refundable"."""
    words = Counter(re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", " ".join(pages).lower()))

    def join(match: re.Match) -> str:
        first, second = match.groups()
        joined, hyphenated = f"{first}{second}", f"{first}-{second}"
        # How the document writes the word elsewhere is the best evidence
        together, apart = words[joined.lower()], words[hyphenated.lower()]
        if together != apart:
            return joined if together > apart else hyphenated
        is_compound = "-" in first or first.lower() in _HYPHEN_PREFIXES or not second.islower()
        return hyphenated if is_compound else joined

    return [_SPLIT_WORD.sub(join, page) for page in pages]


def _mark_paragraphs(text: str) -> str:
    """Join wrapped lines and separate paragraphs with one blank line."""
    lines = _BREAK_IN_LINE.sub("\n\n", text).split("\n")
    lengths = sorted(len(line) for line in lines if line.strip())
    full_line = lengths[len(lengths) * 4 // 5] if lengths else 0

    paragraphs: list[list[str]] = [[]]
    for raw in lines:
        line = " ".join(raw.split())
        is_title = line.isupper() and len(line.split()) <= 10
        is_heading = line.startswith("# ")  # marked by the loader
        if not line or _PARAGRAPH_START.match(line) or is_title or is_heading:
            paragraphs.append([])
        if line:
            paragraphs[-1].append(line)
            # A sentence that ends well before the margin ends its paragraph
            if is_heading or (line[-1] in ".!?" and len(line) < full_line * 0.75):
                paragraphs.append([])
    return "\n\n".join(" ".join(lines) for lines in paragraphs if lines)
