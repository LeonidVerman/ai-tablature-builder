from __future__ import annotations

from aitab.core import Pitch, QuantizedNote, Tuning
from aitab.tab import DpTabArranger


def qn(tick: int, name: str, dur: int = 240) -> QuantizedNote:
    return QuantizedNote(tick=tick, duration_ticks=dur, pitch=Pitch.from_name(name))


def pos(notes: tuple[QuantizedNote, ...]) -> dict[str, tuple[int | None, int | None]]:
    return {n.pitch.name: (n.string, n.fret) for n in notes}


def test_all_notes_get_positions() -> None:
    tuning = Tuning.standard(6)
    notes = tuple(qn(240 * i, n) for i, n in enumerate(["E2", "A2", "D3", "G3", "B3", "E4"]))
    out = DpTabArranger().arrange(notes, tuning)
    assert len(out) == 6
    for n in out:
        assert n.has_position
        assert n.fret is not None and 0 <= n.fret <= 24


def test_open_low_e_is_string6_fret0() -> None:
    out = DpTabArranger().arrange((qn(0, "E2"),), Tuning.standard(6))
    assert (out[0].string, out[0].fret) == (6, 0)


def test_smoke_on_the_water_fourth_dyad() -> None:
    """A perfect-fourth double-stop (G2+C3) should land as the same fret on adjacent strings."""
    tuning = Tuning.standard(6)
    notes = (qn(0, "G2"), qn(0, "C3"))   # same tick -> chord
    out = DpTabArranger().arrange(notes, tuning)
    placed = pos(out)
    assert placed["G2"] == (6, 3)
    assert placed["C3"] == (5, 3)        # the classic barre-fourth shape, low position


def test_prefers_low_position_for_a_riff() -> None:
    tuning = Tuning.standard(6)
    # A low riff should stay in low frets, not jump up the neck.
    names = ["E2", "G2", "A2", "G2", "E2", "E2"]
    notes = tuple(qn(240 * i, n) for i, n in enumerate(names))
    out = DpTabArranger().arrange(notes, tuning)
    assert max(n.fret for n in out if n.fret is not None) <= 5


def test_seven_string_low_b() -> None:
    tuning = Tuning.standard(7)
    out = DpTabArranger().arrange((qn(0, "B1"),), tuning)
    assert (out[0].string, out[0].fret) == (7, 0)


def test_unplayable_pitch_octave_shifted_and_flagged() -> None:
    tuning = Tuning.standard(6)   # lowest open note E2
    # C2 is below E2 -> no fretted position; policy: octave-shift up, confidence 0.
    out = DpTabArranger().arrange((qn(0, "C2"),), tuning)
    assert len(out) == 1
    n = out[0]
    assert n.has_position
    assert n.confidence == 0.0
    assert n.pitch.name == "C3"   # raised an octave into range


def test_never_crashes_on_extreme_pitch() -> None:
    tuning = Tuning.standard(6)
    out = DpTabArranger().arrange((qn(0, "C8"),), tuning)  # far above the neck
    assert len(out) == 1
    assert out[0].confidence == 0.0
