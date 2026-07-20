"""Engine: the host-agnostic public API that wires the milestone-1 pipeline.

Milestone 1 = tab from an already-isolated guitar stem + supplied tuning + supplied fixed tempo.
Separation, guitar split, beat tracking, and tuning detection are later milestones; when their
inputs are supplied (as they are here) their stages are skipped. No stdout, no prompts: progress
is reported through ``on_progress`` and diagnostics through the returned StageReport.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from aitab.core import (
    GuitarPart,
    InputKind,
    NoteEventList,
    ProgressCallback,
    Score,
    Stem,
    StemClass,
    TempoMap,
    Tuning,
)
from aitab.export import get_exporter
from aitab.rhythm import DefaultQuantizer, ManualTempoSpec
from aitab.score import DefaultScoreAssembler
from aitab.tab import DpTabArranger
from aitab.transcribe import BasicPitchTranscriber

from . import cache
from .config import EngineConfig
from .ingest import ingest


@dataclass
class StageReport:
    timings: list[tuple[str, float]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    note_count: int = 0
    unplayable_count: int = 0

    def add(self, stage: str, seconds: float) -> None:
        self.timings.append((stage, round(seconds, 3)))


@dataclass(frozen=True)
class TranscriptionResult:
    outputs: dict[str, Path]
    score: Score
    tuning: Tuning
    tempo_map: TempoMap
    report: StageReport


TempoInput = TempoMap | ManualTempoSpec


class Engine:
    def __init__(self, config: EngineConfig | None = None) -> None:
        self.config = config or EngineConfig()

    def transcribe(self, audio_path: Path, *, out_dir: Path,
                   tuning: Tuning, tempo: TempoInput,
                   formats: tuple[str, ...] = ("gp5",),
                   input_kind: InputKind = InputKind.GUITAR_STEM,
                   on_progress: ProgressCallback | None = None) -> TranscriptionResult:
        if input_kind is InputKind.MIX:
            raise NotImplementedError(
                "Full-mix input needs source separation + guitar split (milestone 4). "
                "For milestone 1 pass an isolated guitar stem (input_kind=GUITAR_STEM)."
            )
        report = StageReport()
        out_dir.mkdir(parents=True, exist_ok=True)

        # Stage 0 — ingestion.
        audio = self._timed(report, "ingest", lambda: ingest(
            audio_path, self.config.cache_dir,
            target_sr=self.config.target_sample_rate,
            loudness_lufs=self.config.loudness_lufs))
        stem = Stem(audio=audio, stem_class=StemClass.GUITAR, part=GuitarPart.FULL,
                    label="Guitar")

        # Tempo — build the shared grid from the supplied spec (skip beat tracking).
        tempo_map = tempo.build(audio.duration_sec) if isinstance(tempo, ManualTempoSpec) \
            else tempo

        # Stage 3 — transcription (cached).
        notes = self._timed(report, "transcribe",
                            lambda: self._transcribe(stem, audio.content_hash, on_progress))
        report.note_count = len(notes)

        # Stage 5 — quantization.
        quantized = self._timed(report, "quantize", lambda: DefaultQuantizer().quantize(
            notes, tempo_map, grid=self.config.grid))

        # Stage 6 — tab arrangement (uses the supplied general Tuning).
        arranged = self._timed(report, "arrange",
                               lambda: DpTabArranger().arrange(quantized, tuning))
        report.unplayable_count = sum(1 for n in arranged if n.confidence == 0.0)
        if report.unplayable_count:
            report.warnings.append(
                f"{report.unplayable_count} note(s) were out of range for the given tuning and "
                "were octave-shifted/flagged (confidence 0).")

        # Stage 7 — score assembly.
        score = self._timed(report, "assemble", lambda: DefaultScoreAssembler().assemble(
            {GuitarPart.FULL: arranged}, tuning, tempo_map, title=audio_path.stem))

        # Stage 8 — export.
        outputs = self._timed(report, "export",
                              lambda: self._export(score, out_dir, audio_path.stem, formats))

        return TranscriptionResult(outputs=outputs, score=score, tuning=tuning,
                                   tempo_map=tempo_map, report=report)

    # -- internals --------------------------------------------------------------
    def _transcribe(self, stem: Stem, audio_hash: str,
                    on_progress: ProgressCallback | None) -> NoteEventList:
        params = self.config.transcribe
        key = cache.transcribe_key(audio_hash, repr(params))
        if self.config.use_cache:
            cached = cache.load_notes(self.config.cache_dir, key)
            if cached is not None:
                if on_progress:
                    on_progress("transcribe", 1.0, f"cache hit ({len(cached)} notes)")
                return cached
        notes = BasicPitchTranscriber(params).transcribe(stem, on_progress=on_progress)
        if self.config.use_cache:
            cache.store_notes(self.config.cache_dir, key, notes)
        return notes

    def _export(self, score: Score, out_dir: Path, stem_name: str,
                formats: tuple[str, ...]) -> dict[str, Path]:
        ext = {"midi": ".mid", "musicxml": ".musicxml", "gp5": ".gp5", "gpif": ".gp"}
        outputs: dict[str, Path] = {}
        for fmt in formats:
            exporter = get_exporter(fmt)
            out_path = out_dir / f"{stem_name}{ext.get(fmt, '.' + fmt)}"
            outputs[fmt] = exporter.export(score, out_path)
        return outputs

    def _timed(self, report: StageReport, name: str, fn: Callable[[], _T]) -> _T:
        start = time.perf_counter()
        result = fn()
        report.add(name, time.perf_counter() - start)
        return result


_T = TypeVar("_T")
