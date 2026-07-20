"""End-to-end milestone-1 test: synthetic guitar WAV -> tab files.

Exercises the real pipeline (ingest -> Basic Pitch -> quantize -> arrange -> assemble ->
export). Skips if Basic Pitch is unavailable.
"""
from __future__ import annotations

from pathlib import Path

import guitarpro as gp
import numpy as np
import pytest
import soundfile as sf

from aitab.core import InputKind
from aitab.engine import Engine, EngineConfig, ManualTempoSpec
from aitab.engine.tuning_io import parse_inline

pytest.importorskip("basic_pitch.inference")

SR = 44100


def _pluck(freq: float, dur: float) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    env = np.exp(-4.0 * t)
    sig = sum((1.0 / h) * np.sin(2 * np.pi * freq * h * t) for h in (1, 2, 3))
    return (env * sig).astype(np.float32)


def _write_riff(path: Path) -> None:
    seq = [82.41, 98.0, 110.0, 98.0]  # E2 G2 A2 G2 at 120 bpm quarters
    audio = np.concatenate([_pluck(f, 0.5) for f in seq])
    audio = 0.9 * audio / np.max(np.abs(audio))
    sf.write(str(path), audio, SR)


def test_end_to_end_produces_valid_gp5(tmp_path: Path) -> None:
    wav = tmp_path / "riff.wav"
    _write_riff(wav)
    config = EngineConfig(cache_dir=tmp_path / "cache")
    result = Engine(config).transcribe(
        wav, out_dir=tmp_path / "out",
        tuning=parse_inline("E2 A2 D3 G3 B3 E4"),
        tempo=ManualTempoSpec(bpm=120.0),
        formats=("gp5", "midi", "musicxml"),
        input_kind=InputKind.GUITAR_STEM,
    )

    assert set(result.outputs) == {"gp5", "midi", "musicxml"}
    for path in result.outputs.values():
        assert path.exists() and path.stat().st_size > 0

    song = gp.parse(str(result.outputs["gp5"]))
    assert song.tempo == 120
    assert [s.value for s in song.tracks[0].strings] == [64, 59, 55, 50, 45, 40]
    assert result.tempo_map.display_tempo_bpm() == pytest.approx(120.0)


def test_cache_hit_second_run(tmp_path: Path) -> None:
    wav = tmp_path / "riff.wav"
    _write_riff(wav)
    config = EngineConfig(cache_dir=tmp_path / "cache")
    engine = Engine(config)
    kwargs = dict(out_dir=tmp_path / "out", tuning=parse_inline("E2 A2 D3 G3 B3 E4"),
                  tempo=ManualTempoSpec(bpm=120.0), formats=("gp5",))
    first = engine.transcribe(wav, **kwargs)          # type: ignore[arg-type]
    second = engine.transcribe(wav, **kwargs)         # type: ignore[arg-type]
    t_first = dict(first.report.timings)["transcribe"]
    t_second = dict(second.report.timings)["transcribe"]
    assert t_second < t_first        # cache hit is much faster
    assert first.report.note_count == second.report.note_count


def test_mix_input_not_supported_in_v1(tmp_path: Path) -> None:
    wav = tmp_path / "riff.wav"
    _write_riff(wav)
    with pytest.raises(NotImplementedError):
        Engine(EngineConfig(cache_dir=tmp_path / "cache")).transcribe(
            wav, out_dir=tmp_path / "out",
            tuning=parse_inline("E2 A2 D3 G3 B3 E4"),
            tempo=ManualTempoSpec(bpm=120.0),
            input_kind=InputKind.MIX,
        )
