"""aitab.core — shared vocabulary for the AI Tablature Builder engine.

Foundation package: data types, stage interfaces, and pure helpers only. No DSP, no ML, no I/O
beyond (de)serialization of its own types. Every other package depends on this; this package
depends on nothing else in ``aitab``.
"""
from __future__ import annotations

from .audio import AudioRef, GuitarPart, Stem, StemClass
from .interfaces import (
    BeatTracker,
    GridSpec,
    GuitarPartSplitter,
    GuitarTranscriber,
    InputKind,
    NoteEventList,
    PartLayout,
    ProgressCallback,
    Quantizer,
    ScoreAssembler,
    ScoreExporter,
    SourceSeparator,
    TabArranger,
    TuningDetector,
)
from .notes import NoteEvent
from .pitch import Pitch
from .quantized import QuantizedNote
from .score import (
    Beat,
    Duration,
    Measure,
    Score,
    ScoreNote,
    Technique,
    Track,
    Voice,
)
from .tempo import TempoMap, TimeSignature
from .tuning import Tuning

__all__ = [
    # pitch / tuning
    "Pitch",
    "Tuning",
    # audio
    "AudioRef",
    "Stem",
    "StemClass",
    "GuitarPart",
    # notes / tempo / quantized
    "NoteEvent",
    "TempoMap",
    "TimeSignature",
    "QuantizedNote",
    # score model
    "Score",
    "Track",
    "Measure",
    "Voice",
    "Beat",
    "ScoreNote",
    "Duration",
    "Technique",
    # interfaces + params
    "SourceSeparator",
    "GuitarPartSplitter",
    "BeatTracker",
    "GuitarTranscriber",
    "TuningDetector",
    "Quantizer",
    "TabArranger",
    "ScoreAssembler",
    "ScoreExporter",
    "GridSpec",
    "InputKind",
    "PartLayout",
    "ProgressCallback",
    "NoteEventList",
]
