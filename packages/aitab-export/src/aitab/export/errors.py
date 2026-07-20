"""Export error types."""
from __future__ import annotations


class ExportError(Exception):
    """Base class for export failures."""


class UnsupportedByFormatError(ExportError):
    """The score uses a feature the target format cannot represent (e.g. >7 strings in .gp5)."""
