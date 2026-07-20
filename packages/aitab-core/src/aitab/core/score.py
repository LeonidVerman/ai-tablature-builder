"""The internal symbolic score model.

Deliberately shaped like a Guitar Pro score (tracks -> measures -> voices -> beats -> notes) so
export is a near-direct mapping. music21 is used only *inside* the MusicXML exporter, never as
this model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Flag, auto

from .audio import GuitarPart
from .pitch import Pitch
from .tempo import TimeSignature
from .tuning import Tuning


class Technique(Flag):
    """Playing techniques. Reserved for later; v1 always uses NONE."""

    NONE = 0
    BEND = auto()
    SLIDE = auto()
    HAMMER_ON = auto()
    PULL_OFF = auto()
    PALM_MUTE = auto()
    HARMONIC = auto()
    VIBRATO = auto()


# Notated note values keyed by their denominator (1 = whole, 4 = quarter, 16 = sixteenth ...).
_VALID_VALUES = frozenset({1, 2, 4, 8, 16, 32, 64})


@dataclass(frozen=True)
class Duration:
    """A single notated duration: a base value with dots and an optional tuplet ratio."""

    value: int                     # denominator: 1=whole, 2=half, 4=quarter, 8, 16, 32, 64
    dots: int = 0
    tuplet: tuple[int, int] | None = None   # (actual, normal), e.g. (3, 2) for a triplet

    def __post_init__(self) -> None:
        if self.value not in _VALID_VALUES:
            raise ValueError(f"invalid note value {self.value}")
        if not 0 <= self.dots <= 3:
            raise ValueError("dots must be 0..3")

    def ticks(self, ppq: int) -> int:
        base = ppq * 4 // self.value
        mult = 1 << self.dots                    # 2**dots, kept integer for mypy
        total = base * ((mult << 1) - 1) // mult  # dotted sum: base * (2 - 2**-dots)
        if self.tuplet is not None:
            actual, normal = self.tuplet
            total = total * normal // actual
        return total


@dataclass(frozen=True)
class ScoreNote:
    string: int
    fret: int
    pitch: Pitch
    velocity: int = 80
    tie_next: bool = False          # this note is tied into the following beat's note
    confidence: float = 1.0
    technique: Technique = Technique.NONE


@dataclass(frozen=True)
class Beat:
    """A rhythmic position holding zero (rest) or more simultaneous notes (a chord)."""

    start_tick: int
    duration: Duration
    notes: tuple[ScoreNote, ...] = ()
    is_rest: bool = False

    def __post_init__(self) -> None:
        if self.is_rest and self.notes:
            raise ValueError("a rest beat cannot have notes")


@dataclass(frozen=True)
class Voice:
    beats: tuple[Beat, ...] = ()


@dataclass(frozen=True)
class Measure:
    index: int
    time_signature: TimeSignature
    voices: tuple[Voice, ...] = ()


@dataclass(frozen=True)
class Track:
    name: str
    tuning: Tuning
    midi_program: int = 30          # 30 = distortion guitar (GM)
    part: GuitarPart | None = None
    measures: tuple[Measure, ...] = ()


@dataclass(frozen=True)
class Score:
    title: str
    tempo_bpm: float
    ppq: int = 960
    tracks: tuple[Track, ...] = field(default_factory=tuple)
