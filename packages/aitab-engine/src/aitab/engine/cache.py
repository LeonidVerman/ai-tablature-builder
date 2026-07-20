"""Content-addressed artifact cache for expensive stages (v1: transcription).

Keying = hash(stage id + stage impl version + params + input content hash). A hit skips the
stage entirely — this is what makes re-runs on the same audio instant.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from aitab.core import NoteEvent, NoteEventList, Pitch

_TRANSCRIBE_VERSION = "1"   # bump on behaviour change to invalidate stale entries


def transcribe_key(audio_hash: str, params_repr: str) -> str:
    raw = f"transcribe|{_TRANSCRIBE_VERSION}|{audio_hash}|{params_repr}"
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def load_notes(cache_dir: Path, key: str) -> NoteEventList | None:
    path = cache_dir / "transcribe" / f"{key}.json"
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        NoteEvent(
            onset_sec=e["on"], offset_sec=e["off"],
            pitch=Pitch(midi=e["midi"], cents=e.get("cents", 0.0)),
            velocity=e["vel"], confidence=e["conf"],
        )
        for e in payload
    )


def store_notes(cache_dir: Path, key: str, notes: NoteEventList) -> None:
    path = cache_dir / "transcribe" / f"{key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {"on": n.onset_sec, "off": n.offset_sec, "midi": n.pitch.midi,
         "cents": n.pitch.cents, "vel": n.velocity, "conf": n.confidence}
        for n in notes
    ]
    path.write_text(json.dumps(payload), encoding="utf-8")
