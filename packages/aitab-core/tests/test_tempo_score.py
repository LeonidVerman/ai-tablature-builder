from __future__ import annotations

import pytest

from aitab.core import Duration, TempoMap, TimeSignature


def const_tempo_map(bpm: float = 120.0, n_beats: int = 17, ppq: int = 960) -> TempoMap:
    spb = 60.0 / bpm
    beats = tuple(i * spb for i in range(n_beats))
    downbeats = tuple(range(0, n_beats, 4))
    return TempoMap(
        ppq=ppq,
        beats_sec=beats,
        downbeat_indices=downbeats,
        time_signatures=((0, TimeSignature(4, 4)),),
    )


def test_sec_tick_roundtrip() -> None:
    tm = const_tempo_map()
    for t in [0.0, 0.25, 0.5, 1.0, 2.3, 7.99]:
        tick = tm.sec_to_tick(t)
        back = tm.tick_to_sec(tick)
        assert abs(back - t) < 0.01


def test_beat_lands_on_ppq() -> None:
    tm = const_tempo_map(bpm=120.0)
    # At 120 bpm, beat 1 is at 0.5 s and should map to exactly one quarter (ppq ticks).
    assert tm.sec_to_tick(0.5) == 960
    assert tm.sec_to_tick(1.0) == 1920


def test_display_tempo() -> None:
    assert const_tempo_map(bpm=138.0).display_tempo_bpm() == pytest.approx(138.0, abs=0.5)


def test_measure_of_tick() -> None:
    tm = const_tempo_map(bpm=120.0)
    assert tm.measure_of_tick(0) == 0
    assert tm.measure_of_tick(4 * 960 - 1) == 0     # last tick of bar 1
    assert tm.measure_of_tick(4 * 960) == 1          # downbeat of bar 2


def test_extrapolation_before_and_after() -> None:
    tm = const_tempo_map(bpm=120.0, n_beats=5)
    assert tm.sec_to_tick(-0.5) == -960              # half a beat before beat 0
    # 0.5 s past the last beat (beat 4 at 2.0 s) -> beat 5 -> tick 4800
    assert tm.sec_to_tick(2.5) == 4800


def test_duration_ticks() -> None:
    ppq = 960
    assert Duration(4).ticks(ppq) == 960             # quarter
    assert Duration(8).ticks(ppq) == 480             # eighth
    assert Duration(16).ticks(ppq) == 240            # sixteenth
    assert Duration(1).ticks(ppq) == 3840            # whole
    assert Duration(4, dots=1).ticks(ppq) == 1440    # dotted quarter
    assert Duration(2, dots=2).ticks(ppq) == 3360    # double-dotted half
    assert Duration(4, tuplet=(3, 2)).ticks(ppq) == 640  # quarter triplet


def test_time_signature_validation() -> None:
    with pytest.raises(ValueError):
        TimeSignature(4, 3)     # denominator not a power of two
