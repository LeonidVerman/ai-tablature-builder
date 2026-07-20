from __future__ import annotations

import pytest

from aitab.core import GridSpec, NoteEvent, Pitch
from aitab.rhythm import DefaultQuantizer, ManualTempoSpec


def test_manual_tempo_map_covers_duration() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(total_duration_sec=10.0)
    assert tm.beats_sec[-1] >= 10.0
    assert tm.sec_to_tick(0.5) == 960     # one beat at 120 bpm
    assert tm.display_tempo_bpm() == pytest.approx(120.0)
    assert tm.beats_per_measure(0) == 4


def test_manual_tempo_whole_measures() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(total_duration_sec=3.1)  # ~6.2 beats
    # beats count minus the trailing grid beat should be a multiple of 4
    assert (len(tm.beats_sec) - 1) % 4 == 0


def test_manual_tempo_offset() -> None:
    tm = ManualTempoSpec(bpm=120.0, start_offset_sec=1.0).build(5.0)
    assert tm.beats_sec[0] == pytest.approx(1.0)
    assert tm.sec_to_tick(1.0) == 0       # bar-1 downbeat maps to tick 0


def ev(onset: float, offset: float, name: str, conf: float = 1.0) -> NoteEvent:
    return NoteEvent(onset_sec=onset, offset_sec=offset, pitch=Pitch.from_name(name),
                     confidence=conf)


def test_quantize_snaps_to_grid() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(10.0)
    grid = GridSpec(subdivision=16)      # 240 ticks
    # onset slightly late of beat 1 (0.5s) -> should snap to tick 960
    notes = (ev(0.52, 1.0, "E2"),)
    q = DefaultQuantizer().quantize(notes, tm, grid=grid)
    assert len(q) == 1
    assert q[0].tick == 960
    assert q[0].duration_ticks >= 240
    assert q[0].snap_error_ms < 40


def test_quantize_chord_grouping() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(10.0)
    grid = GridSpec(subdivision=16, chord_window_ms=40.0)
    # two notes a few ms apart near beat 0 -> same tick
    notes = (ev(0.005, 0.5, "G2"), ev(0.015, 0.5, "D3"))
    q = DefaultQuantizer().quantize(notes, tm, grid=grid)
    assert {n.tick for n in q} == {0}
    assert len(q) == 2


def test_quantize_dedupe_same_pitch_same_tick() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(10.0)
    grid = GridSpec(subdivision=16)
    notes = (ev(0.0, 0.5, "E2", conf=0.4), ev(0.02, 0.5, "E2", conf=0.9))
    q = DefaultQuantizer().quantize(notes, tm, grid=grid)
    assert len(q) == 1
    assert q[0].confidence == pytest.approx(0.9)


def test_quantize_sixteenth_positions() -> None:
    tm = ManualTempoSpec(bpm=120.0).build(10.0)
    grid = GridSpec(subdivision=16)
    # at 120 bpm a sixteenth = 0.125 s; notes at 0, .125, .25, .375
    notes = tuple(ev(0.125 * i, 0.125 * i + 0.1, "E2") for i in range(4))
    q = DefaultQuantizer().quantize(notes, tm, grid=grid)
    assert [n.tick for n in q] == [0, 240, 480, 720]
