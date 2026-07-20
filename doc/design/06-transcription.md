# 06 — Guitar Transcription (`aitab-transcribe`)

Audio (one guitar stem) → `NoteEventList` (pitch, onset, offset, velocity, confidence).
This is the accuracy bottleneck of the whole pipeline (polyphonic guitar transcription is
genuinely hard); design accordingly: swappable backends, aggressive post-filtering, and
honest confidence propagation.

## Backend design

`GuitarTranscriber` implementations via entry points:

| Backend | Model | License | Notes |
|---|---|---|---|
| `basic-pitch` (default) | Spotify Basic Pitch | Apache-2.0 ✅ | Lightweight (runs fine on our CPU), polyphonic, pitch-bend aware; instrument-agnostic |
| `mt3` (future) | Google MT3 | Apache-2.0 code; weights/training-data verify | Higher ceiling, transformer, heavy — likely a cloud/GPU backend later |
| `onsets-frames-guitar` (future) | GuitarSet-finetuned variants | verify | If a guitar-specific checkpoint with clean licensing emerges |

Basic Pitch is the right v1 default: permissive, CPU-friendly, decent on distorted guitar,
and it emits per-note confidence natively.

## Post-processing (ours, deterministic — where much of the practical accuracy lives)

Applied to raw model output, in order; every step's parameters are stage params (cache key):

1. **Range gate:** drop events outside the playable range implied by a *generous* guitar
   assumption (C2..E6 — deliberately wider than the detected tuning, since tuning detection
   runs *after* transcription and consumes its output; circularity is avoided by gating on
   physics, not on the detected tuning).
2. **Confidence gate:** drop events below threshold (default conservative; tuned on corpus).
   Separation bleed shows up here as low-confidence phantom notes — this gate plus the
   separation-stage noise gate are the two bleed defenses.
3. **Duration floor:** drop < ~40 ms events (spurious onsets).
4. **Overlap cleanup:** merge same-pitch events with < 20 ms gaps; trim overlapping
   same-pitch events.
5. **Polyphony cap:** at any instant keep the N most confident simultaneous notes,
   N = `tuning-independent cap of 6` (a guitar can't sound more than its string count;
   we use 6 in v1 detection scope, but the cap is a parameter fed later from `Tuning` when
   the pipeline is re-run — v1 keeps it simple and static).
6. **Cents handling:** Basic Pitch emits pitch bends; v1 collapses each event to its median
   pitch (`Pitch.midi` + `cents`). Bend *notation* is out of scope (no techniques in v1), but
   preserving the cents median feeds tuning detection's `a4_offset_cents`.

## Per-part transcription

Each guitar part stem (RHYTHM_L, RHYTHM_R, CENTER) is transcribed independently with the same
backend and parameters. Doubled parts (marked `doubled_with` by Stage B) are still transcribed
separately — their differences are real musical content (the user's stated case).

## Evaluation

Note-level F-measure (onset ±50 ms, pitch exact) against corpus ground truth via `mir_eval`
(MIT license). Expectations set honestly: real-world distorted-guitar F-measures are well
below piano-transcription numbers; the corpus riffs are the benchmark, not full songs.

## Dependencies

`aitab-core`, `basic-pitch` (brings TensorFlow **or** its ONNX/CoreML runtime — prefer the
ONNX runtime path to keep the footprint sane), `numpy`. ML frameworks stay quarantined here
per the dependency rules.
