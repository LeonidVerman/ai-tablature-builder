from __future__ import annotations

from aitab.core import NoteEvent, Pitch
from aitab.transcribe import TranscribeParams, postfilter


def ev(on: float, off: float, midi: int, conf: float = 1.0) -> NoteEvent:
    return NoteEvent(onset_sec=on, offset_sec=off, pitch=Pitch(midi), confidence=conf)


def test_range_gate_drops_out_of_range() -> None:
    p = TranscribeParams(range_min_midi=40, range_max_midi=64)
    events = [ev(0, 1, 30), ev(0, 1, 50), ev(0, 1, 90)]
    out = postfilter(events, p)
    assert [e.pitch.midi for e in out] == [50]


def test_confidence_gate() -> None:
    p = TranscribeParams(confidence_gate=0.5)
    out = postfilter([ev(0, 1, 45, conf=0.4), ev(0, 1, 47, conf=0.8)], p)
    assert [e.pitch.midi for e in out] == [47]


def test_duration_floor() -> None:
    p = TranscribeParams(duration_floor_ms=40.0)
    out = postfilter([ev(0.0, 0.02, 45), ev(0.0, 0.5, 47)], p)
    assert [e.pitch.midi for e in out] == [47]


def test_merge_same_pitch() -> None:
    p = TranscribeParams(merge_gap_ms=30.0, duration_floor_ms=0.0)
    out = postfilter([ev(0.0, 0.20, 45), ev(0.21, 0.40, 45)], p)  # 10 ms gap -> merge
    same = [e for e in out if e.pitch.midi == 45]
    assert len(same) == 1
    assert same[0].offset_sec == 0.40


def test_no_merge_when_gap_large() -> None:
    p = TranscribeParams(merge_gap_ms=30.0, duration_floor_ms=0.0)
    out = postfilter([ev(0.0, 0.20, 45), ev(0.50, 0.70, 45)], p)  # 300 ms gap
    assert len([e for e in out if e.pitch.midi == 45]) == 2


def test_polyphony_cap() -> None:
    p = TranscribeParams(polyphony_cap=2, duration_floor_ms=0.0)
    # three fully-overlapping notes; the lowest-confidence one is dropped
    events = [ev(0, 1, 40, 0.9), ev(0, 1, 44, 0.5), ev(0, 1, 47, 0.8)]
    out = postfilter(events, p)
    assert len(out) == 2
    assert 44 not in [e.pitch.midi for e in out]


def test_output_sorted() -> None:
    p = TranscribeParams(duration_floor_ms=0.0)
    out = postfilter([ev(0.5, 1, 50), ev(0.0, 1, 60), ev(0.0, 1, 40)], p)
    assert [(e.onset_sec, e.pitch.midi) for e in out] == [(0.0, 40), (0.0, 60), (0.5, 50)]
