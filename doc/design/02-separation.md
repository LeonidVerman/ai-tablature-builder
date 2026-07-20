# 02 — Stage A: Class Separation (`aitab-separation`)

Split the stereo mix into instrument-class stems. This stage is **AI, off-the-shelf models
only** — we do not train separators. Our code is orchestration, post-processing, and the
backend abstraction.

## Responsibilities

Input: preprocessed mix (`AudioRef`, stereo, 44.1 kHz).
Output: `list[Stem]` containing at least:
- `GUITAR` bucket (stereo — Stage B needs the spatial image intact; **never mono-fold it**)
- `BASS`, `DRUMS` stems (stereo) — not transcribed in v1, but kept as **beat-tracking
  evidence** (see `04-rhythm.md`) and cached for future scope expansion
- `VOCALS`, `OTHER` — produced by the model, cached, otherwise unused in v1

## Backend design

`SourceSeparator` implementations, discovered via entry points:

| Backend | Model | License | Role |
|---|---|---|---|
| `demucs6` (default) | htdemucs_6s (explicit guitar stem) | MIT code + weights | v1 default; CPU-capable |
| `demucs4+carve` | htdemucs_ft 4-stem; guitar ≈ "other" minus bleed | MIT | fallback/experiment |
| `audio-separator` | UVR/MDX/Roformer zoo | wrapper MIT; models vary, often NC | prototype-only, optional package, never a default |

Notes:
- htdemucs_6s's guitar stem is the direct route to a guitar bucket, but its guitar/piano
  quality is below the 4-stem models' bass/drums quality — this is the known accuracy ceiling
  of the whole pipeline (garbage in downstream). Ensembling (mask/output averaging across
  models) is a known quality lever; design the backend interface so an `EnsembleSeparator`
  composing 2+ backends is just another implementation. Not in v1 default (CPU cost).
- Roformer-class checkpoints: best quality, unclear weights licenses, impractical on our CPU —
  documented as a future cloud-backend option, quarantined per the licensing rule.

## Processing details

1. Run the model on the full mix. On CPU expect ~5–15 min/song (i7-8559U): acceptable because
   the artifact cache makes it once-per-song (see `09-engine.md`). Chunked processing with
   overlap-add follows the model's own defaults (Demucs handles segmenting internally).
2. **Post-filtering (bleed mitigation), applied to the guitar bucket:**
   - noise-gate frames where guitar-stem energy is < X dB below the mix (kills residual
     drum/vocal bleed that later becomes phantom notes);
   - optional high-pass at ~70 Hz (below guitar range even downtuned to ~D2/C2; removes
     kick/bass rumble bleed). Threshold parameters are stage params → part of the cache key.
3. Emit all stems as float32 WAV artifacts with content hashes.

## Failure/edge policy

- Song with no guitar: guitar bucket will be near-silent; stage still emits it, and the
  downstream empty-track policy (see `03-guitar-split.md`, `08-score-and-export.md`) drops
  empty tracks at assembly time.
- Mono input: upstream ingestion duplicates to stereo; Stage B will then find everything
  "center" — correct behavior by construction.

## Dependencies

`aitab-core`, `demucs` (brings PyTorch), `soundfile`, `numpy`. PyTorch is quarantined here and
in `aitab-transcribe`; no other package may depend on it.
