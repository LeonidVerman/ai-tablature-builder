# 09 — Engine: Pipeline Runner, Artifact Cache, Public API (`aitab-engine`)

The only package that imports multiple subsystems. It wires stages together, owns caching and
configuration, and exposes the public API that hosts (CLI, desktop, web) consume. Per the
agreed C7 decision: **no Prefect/Celery/queues in v1** — a plain in-process runner whose
stage boundaries are queue-ready for a future SaaS host.

## Public API (host-agnostic — agreed A1)

```python
class Engine:
    def __init__(self, config: EngineConfig = EngineConfig()): ...

    def transcribe(self, audio_path: Path, *,
                   out_dir: Path,
                   formats: tuple[str, ...] = ("gp5",),        # ScoreExporter format_ids
                   # Supplied inputs skip the corresponding stage (see "Skip-when-supplied").
                   tuning: Tuning | None = None,               # milestone 1: always supplied
                   tempo: TempoMap | ManualTempoSpec | None = None,  # milestone 1: supplied
                   input_kind: InputKind = InputKind.MIX,      # GUITAR_STEM in milestone 1
                   on_progress: ProgressCallback | None = None,
                   ) -> TranscriptionResult: ...
```

### Skip-when-supplied (the mechanism that makes the reversed build order work)

A stage runs only if its output is not already provided:
- `input_kind=GUITAR_STEM` → skip separation (02) and guitar split (03); the single input is
  treated as one guitar part (`GuitarPart.FULL` unless a `part` is named).
- `tuning=` provided → skip tuning detection (05).
- `tempo=` provided → skip beat tracking (04's perception half); the quantizer still runs.

Milestone 1 supplies all three, so only transcription → quantize → tab → score → export
execute. Later milestones drop the supplied arguments as detectors come online. This is also
the queue-friendly property a SaaS host relies on (each stage is independently invocable).

### Manual tempo input (`ManualTempoSpec`)

Milestone 1 = fixed tempo only. The spec builds a constant-BPM `TempoMap`:

```python
@dataclass(frozen=True)
class ManualTempoSpec:
    bpm: float
    time_signature: TimeSignature = TimeSignature(4, 4)
    start_offset_sec: float = 0.0    # where the guitar's bar 1 downbeat sits in the audio
    ppq: int = 960
    # -> TempoMap with evenly spaced beats from start_offset_sec, downbeats every N beats
```

Deferred to milestone 2 (interface reserved now): `TempoTrackSpec(path, start_offset_sec)`
importing a DAW tempo map (MIDI Set-Tempo events, or other DAW export) for variable tempo.
Both are `tempo=` values; the engine converts either to a `TempoMap` before quantization.

### Manual tuning input

`tuning=` accepts a `Tuning` directly. The CLI resolves it from **exactly one of** a tuning
file or an inline string (see `apps/aitab-cli`, below).

### Result

```python
@dataclass(frozen=True)
class TranscriptionResult:
    outputs: dict[str, Path]        # format_id -> file
    score: Score
    tuning: Tuning
    tempo_map: TempoMap
    report: StageReport             # per-stage timings, confidences, warnings
                                    # (incl. tab-arranger unplayable-note incidents)
```

Host-agnosticism rules (all agreed earlier):
- No stdout/stderr writes, no interactive prompts anywhere in the engine. Progress via
  `on_progress(stage_id, fraction, message)`; diagnostics via `logging` + the `StageReport`.
- Synchronous API; a web host wraps `transcribe` (or individual stages) in its own workers.
- All tunables live in `EngineConfig` (typed dataclass, serializable): backend selection per
  stage, stage parameters (thresholds, grid, part layout, tempo hints/multiplier/phase from
  `04-rhythm.md`), cache directory.

## Backend selection

Backends are discovered via entry points (`aitab.separators`, `aitab.beat_trackers`,
`aitab.transcribers`, `aitab.exporters`, ...). `EngineConfig` names backends by id; unknown
ids produce a clear error listing what is installed. This is the mechanism that makes
restricted-license packages invisible-when-absent (agreed licensing rule).

## Pipeline runner and artifact cache

- The v1 pipeline is a fixed DAG (see `00-overview.md` §4), executed sequentially (CPU-bound
  single machine; parallelism adds nothing on 4 cores against Demucs).
- **Cache:** content-addressed store under `cache_dir`. Key = hash(stage id + stage impl
  version + parameters + input artifact hashes). Value = the stage's artifact files + a JSON
  manifest. A hit skips execution entirely.
  - Stage impl version is an explicit constant per backend, bumped on behavior change —
    prevents stale-cache bugs without hashing code.
  - This makes the ~10-min CPU separation once-per-song, and makes every run resumable —
    the property a future job-queue host relies on.
- **Ingestion (stage 0)** lives here: ffmpeg (LGPL build) decode → 44.1 kHz stereo float32
  WAV, loudness normalization (EBU R128 via `pyloudnorm`, MIT), mono→stereo duplication.
  Output `AudioRef` is the root artifact.

## First host: `apps/aitab-cli`

Thin by design (proves the API is sufficient). Milestone-1 command:

```
aitab tab draft.wav -o out/ --formats gp5,musicxml,midi \
    (--tuning-file my.tuning.toml | --tuning "B1 E2 A2 D3 G3 B3 E4") \
    --bpm 120 [--time-sig 4/4] [--offset 1.75]
```

- `--tuning-file` and `--tuning` are **mutually exclusive** (exactly one required) — enforced
  by the CLI; both resolve to a `Tuning` passed as `tuning=`.
- `--bpm` (+ optional `--time-sig`, `--offset`) build a `ManualTempoSpec` passed as `tempo=`.
- Input is treated as `input_kind=GUITAR_STEM` for this command (no separation/split).

Full-pipeline command (later milestones): `aitab transcribe song.flac -o out/
--formats gp5,musicxml,midi [--config file.toml] [--tempo-hint 120] [--layout ...]`.
Plus `aitab backends list`, `aitab cache {info,clear}`. Progress bar from `on_progress`. Any
engine feature reachable only through the CLI's flags-to-`EngineConfig` mapping — no logic in
the CLI.

### Tuning input formats (milestone 1)

Both express the general `Tuning` (6–10 strings, arbitrary pitches), so 7-string and downtuned
work immediately.

**Inline (`--tuning`)**: space-separated scientific pitch names, **low string to high**
(the spoken convention — 6-string standard is `"E2 A2 D3 G3 B3 E4"`, 7-string standard is
`"B1 E2 A2 D3 G3 B3 E4"`). The CLI reverses to the internal string-1-first order.

**File (`--tuning-file`)**, a small TOML format:

```toml
# my.tuning.toml
name = "7-string, down 1 step"
# strings listed LOW to HIGH; 6..10 entries
strings = ["A1", "D2", "G2", "C3", "F3", "A3", "D4"]
a4_hz = 440.0          # optional reference pitch; -> Tuning.a4_offset_cents
```

The format is deliberately minimal and host-agnostic (no engine logic in it); a parser in the
CLI produces a `Tuning`. This is the only new file format milestone 1 introduces.

## Dependencies

`aitab-core` + every default subsystem package + `pyloudnorm`; ffmpeg as a runtime binary
(documented, not vendored). Optional backends are extras:
`pip install aitab-engine[madmom-prototype]`.
