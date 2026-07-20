from __future__ import annotations

from pathlib import Path

import pytest

from aitab.engine import parse_file, parse_inline, resolve_tuning


def test_parse_inline_six_string() -> None:
    t = parse_inline("E2 A2 D3 G3 B3 E4")
    assert t.n_strings == 6
    assert t.describe() == "E2 A2 D3 G3 B3 E4"


def test_parse_inline_seven_string_downtuned() -> None:
    t = parse_inline("A1 D2 G2 C3 F3 A3 D4")   # 7-string, down a whole step
    assert t.n_strings == 7
    assert t.lowest.name == "A1"


def test_parse_file(tmp_path: Path) -> None:
    p = tmp_path / "t.toml"
    p.write_text('name = "drop-ish"\nstrings = ["B1","E2","A2","D3","G3","B3","E4"]\n',
                 encoding="utf-8")
    t = parse_file(p)
    assert t.n_strings == 7
    assert t.describe() == "B1 E2 A2 D3 G3 B3 E4"


def test_parse_file_a4_offset(tmp_path: Path) -> None:
    p = tmp_path / "t.toml"
    p.write_text('strings = ["E2","A2","D3","G3","B3","E4"]\na4_hz = 432.0\n', encoding="utf-8")
    t = parse_file(p)
    assert t.a4_offset_cents < 0    # 432 Hz is flat of 440


def test_resolve_requires_exactly_one(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        resolve_tuning(None, None)
    with pytest.raises(ValueError):
        resolve_tuning("E2 A2 D3 G3 B3 E4", tmp_path / "x.toml")


def test_resolve_inline() -> None:
    t = resolve_tuning("E2 A2 D3 G3 B3 E4", None)
    assert t.n_strings == 6
