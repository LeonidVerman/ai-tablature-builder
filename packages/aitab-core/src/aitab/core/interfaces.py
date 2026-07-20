"""Stage interfaces (ABCs) and small shared parameter types.

Every pipeline stage is one of these ABCs; backends implement them and register via entry
points. Methods are synchronous and pure (same inputs + params -> same outputs); progress is
reported through the optional ``on_progress`` callback, never stdout.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .audio import AudioRef, GuitarPart, Stem
from .notes import NoteEvent
from .quantized import QuantizedNote
from .score import Score
from .tempo import TempoMap
from .tuning import Tuning

# (stage_id, fraction_0_to_1, message)
ProgressCallback = Callable[[str, float, str], None]

NoteEventList = tuple[NoteEvent, ...]


class InputKind(Enum):
    MIX = "mix"                 # full stereo mix -> run separation + split
    GUITAR_STEM = "guitar_stem"  # already-isolated single guitar -> skip separation + split


class PartLayout(Enum):
    AUTO = "auto"               # decide part count from spatial analysis
    LR_CENTER = "lr_center"     # force rhythm-L / rhythm-R / center
    SINGLE = "single"           # treat the bucket as one part


@dataclass(frozen=True)
class GridSpec:
    """Quantization grid parameters."""

    subdivision: int = 16       # grid resolution as a note value (16 = sixteenth notes)
    swing: float = 0.0          # 0 = straight; reserved, unused in v1
    chord_window_ms: float = 30.0
    allow_triplets: bool = False  # reserved, unused in v1

    def __post_init__(self) -> None:
        if self.subdivision not in (4, 8, 16, 32, 64):
            raise ValueError("subdivision must be one of 4, 8, 16, 32, 64")


class SourceSeparator(ABC):
    @abstractmethod
    def separate(self, mix: AudioRef, *,
                 on_progress: ProgressCallback | None = None) -> list[Stem]: ...


class GuitarPartSplitter(ABC):
    @abstractmethod
    def split(self, guitar_bucket: Stem, *, layout: PartLayout = PartLayout.AUTO,
              on_progress: ProgressCallback | None = None) -> list[Stem]: ...


class BeatTracker(ABC):
    @abstractmethod
    def track(self, mix: AudioRef, evidence: tuple[Stem, ...] = (), *,
              on_progress: ProgressCallback | None = None) -> TempoMap: ...


class GuitarTranscriber(ABC):
    @abstractmethod
    def transcribe(self, stem: Stem, *,
                   on_progress: ProgressCallback | None = None) -> NoteEventList: ...


class TuningDetector(ABC):
    @abstractmethod
    def detect(self, stems: tuple[Stem, ...],
               notes: dict[GuitarPart, NoteEventList]) -> Tuning: ...


class Quantizer(ABC):
    @abstractmethod
    def quantize(self, notes: NoteEventList, tempo_map: TempoMap, *,
                 grid: GridSpec) -> tuple[QuantizedNote, ...]: ...


class TabArranger(ABC):
    @abstractmethod
    def arrange(self, notes: tuple[QuantizedNote, ...],
                tuning: Tuning) -> tuple[QuantizedNote, ...]: ...


class ScoreAssembler(ABC):
    @abstractmethod
    def assemble(self, per_track: dict[GuitarPart, tuple[QuantizedNote, ...]],
                 tuning: Tuning, tempo_map: TempoMap, *, title: str = "") -> Score: ...


class ScoreExporter(ABC):
    format_id: str

    @abstractmethod
    def export(self, score: Score, out_path: Path) -> Path: ...
