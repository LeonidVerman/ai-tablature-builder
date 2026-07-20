"""Smoke test for the Basic Pitch backend on synthetic audio.

Validates wiring (audio -> note events -> post-filter), not model accuracy. Skips cleanly if
Basic Pitch is not installed in the environment.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from aitab.core import AudioRef, GuitarPart, Stem, StemClass
from aitab.transcribe import BasicPitchTranscriber, TranscribeParams

pytest.importorskip("basic_pitch.inference")

SR = 22050


def _pluck(freq: float, dur: float, sr: int = SR) -> np.ndarray:
    """A simple decaying harmonic tone, more instrument-like than a pure sine."""
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    env = np.exp(-3.0 * t)
    sig = sum((1.0 / h) * np.sin(2 * np.pi * freq * h * t) for h in (1, 2, 3, 4))
    return (env * sig).astype(np.float32)


def _write_riff(path: Path) -> None:
    freqs = [82.41, 110.0, 146.83, 110.0]  # E2, A2, D3, A2
    audio = np.concatenate([_pluck(f, 0.6) for f in freqs])
    audio = 0.9 * audio / np.max(np.abs(audio))
    sf.write(str(path), audio, SR)


def _stem(path: Path) -> Stem:
    info = sf.info(str(path))
    ref = AudioRef(path=path, sample_rate=info.samplerate, channels=info.channels,
                   duration_sec=info.duration)
    return Stem(audio=ref, stem_class=StemClass.GUITAR, part=GuitarPart.FULL)


def test_basic_pitch_returns_sane_events(tmp_path: Path) -> None:
    wav = tmp_path / "riff.wav"
    _write_riff(wav)
    params = TranscribeParams(range_min_midi=36, range_max_midi=88)
    events = BasicPitchTranscriber(params).transcribe(_stem(wav))

    assert isinstance(events, tuple)
    # every surviving event is within the range gate and well-formed
    for e in events:
        assert 36 <= e.pitch.midi <= 88
        assert e.offset_sec >= e.onset_sec
        assert 0.0 <= e.confidence <= 1.0
    # sorted by (onset, pitch)
    keys = [(e.onset_sec, e.pitch.midi) for e in events]
    assert keys == sorted(keys)
    # the synthetic tones are strong; expect at least one detected note
    assert len(events) >= 1
