from __future__ import annotations

import pytest

from aitab.core import Duration, GuitarPart, Pitch, QuantizedNote, TempoMap, TimeSignature, Tuning
from aitab.score import (
    DefaultScoreAssembler,
    expected_measure_ticks,
    measure_duration_ticks,
)
from aitab.score.durations import decompose

PPQ = 960


def const_tempo_map(bpm: float = 120.0, n_beats: int = 33) -> TempoMap:
    spb = 60.0 / bpm
    return TempoMap(
        ppq=PPQ,
        beats_sec=tuple(i * spb for i in range(n_beats)),
        downbeat_indices=tuple(range(0, n_beats, 4)),
        time_signatures=((0, TimeSignature(4, 4)),),
    )


def qn(tick: int, dur: int, name: str, string: int, fret: int) -> QuantizedNote:
    return QuantizedNote(tick=tick, duration_ticks=dur, pitch=Pitch.from_name(name),
                         string=string, fret=fret)


def test_decompose_basic() -> None:
    assert decompose(960, PPQ) == [Duration(4)]


def test_decompose_five_sixteenths() -> None:
    # quarter (960) + sixteenth (240)
    pieces = decompose(1200, PPQ)
    assert [p.ticks(PPQ) for p in pieces] == [960, 240]


def test_decompose_sums_match() -> None:
    for ticks in range(240, 4000, 240):
        assert sum(p.ticks(PPQ) for p in decompose(ticks, PPQ)) == ticks


def test_single_quarter_note_one_measure() -> None:
    tm = const_tempo_map()
    notes = (qn(0, 960, "E2", 6, 0),)
    score = DefaultScoreAssembler().assemble({GuitarPart.FULL: notes}, Tuning.standard(6), tm)
    assert len(score.tracks) == 1
    track = score.tracks[0]
    assert len(track.measures) == 1
    # first beat = the note; remainder = rests filling the 4/4 bar
    m = track.measures[0]
    assert measure_duration_ticks(m, PPQ) == expected_measure_ticks(m, PPQ) == 3840
    first = m.voices[0].beats[0]
    assert not first.is_rest
    assert first.notes[0].pitch.name == "E2"


def test_measure_sum_invariant_various() -> None:
    tm = const_tempo_map()
    notes = (
        qn(0, 480, "E2", 6, 0),
        qn(480, 240, "A2", 5, 0),
        qn(720, 240, "D3", 4, 0),
        qn(1200, 960, "G3", 3, 0),      # crosses into odd position
        qn(3600, 960, "E4", 1, 0),      # crosses the barline (bar1 ends at 3840)
    )
    score = DefaultScoreAssembler().assemble({GuitarPart.FULL: notes}, Tuning.standard(6), tm)
    track = score.tracks[0]
    assert len(track.measures) >= 2
    for m in track.measures:
        assert measure_duration_ticks(m, PPQ) == expected_measure_ticks(m, PPQ)


def test_barline_crossing_creates_tie() -> None:
    tm = const_tempo_map()
    # note starts a sixteenth before the barline and rings 2 quarters -> must split + tie
    notes = (qn(3840 - 240, 1920, "E2", 6, 0),)
    score = DefaultScoreAssembler().assemble({GuitarPart.FULL: notes}, Tuning.standard(6), tm)
    track = score.tracks[0]
    # find the note beats belonging to the event
    note_beats = [b for meas in track.measures for b in meas.voices[0].beats if not b.is_rest]
    assert len(note_beats) >= 2
    assert note_beats[0].notes[0].tie_next is True
    assert note_beats[-1].notes[0].tie_next is False


def test_chord_grouped_into_one_beat() -> None:
    tm = const_tempo_map()
    notes = (
        qn(0, 960, "G2", 6, 3),   # power chord root
        qn(0, 960, "D3", 5, 5),   # fifth
    )
    score = DefaultScoreAssembler().assemble({GuitarPart.FULL: notes}, Tuning.standard(6), tm)
    beat0 = score.tracks[0].measures[0].voices[0].beats[0]
    assert len(beat0.notes) == 2
    assert {n.fret for n in beat0.notes} == {3, 5}


def test_empty_track_dropped() -> None:
    tm = const_tempo_map()
    score = DefaultScoreAssembler().assemble(
        {GuitarPart.FULL: (), GuitarPart.CENTER: (qn(0, 960, "E4", 1, 0),)},
        Tuning.standard(6), tm,
    )
    parts = {t.part for t in score.tracks}
    assert parts == {GuitarPart.CENTER}


def test_multi_track_order() -> None:
    tm = const_tempo_map()
    n = (qn(0, 960, "E4", 1, 0),)
    score = DefaultScoreAssembler().assemble(
        {GuitarPart.RHYTHM_L: n, GuitarPart.RHYTHM_R: n, GuitarPart.CENTER: n},
        Tuning.standard(6), tm,
    )
    assert [t.part for t in score.tracks] == [
        GuitarPart.CENTER, GuitarPart.RHYTHM_L, GuitarPart.RHYTHM_R,
    ]


def test_tempo_bpm_in_score() -> None:
    tm = const_tempo_map(bpm=138.0)
    score = DefaultScoreAssembler().assemble(
        {GuitarPart.FULL: (qn(0, 960, "E2", 6, 0),)}, Tuning.standard(6), tm)
    assert score.tempo_bpm == pytest.approx(138.0, abs=0.5)
