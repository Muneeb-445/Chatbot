"""Shared result type for document loaders."""

from dataclasses import dataclass, field


@dataclass
class LoadedDocument:
    """Text extracted from a file, one entry per page and in page order.

    Heading lines start with "# ". Table rows are separate paragraphs that repeat the
    column names: "Plan: Basic | Price: $10".
    """

    page_count: int
    pages: list[str]
    unreadable_pages: list[int] = field(default_factory=list)  # scans without readable text
