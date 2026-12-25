"""Shared result type for document loaders."""

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass
class LoadedDocument:
    """Text extracted from a file, one entry per page and in page order."""

    page_count: int
    pages: Iterable[str]
