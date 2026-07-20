"""Parse a Tuning from a TOML file or an inline low-to-high string (milestone 1 input)."""
from __future__ import annotations

import tomllib
from math import log2
from pathlib import Path

from aitab.core import Tuning


def parse_inline(spec: str) -> Tuning:
    """Parse 'E2 A2 D3 G3 B3 E4' (LOW string to HIGH) into a Tuning."""
    names = spec.split()
    if not names:
        raise ValueError("empty tuning specification")
    return Tuning.from_low_to_high(names)


def parse_file(path: Path) -> Tuning:
    """Parse a tuning TOML file.

    Format::

        name = "7-string, down 1 step"     # optional
        strings = ["A1", "D2", ...]        # LOW to HIGH, 6..10 entries
        a4_hz = 440.0                      # optional reference pitch
    """
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    strings = data.get("strings")
    if not isinstance(strings, list) or not strings:
        raise ValueError(f"{path}: 'strings' must be a non-empty list (low to high)")
    a4_hz = data.get("a4_hz", 440.0)
    a4_offset_cents = 1200.0 * log2(float(a4_hz) / 440.0) if a4_hz else 0.0
    return Tuning.from_low_to_high([str(s) for s in strings], a4_offset_cents=a4_offset_cents)


def resolve_tuning(inline: str | None, file: Path | None) -> Tuning:
    """Resolve a Tuning from exactly one of an inline string or a file (mutually exclusive)."""
    if (inline is None) == (file is None):
        raise ValueError("provide exactly one of an inline tuning string or a tuning file")
    return parse_inline(inline) if inline is not None else parse_file(file)  # type: ignore[arg-type]
