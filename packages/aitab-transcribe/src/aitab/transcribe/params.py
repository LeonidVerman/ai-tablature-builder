"""Tunable parameters for guitar transcription and its post-filter chain."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TranscribeParams:
    # Basic Pitch native inference parameters.
    onset_threshold: float = 0.5
    frame_threshold: float = 0.3
    min_note_length_ms: float = 60.0
    min_frequency: float | None = 60.0     # ~B1, below 7-string low B leaves headroom
    max_frequency: float | None = 1400.0   # ~F6

    # Our post-filter chain (see doc/design 06-transcription.md).
    confidence_gate: float = 0.0           # drop notes below this amplitude (0 = disabled)
    range_min_midi: int = 36               # C2 — generous lower bound (physics, not tuning)
    range_max_midi: int = 88               # E6
    duration_floor_ms: float = 40.0
    merge_gap_ms: float = 20.0             # merge same-pitch events closer than this
    polyphony_cap: int = 6                 # max simultaneous notes (a guitar has <= 6-ish)
