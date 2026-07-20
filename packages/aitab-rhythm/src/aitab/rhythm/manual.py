"""ManualTempoSpec: build a constant-BPM TempoMap without a beat tracker (milestone 1).

For guitar drafts recorded to a click, a single BPM + time signature + a guitar-start offset
fully define the grid. Variable tempo (DAW tempo-track import) arrives in milestone 2 behind the
same ``tempo=`` engine parameter.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil

from aitab.core import TempoMap, TimeSignature


@dataclass(frozen=True)
class ManualTempoSpec:
    bpm: float
    time_signature: TimeSignature = TimeSignature(4, 4)
    start_offset_sec: float = 0.0   # where the guitar's bar-1 downbeat sits in the audio
    ppq: int = 960

    def __post_init__(self) -> None:
        if self.bpm <= 0:
            raise ValueError("bpm must be positive")

    def build(self, total_duration_sec: float) -> TempoMap:
        """Construct a TempoMap whose beat grid covers ``total_duration_sec``."""
        if total_duration_sec <= self.start_offset_sec:
            total_duration_sec = self.start_offset_sec + 1.0
        spb = 60.0 / self.bpm
        span = total_duration_sec - self.start_offset_sec
        beats_per_measure = self.time_signature.numerator * 4 // self.time_signature.denominator
        n_beats = ceil(span / spb) + 1
        # Round up to a whole number of measures so the last bar is complete.
        n_beats = ceil(n_beats / beats_per_measure) * beats_per_measure + 1
        beats = tuple(self.start_offset_sec + i * spb for i in range(n_beats))
        downbeats = tuple(range(0, n_beats, beats_per_measure))
        return TempoMap(
            ppq=self.ppq,
            beats_sec=beats,
            downbeat_indices=downbeats,
            time_signatures=((0, self.time_signature),),
            confidence=1.0,
        )
