"""Find reference lists (bibliographies), which look relevant to a search but answer nothing."""

import re

# Marks that are common in a list of sources and rare in normal text
_CITATION_MARK = re.compile(
    r"""doi\.org/ | https?:// | \bRetrieved\ from\b
      | [^\W\d_][\w'’-]{1,40},\ (?:[A-Z]\.[ -]?)+    # Smith, J. K.
      | \((?:19|20)\d\d[a-z]?(?:,[^()]{1,20})?\)\.\  # (2021).
      | \b\d{1,4}\(\d{1,4}\)                         # 26(1), volume and issue
      | \bpp?\.\ \d
    """,
    re.VERBOSE,
)
_PUBLICATION_YEAR = re.compile(r"\((?:19|20)\d\d[a-z]?(?:,[^()]{1,20})?\)\.\s|\(n\.d\.\)\.\s")

MIN_MARKS_PER_100_WORDS = 8
MIN_RUN = 3  # a few citations together are not a reference list
MAX_GAP = 6  # weaker chunks inside a list, such as laws listed with their web address
MAX_SHARE = 0.8  # a document that is nearly all references stays searchable


def find_references(chunks: list[str]) -> list[bool]:
    """Tell for each chunk of a document, in reading order, if it is part of a reference list."""
    marks = [_marks_per_100_words(text) for text in chunks]
    strong = [i for i, density in enumerate(marks) if density >= MIN_MARKS_PER_100_WORDS]

    found = [False] * len(chunks)
    run: list[int] = []
    for i in [*strong, None]:
        if run and (i is None or not _continues(marks, run[-1], i)):
            _mark_run(found, chunks, run)
            run = []
        if i is not None:
            run.append(i)
    return [False] * len(chunks) if sum(found) > MAX_SHARE * len(chunks) else found


def _marks_per_100_words(text: str) -> float:
    return 100 * len(_CITATION_MARK.findall(text)) / max(1, len(text.split()))


def _continues(marks: list[float], last: int, current: int) -> bool:
    """A list continues over one chunk of any kind, or over several that have some marks."""
    between = marks[last + 1 : current]
    return len(between) <= 1 or (len(between) <= MAX_GAP and all(between))


def _mark_run(found: list[bool], chunks: list[str], run: list[int]) -> None:
    years = sum(bool(_PUBLICATION_YEAR.search(chunks[i])) for i in run)
    # Without publication years it is a list of links, not of sources
    if len(run) >= MIN_RUN and years >= len(run) / 2:
        found[run[0] : run[-1] + 1] = [True] * (run[-1] + 1 - run[0])
