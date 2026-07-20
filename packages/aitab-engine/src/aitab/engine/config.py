"""Engine configuration — all tunables in one serializable place."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from aitab.core import GridSpec
from aitab.transcribe import TranscribeParams


@dataclass(frozen=True)
class EngineConfig:
    cache_dir: Path = field(default_factory=lambda: Path(".aitab-cache"))
    use_cache: bool = True
    target_sample_rate: int = 44100
    loudness_lufs: float = -18.0
    grid: GridSpec = field(default_factory=GridSpec)
    transcribe: TranscribeParams = field(default_factory=TranscribeParams)
    transcriber_backend: str = "basic-pitch"   # reserved for entry-point selection
