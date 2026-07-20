"""aitab.score — assemble quantized notes into the symbolic Score model."""
from __future__ import annotations

from aitab.core import Measure

from .assembler import DefaultScoreAssembler


def measure_duration_ticks(measure: Measure, ppq: int) -> int:
    """Total ticks a measure's (first) voice fills — for the sum invariant check."""
    if not measure.voices:
        return 0
    return sum(b.duration.ticks(ppq) for b in measure.voices[0].beats)


def expected_measure_ticks(measure: Measure, ppq: int) -> int:
    ts = measure.time_signature
    return ts.numerator * (ppq * 4 // ts.denominator)


__all__ = ["DefaultScoreAssembler", "measure_duration_ticks", "expected_measure_ticks"]
