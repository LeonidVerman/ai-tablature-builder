"""aitab.transcribe — guitar audio -> note events.

Default backend: Spotify Basic Pitch (Apache-2.0), imported lazily. The heavier MT3-class
backends are future work behind the same GuitarTranscriber interface.
"""
from __future__ import annotations

from .basic_pitch_backend import BasicPitchTranscriber
from .params import TranscribeParams
from .postfilter import postfilter

__all__ = ["BasicPitchTranscriber", "TranscribeParams", "postfilter"]
