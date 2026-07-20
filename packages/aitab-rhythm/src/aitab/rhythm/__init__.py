"""aitab.rhythm — tempo map assembly and quantization.

Milestone 1 ships only the deterministic halves: the manual constant-BPM TempoMap constructor
(``ManualTempoSpec``) and ``DefaultQuantizer``. Beat tracking (BeatTracker backends) and DAW
tempo-track import arrive in milestone 2.
"""
from __future__ import annotations

from .manual import ManualTempoSpec
from .quantize import DefaultQuantizer

__all__ = ["ManualTempoSpec", "DefaultQuantizer"]
