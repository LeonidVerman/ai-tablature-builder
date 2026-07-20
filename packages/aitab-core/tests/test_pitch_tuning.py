from __future__ import annotations

import pytest

from aitab.core import Pitch, Tuning


@pytest.mark.parametrize(
    "name, midi",
    [("C-1", 0), ("A4", 69), ("E2", 40), ("C4", 60), ("C#3", 49), ("Db3", 49), ("G#0", 20)],
)
def test_pitch_from_name(name: str, midi: int) -> None:
    assert Pitch.from_name(name).midi == midi


def test_pitch_name_roundtrip() -> None:
    for midi in range(20, 90):
        assert Pitch.from_name(Pitch(midi).name).midi == midi


def test_pitch_ordering() -> None:
    assert Pitch(40) < Pitch(41)
    assert sorted([Pitch(45), Pitch(40), Pitch(50)]) == [Pitch(40), Pitch(45), Pitch(50)]


def test_cents_bounds() -> None:
    with pytest.raises(ValueError):
        Pitch(40, cents=60.0)


def test_standard_6_string() -> None:
    t = Tuning.standard(6)
    assert t.n_strings == 6
    assert t.describe() == "E2 A2 D3 G3 B3 E4"
    assert t.highest == Pitch.from_name("E4")
    assert t.lowest == Pitch.from_name("E2")


def test_standard_7_and_8_string() -> None:
    assert Tuning.standard(7).describe() == "B1 E2 A2 D3 G3 B3 E4"
    assert Tuning.standard(8).describe() == "F#1 B1 E2 A2 D3 G3 B3 E4"


def test_transposed_down_one_step() -> None:
    d = Tuning.standard(6).transposed(-2)
    assert d.describe() == "D2 G2 C3 F3 A3 D4"


def test_from_low_to_high() -> None:
    t = Tuning.from_low_to_high(["B1", "E2", "A2", "D3", "G3", "B3", "E4"])
    assert t.describe() == "B1 E2 A2 D3 G3 B3 E4"
    assert t.highest.name == "E4"


def test_candidate_positions_open_e_string() -> None:
    t = Tuning.standard(6)
    # E2 is open on string 6 only (within 24 frets it is not reachable higher up).
    assert t.candidate_positions(Pitch.from_name("E2")) == [(6, 0)]


def test_candidate_positions_multiple() -> None:
    t = Tuning.standard(6)
    # E4 (open string 1) is playable in several places.
    positions = t.candidate_positions(Pitch.from_name("E4"))
    assert (1, 0) in positions          # open high E
    assert (2, 5) in positions          # 5th fret B string
    assert (6, 24) in positions         # 24th fret low E
    assert all(0 <= f <= 24 for _, f in positions)


def test_string_count_bounds() -> None:
    with pytest.raises(ValueError):
        Tuning.standard(5)
    with pytest.raises(ValueError):
        Tuning.standard(11)
