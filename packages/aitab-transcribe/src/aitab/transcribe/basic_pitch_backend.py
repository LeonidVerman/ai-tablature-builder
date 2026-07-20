"""BasicPitchTranscriber: Spotify Basic Pitch backend (Apache-2.0, CPU-friendly).

Basic Pitch is imported lazily so the package can be installed and its interface used even where
the (heavy, Python-version-sensitive) Basic Pitch dependency is absent. Import errors surface a
clear, actionable message.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any, cast

from aitab.core import GuitarTranscriber, NoteEvent, NoteEventList, Pitch, ProgressCallback, Stem

from .params import TranscribeParams
from .postfilter import postfilter

_IMPORT_HINT = (
    "Basic Pitch is not installed in this environment. It requires Python 3.11 and pulls in "
    "TensorFlow; install it into the engine venv with:\n"
    '    uv pip install --python .venv/Scripts/python.exe "basic-pitch[onnx]"\n'
    "See doc/design/06-transcription.md."
)


class BasicPitchTranscriber(GuitarTranscriber):
    def __init__(self, params: TranscribeParams | None = None) -> None:
        self.p = params or TranscribeParams()

    def transcribe(self, stem: Stem, *,
                   on_progress: ProgressCallback | None = None) -> NoteEventList:
        predict = self._load_predict()
        if on_progress:
            on_progress("transcribe", 0.0, f"Basic Pitch on {stem.audio.path.name}")

        _, _, note_events = predict(
            str(stem.audio.path),
            onset_threshold=self.p.onset_threshold,
            frame_threshold=self.p.frame_threshold,
            minimum_note_length=self.p.min_note_length_ms,
            minimum_frequency=self.p.min_frequency,
            maximum_frequency=self.p.max_frequency,
        )

        raw = [self._to_event(ev) for ev in note_events]
        filtered = postfilter(raw, self.p)
        if on_progress:
            on_progress("transcribe", 1.0, f"{len(filtered)} notes")
        return tuple(filtered)

    # -- internals --------------------------------------------------------------
    def _load_predict(self) -> Callable[..., Any]:
        try:
            from basic_pitch.inference import predict
        except ImportError as e:  # pragma: no cover - environment-dependent
            raise ImportError(_IMPORT_HINT) from e
        return cast("Callable[..., Any]", predict)

    def _to_event(self, ev: Any) -> NoteEvent:
        # Basic Pitch note event: (start_s, end_s, pitch_midi, amplitude, pitch_bend)
        start, end, midi, amplitude = ev[0], ev[1], int(ev[2]), float(ev[3])
        velocity = max(1, min(127, int(round(amplitude * 127))))
        return NoteEvent(
            onset_sec=float(start),
            offset_sec=float(max(end, start)),
            pitch=Pitch(midi=midi),        # v1: collapse pitch bend, use integer semitone
            velocity=velocity,
            confidence=max(0.0, min(1.0, amplitude)),
        )
