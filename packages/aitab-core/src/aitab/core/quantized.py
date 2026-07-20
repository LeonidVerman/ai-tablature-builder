"""QuantizedNote: a note snapped to the TempoMap grid, optionally with a (string, fret)."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .pitch import Pitch


@dataclass(frozen=True)
class QuantizedNote:
    """A note in tick space. ``string``/``fret`` are filled by tab arrangement."""

    tick: int
    duration_ticks: int
    pitch: Pitch
    velocity: int = 80
    confidence: float = 1.0
    string: int | None = None
    fret: int | None = None
    snap_error_ms: float = 0.0

    def __post_init__(self) -> None:
        if self.duration_ticks <= 0:
            raise ValueError("duration_ticks must be positive")

    @property
    def end_tick(self) -> int:
        return self.tick + self.duration_ticks

    @property
    def has_position(self) -> bool:
        return self.string is not None and self.fret is not None

    def with_position(self, string: int, fret: int) -> QuantizedNote:
        return replace(self, string=string, fret=fret)
