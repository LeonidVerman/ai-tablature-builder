"""NoteEvent: the output of transcription (audio-time note events, pre-quantization)."""
from __future__ import annotations

from dataclasses import dataclass

from .pitch import Pitch


@dataclass(frozen=True)
class NoteEvent:
    """A single note in audio time, before it is snapped to a metrical grid."""

    onset_sec: float
    offset_sec: float
    pitch: Pitch
    velocity: int = 80
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.offset_sec < self.onset_sec:
            raise ValueError("offset_sec must be >= onset_sec")
        if not 0 <= self.velocity <= 127:
            raise ValueError("velocity must be in 0..127")

    @property
    def duration_sec(self) -> float:
        return self.offset_sec - self.onset_sec
