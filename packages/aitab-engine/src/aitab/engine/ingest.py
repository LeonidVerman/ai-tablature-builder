"""Stage 0 — ingestion: decode, resample, loudness-normalize into a cached WAV artifact."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from aitab.core import AudioRef


def _content_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _load(path: Path) -> tuple[np.ndarray, int]:
    try:
        data, sr = sf.read(str(path), dtype="float32", always_2d=False)
        return data, int(sr)
    except Exception:  # noqa: BLE001 - fall back to librosa for mp3/other containers
        import librosa
        data, sr = librosa.load(str(path), sr=None, mono=False)
        return np.asarray(data, dtype=np.float32).T if data.ndim > 1 else data, int(sr)


def ingest(path: Path, cache_dir: Path, *, target_sr: int = 44100,
           loudness_lufs: float = -18.0) -> AudioRef:
    """Decode ``path`` to a normalized float32 WAV in the cache and return its AudioRef."""
    src_hash = _content_hash(path)
    out_dir = cache_dir / "ingest"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{src_hash}_{target_sr}.wav"

    data, sr = _load(path)
    if sr != target_sr:
        import librosa
        resampled = librosa.resample(data.T if data.ndim > 1 else data,
                                     orig_sr=sr, target_sr=target_sr, axis=-1)
        data = resampled.T if data.ndim > 1 else resampled
        sr = target_sr

    channels = 1 if data.ndim == 1 else data.shape[1]
    meter = pyln.Meter(sr)
    loudness = meter.integrated_loudness(data)
    if np.isfinite(loudness):
        data = pyln.normalize.loudness(data, loudness, loudness_lufs)
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak > 1.0:
        data = data / peak

    sf.write(str(out_path), data, sr, subtype="FLOAT")
    duration = (data.shape[0] if data.ndim else len(data)) / sr
    return AudioRef(path=out_path, sample_rate=sr, channels=channels,
                    duration_sec=float(duration), content_hash=src_hash)
