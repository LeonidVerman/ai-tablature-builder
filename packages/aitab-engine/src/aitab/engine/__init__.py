"""aitab.engine — pipeline runner, artifact cache, and the host-agnostic public API."""
from __future__ import annotations

from aitab.rhythm import ManualTempoSpec

from .config import EngineConfig
from .engine import Engine, StageReport, TranscriptionResult
from .tuning_io import parse_file, parse_inline, resolve_tuning

__all__ = [
    "Engine",
    "EngineConfig",
    "TranscriptionResult",
    "StageReport",
    "ManualTempoSpec",
    "resolve_tuning",
    "parse_inline",
    "parse_file",
]
