from __future__ import annotations

import pytest

from aitab.core import GuitarPart, Pitch, QuantizedNote, Score, TempoMap, TimeSignature, Tuning
from aitab.score import DefaultScoreAssembler

PPQ = 960


def _tempo_map(bpm: float = 120.0, n_beats: int = 33) -> TempoMap:
    spb = 60.0 / bpm
    return TempoMap(
        ppq=PPQ,
        beats_sec=tuple(i * spb for i in range(n_beats)),
        downbeat_indices=tuple(range(0, n_beats, 4)),
        time_signatures=((0, TimeSignature(4, 4)),),
    )


def _qn(tick: int, dur: int, name: str, string: int, fret: int) -> QuantizedNote:
    return QuantizedNote(tick=tick, duration_ticks=dur, pitch=Pitch.from_name(name),
                         string=string, fret=fret)


@pytest.fixture
def sample_score() -> Score:
    """A short 2-bar score: a power chord, single notes, and a cross-barline tie."""
    notes = (
        _qn(0, 960, "G2", 6, 3),      # power chord (root + fifth)
        _qn(0, 960, "D3", 5, 5),
        _qn(960, 480, "E4", 1, 0),
        _qn(1440, 480, "E4", 1, 0),
        _qn(1920, 960, "C3", 5, 3),
        _qn(3600, 960, "E2", 6, 0),   # crosses barline -> tie
    )
    return DefaultScoreAssembler().assemble(
        {GuitarPart.FULL: notes}, Tuning.standard(6), _tempo_map(), title="Sample")


@pytest.fixture
def seven_string_score() -> Score:
    notes = (_qn(0, 960, "B1", 7, 0),)
    return DefaultScoreAssembler().assemble(
        {GuitarPart.FULL: notes}, Tuning.standard(7), _tempo_map(), title="Seven")
