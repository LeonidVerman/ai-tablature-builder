"""Decompose a tick span into a sequence of notated durations (tied when more than one)."""
from __future__ import annotations

from aitab.core import Duration

_VALUES = (1, 2, 4, 8, 16, 32, 64)


def _catalog(ppq: int) -> list[tuple[int, Duration]]:
    """(ticks, Duration) for every base and single-dotted value, descending by ticks."""
    out: list[tuple[int, Duration]] = []
    for v in _VALUES:
        for dots in (1, 0):  # prefer dotted (fewer, longer notes) at equal position
            d = Duration(v, dots=dots)
            out.append((d.ticks(ppq), d))
    out.sort(key=lambda x: x[0], reverse=True)
    return out


def decompose(ticks: int, ppq: int) -> list[Duration]:
    """Greedy decomposition of ``ticks`` into notated durations, largest first.

    For the v1 straight grid (multiples of a sixteenth) this yields the conventional tied-note
    spelling, e.g. 5 sixteenths -> quarter + sixteenth.
    """
    if ticks <= 0:
        raise ValueError("ticks must be positive")
    catalog = _catalog(ppq)
    smallest = catalog[-1][0]
    remaining = ticks
    pieces: list[Duration] = []
    while remaining > 0:
        for tk, dur in catalog:
            if tk <= remaining:
                pieces.append(dur)
                remaining -= tk
                break
        else:
            # Not exactly representable on the notated grid; emit the smallest and stop to
            # avoid a non-terminating loop. (Should not happen on the v1 straight grid.)
            pieces.append(catalog[-1][1])
            remaining -= smallest
            if remaining < 0:
                break
    return pieces
