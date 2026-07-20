"""Audio references and stems exchanged between pipeline stages.

Stages pass audio as file references + metadata (not in-memory arrays) so every stage boundary
can be a cacheable, process-independent artifact.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class StemClass(Enum):
    GUITAR = "guitar"
    BASS = "bass"
    DRUMS = "drums"
    VOCALS = "vocals"
    OTHER = "other"
    MIX = "mix"


class GuitarPart(Enum):
    """Which guitar part a stem represents. FULL = the unsplit guitar bucket."""

    RHYTHM_L = "rhythm_l"
    RHYTHM_R = "rhythm_r"
    CENTER = "center"
    FULL = "full"


@dataclass(frozen=True)
class AudioRef:
    """A reference to a decoded audio file in the artifact store."""

    path: Path
    sample_rate: int
    channels: int
    duration_sec: float
    content_hash: str = ""

    def __post_init__(self) -> None:
        if self.channels not in (1, 2):
            raise ValueError(f"channels must be 1 or 2, got {self.channels}")
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")


@dataclass(frozen=True)
class Stem:
    """An isolated audio stream tagged with its instrument class (and guitar part)."""

    audio: AudioRef
    stem_class: StemClass
    part: GuitarPart | None = None
    label: str = ""
    doubled_with: GuitarPart | None = None
