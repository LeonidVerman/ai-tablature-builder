"""Tuning: a general per-string open-pitch description for 6..10 string guitars.

Nothing in the engine may assume standard intervals, a particular open pitch, or 6 strings.
The v1 auto-detector only ever *produces* standard / uniformly-downtuned tunings, but every
consumer (tab arrangement, score assembly, export) works against this full contract.
"""
from __future__ import annotations

from dataclasses import dataclass

from .pitch import Pitch

MIN_STRINGS = 6
MAX_STRINGS = 10

# Extended standard tuning, LOW string to HIGH, enough for up to 10 strings.
# The top 6 are standard 6-string EADGBE; taking the top N gives the usual N-string standard.
_EXTENDED_STANDARD_LOW_TO_HIGH = [
    "G#0", "C#1", "F#1", "B1", "E2", "A2", "D3", "G3", "B3", "E4",
]


@dataclass(frozen=True)
class Tuning:
    """Open-string pitches, string 1 (highest-pitched, bottom tab line) first.

    ``strings[0]`` is the thinnest/highest string (tab line 1); ``strings[-1]`` is the
    lowest. Length must be in [6, 10].
    """

    strings: tuple[Pitch, ...]
    a4_offset_cents: float = 0.0

    def __post_init__(self) -> None:
        n = len(self.strings)
        if not MIN_STRINGS <= n <= MAX_STRINGS:
            raise ValueError(f"tuning must have {MIN_STRINGS}..{MAX_STRINGS} strings, got {n}")

    @staticmethod
    def standard(n_strings: int = 6) -> Tuning:
        if not MIN_STRINGS <= n_strings <= MAX_STRINGS:
            raise ValueError(f"n_strings must be {MIN_STRINGS}..{MAX_STRINGS}, got {n_strings}")
        low_to_high = _EXTENDED_STANDARD_LOW_TO_HIGH[-n_strings:]
        high_to_low = list(reversed(low_to_high))
        return Tuning(strings=tuple(Pitch.from_name(x) for x in high_to_low))

    @staticmethod
    def from_low_to_high(names_or_pitches: list[str] | list[Pitch],
                         a4_offset_cents: float = 0.0) -> Tuning:
        """Build from a low-to-high listing (the spoken/DAW convention).

        Accepts pitch names ('E2') or Pitch objects. Stored internally high-to-low.
        """
        pitches = [p if isinstance(p, Pitch) else Pitch.from_name(p) for p in names_or_pitches]
        return Tuning(strings=tuple(reversed(pitches)), a4_offset_cents=a4_offset_cents)

    def transposed(self, semitones: int) -> Tuning:
        return Tuning(
            strings=tuple(p.transposed(semitones) for p in self.strings),
            a4_offset_cents=self.a4_offset_cents,
        )

    @property
    def n_strings(self) -> int:
        return len(self.strings)

    @property
    def lowest(self) -> Pitch:
        return self.strings[-1]

    @property
    def highest(self) -> Pitch:
        return self.strings[0]

    def open_pitch(self, string_index: int) -> Pitch:
        """Open pitch of a 1-based string index (string 1 = highest)."""
        if not 1 <= string_index <= self.n_strings:
            raise ValueError(f"string index {string_index} out of range 1..{self.n_strings}")
        return self.strings[string_index - 1]

    def candidate_positions(self, pitch: Pitch, max_fret: int = 24) -> list[tuple[int, int]]:
        """All playable (string_index_1based, fret) positions for a pitch.

        Fret is the semitone distance above the open string; cents are ignored (a fret is an
        integer semitone). Returned sorted by string then fret.
        """
        out: list[tuple[int, int]] = []
        for idx in range(1, self.n_strings + 1):
            fret = pitch.midi - self.open_pitch(idx).midi
            if 0 <= fret <= max_fret:
                out.append((idx, fret))
        return out

    def describe(self) -> str:
        """Human-readable low-to-high listing, e.g. 'E2 A2 D3 G3 B3 E4'."""
        return " ".join(p.name for p in reversed(self.strings))
