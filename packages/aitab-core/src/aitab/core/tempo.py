"""TempoMap: the single shared metrical grid (audio seconds <-> musical ticks).

Built exactly once per song and passed to every consumer. v1 assumes quarter-note beats
(the ``denominator`` of the time signature is 4) and a steady tempo, but the type itself does
not hardcode that.
"""
from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class TimeSignature:
    numerator: int
    denominator: int

    def __post_init__(self) -> None:
        if self.numerator <= 0 or self.denominator <= 0:
            raise ValueError("time signature parts must be positive")
        if self.denominator & (self.denominator - 1):
            raise ValueError("denominator must be a power of two")

    def __str__(self) -> str:
        return f"{self.numerator}/{self.denominator}"


@dataclass(frozen=True)
class TempoMap:
    """Bidirectional map between audio seconds and ticks.

    ``beats_sec`` are the perceived beat instants (one per quarter in v1). Tick 0 is the first
    beat; beat ``i`` sits at tick ``i * ppq``. Times between beats interpolate linearly; times
    outside the beat range extrapolate using the nearest inter-beat interval.
    """

    ppq: int
    beats_sec: tuple[float, ...]
    downbeat_indices: tuple[int, ...]
    time_signatures: tuple[tuple[int, TimeSignature], ...]
    confidence: float = 1.0

    def __post_init__(self) -> None:
        if self.ppq <= 0:
            raise ValueError("ppq must be positive")
        if len(self.beats_sec) < 2:
            raise ValueError("need at least 2 beats to define a grid")
        if list(self.beats_sec) != sorted(self.beats_sec):
            raise ValueError("beats_sec must be sorted ascending")
        if not self.time_signatures:
            raise ValueError("at least one time signature required")

    # --- helpers ---------------------------------------------------------------
    def _interval(self, i: int) -> float:
        """Seconds per beat around beat index ``i`` (clamped to valid neighbours)."""
        n = len(self.beats_sec)
        j = min(max(i, 0), n - 2)
        return self.beats_sec[j + 1] - self.beats_sec[j]

    # --- conversions -----------------------------------------------------------
    def sec_to_tick(self, t: float) -> int:
        beats = self.beats_sec
        if t <= beats[0]:
            beat_pos = (t - beats[0]) / self._interval(0)
        elif t >= beats[-1]:
            beat_pos = (len(beats) - 1) + (t - beats[-1]) / self._interval(len(beats) - 1)
        else:
            i = bisect_right(beats, t) - 1
            beat_pos = i + (t - beats[i]) / (beats[i + 1] - beats[i])
        return round(beat_pos * self.ppq)

    def tick_to_sec(self, tick: int) -> float:
        beats = self.beats_sec
        beat_pos = tick / self.ppq
        if beat_pos <= 0:
            return beats[0] + beat_pos * self._interval(0)
        if beat_pos >= len(beats) - 1:
            return beats[-1] + (beat_pos - (len(beats) - 1)) * self._interval(len(beats) - 1)
        i = int(beat_pos)
        frac = beat_pos - i
        return beats[i] + frac * (beats[i + 1] - beats[i])

    def beats_per_measure(self, measure_index: int = 0) -> int:
        """Quarter-note beats per measure for the time signature in effect (v1: denominator 4)."""
        ts = self.time_signature_at(measure_index)
        return ts.numerator * 4 // ts.denominator

    def time_signature_at(self, measure_index: int) -> TimeSignature:
        current = self.time_signatures[0][1]
        for start, ts in self.time_signatures:
            if start <= measure_index:
                current = ts
            else:
                break
        return current

    def measure_of_tick(self, tick: int) -> int:
        """0-based measure index containing a tick (assumes uniform meter in v1)."""
        beat_index = tick // self.ppq
        bpm = self.beats_per_measure(0)
        first_downbeat = self.downbeat_indices[0] if self.downbeat_indices else 0
        if beat_index < first_downbeat:
            return 0
        return (beat_index - first_downbeat) // bpm

    def display_tempo_bpm(self) -> float:
        """Smoothed single tempo for the score header (median of inter-beat intervals)."""
        diffs = [b - a for a, b in zip(self.beats_sec, self.beats_sec[1:], strict=False)]
        return 60.0 / median(diffs)
