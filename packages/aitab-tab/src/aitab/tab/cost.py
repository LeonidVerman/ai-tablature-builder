"""Cost weights and functions for tab arrangement. Tunable; defaults calibrated on the corpus."""
from __future__ import annotations

from dataclasses import dataclass

# A voicing: for each note in a chord event, its (string_1based, fret).
Voicing = tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class CostWeights:
    high_fret: float = 1.0        # per fret above the comfort threshold
    comfort_fret: int = 12
    span: float = 1.5             # per (span-1)^2 among fretted strings
    open_bonus: float = 0.5       # subtracted per open string used
    low_position: float = 0.30    # per mean fret (mild preference for low positions)
    move: float = 0.45            # per fret of hand travel between events


def _fretted(voicing: Voicing) -> list[int]:
    return [f for _, f in voicing if f > 0]


def hand_position(voicing: Voicing) -> int:
    """Representative fret of the hand: lowest fretted note, or 0 if all open."""
    fretted = _fretted(voicing)
    return min(fretted) if fretted else 0


def local_cost(voicing: Voicing, w: CostWeights) -> float:
    frets = [f for _, f in voicing]
    fretted = _fretted(voicing)
    cost = 0.0
    for f in fretted:
        if f > w.comfort_fret:
            cost += w.high_fret * (f - w.comfort_fret)
    if len(fretted) >= 2:
        span = max(fretted) - min(fretted)
        cost += w.span * (span ** 2)
    cost -= w.open_bonus * (len(frets) - len(fretted))
    if frets:
        cost += w.low_position * (sum(frets) / len(frets))
    return cost


def transition_cost(prev: Voicing, cur: Voicing, w: CostWeights) -> float:
    return w.move * abs(hand_position(cur) - hand_position(prev))
