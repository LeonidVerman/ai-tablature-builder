# AI Tablature Builder — Design Overview

Status: v1 design, agreed 2026-07-19. Source material: `doc/development/Guitar Pro AI Creator Design.docx`
(a captured design conversation; none of the code it references exists — this project is built from scratch).

## 1. What we are building

An engine that takes an audio file of a song (mp3/wav/flac, stereo mix) and produces a Guitar Pro
tablature file. The engine is a **pure Python library** with clear interfaces. Hosts (CLI first,
later desktop app or SaaS web service) are thin adapter layers on top; nothing in the engine
assumes any particular host, UI, or deployment.

## 2. v1 scope (agreed)

- **Guitar only.** Bass, drums, keyboards are out of transcription scope. Source separation and
  beat tracking still run (they are prerequisites), but only guitar stems are transcribed.
- **Multiple guitar tracks are in scope**: the typical rock layout of rhythm-L, rhythm-R and
  center (lead/solo) is split from the guitar bucket by custom spatial DSP (Stage B).
- **Steady tempo** assumption: a drifting-but-steady pulse. No rubato, no structural tempo
  changes in v1. 4/4 focus.
- **Tuning**: standard interval pattern, possibly transposed down uniformly (E standard,
  Eb standard, D standard, ...). No drop tunings in v1 *detection* — but the `Tuning` data type
  and every consumer of it support arbitrary tunings on 6–10 strings from day one.
- **No technique detection** (bends, slides, hammer-ons, palm mutes) in v1. Plain notes.
- **No human-in-the-loop review layer.** The engine aims for maximum accuracy; the user corrects
  the result in Guitar Pro afterwards. Per-note confidence is still carried in the internal
  model (cheap now, useful later), but nothing consumes it in v1.
- **Export**: MIDI + MusicXML first (validation formats), then **.gp5** via PyGuitarPro as the
  v1 tab format. Native GP7/8 (GPIF XML in a zip container) is a later subproject. The user
  validates output in Guitar Pro 7/8.

## 3. Architecture principles (agreed)

1. **Capability interfaces are general; v1 implementations are deliberately narrow.**
   Example: `TuningDetector` returns a general `Tuning`; the v1 detector only ever returns
   standard/downtuned-standard. Consumers never know about the detector's limitations.
2. **Restricted-license components are quarantined.** madmom (patent-encumbered for commercial
   use), Essentia (AGPL), community Roformer checkpoints (unclear weights licenses) may be used
   at prototype stage, but only inside their own optional backend packages behind a shared
   interface. The core engine builds and ships without them. Default backends are permissive
   (Demucs MIT, librosa ISC, Basic Pitch Apache-2.0, music21 BSD, mido/pretty_midi MIT,
   PyGuitarPro LGPL — verify, ffmpeg LGPL build).
3. **Every pipeline stage is a pure function `inputs -> artifacts`** with declared parameters.
   Artifacts are cached on disk keyed by content + parameters, so re-runs skip completed stages.
   This is what makes a 10-minute CPU separation run a one-time cost during development, and
   what lets a future SaaS host wrap stages in a job queue without engine changes.
4. **Shared vocabulary lives in one small foundation package** (`aitab-core`): `Tuning`,
   note events, tempo map, stem labels, the score model, and the stage interfaces. Sibling
   subsystems depend on core, never on each other, unless a dependency is explicitly declared.
5. **Data contracts carry generality end-to-end.** E.g. .gp export serializes whatever `Tuning`
   says (Guitar Pro supports arbitrary tunings and 7+ strings); tab arrangement sees only
   "N strings with N open pitches".

## 4. Pipeline (v1)

```
audio file
  └─ 0. ingestion: decode, resample, loudness-normalize          [aitab-engine / DSP]
       └─ 1a. class separation (Stage A): guitar bucket, plus
              bass/drum stems kept as beat-tracking evidence      [aitab-separation, AI]
            └─ 1b. guitar part split (Stage B): rhythm-L,
                   rhythm-R, center                               [aitab-guitar-split, DSP]
       └─ 2. beat/downbeat tracking on full mix (+stem evidence)
              -> TempoMap (single shared metrical grid)           [aitab-rhythm, AI+DSP]
       └─ 3. per-guitar-stem transcription -> NoteEvents          [aitab-transcribe, AI]
            └─ 4. tuning detection -> Tuning                      [aitab-tuning, heuristic]
            └─ 5. quantization: NoteEvents + TempoMap
                   -> quantized notes                             [aitab-rhythm, deterministic]
                 └─ 6. tab arrangement: pitches + Tuning
                        -> (string, fret)                         [aitab-tab, optimization]
                      └─ 7. score assembly -> Score               [aitab-score, deterministic]
                           └─ 8. export: MIDI / MusicXML / .gp5   [aitab-export, serialization]
```

The **TempoMap is built exactly once** (stage 2) and shared by every downstream consumer — the
single source of metrical truth. Tuning flows as an explicit `Tuning` parameter from stage 4
into stages 6–8.

## 5. Repository layout

Monorepo structured as a **uv workspace** of independently versioned, independently buildable
packages. Independence is enforced mechanically (each package has its own `pyproject.toml`;
import-linter contracts in CI fail on undeclared cross-package imports). Any package can be
extracted to its own repository later without refactoring.

```
ai-tablature-builder/
  pyproject.toml            # workspace root (dev tooling only)
  packages/
    aitab-core/             # shared types, stage interfaces, score model
    aitab-separation/       # Stage A: class separation (Demucs backend)
    aitab-guitar-split/     # Stage B: L/R/center spatial split
    aitab-rhythm/           # BeatTracker iface + librosa backend, TempoMap, quantizer
    aitab-beat-madmom/      # OPTIONAL restricted backend (prototype only)
    aitab-tuning/           # TuningDetector iface + v1 heuristic
    aitab-transcribe/       # GuitarTranscriber iface + Basic Pitch backend
    aitab-tab/              # tab arrangement (DP optimizer)
    aitab-score/            # score assembly
    aitab-export/           # MIDI, MusicXML, .gp5 exporters
    aitab-engine/           # pipeline runner, config, artifact cache, public API
  apps/
    aitab-cli/              # first host: command-line interface
  doc/
    design/                 # these documents
    development/            # original source document
  corpus/
    manifest.yaml           # committed: ground-truth descriptions
    audio/, tabs/           # git-ignored: copyrighted material stays local
```

Package naming (`aitab-*`) is a working choice; renaming later is mechanical.

## 6. Environment

Development machine: Intel NUC8i7BEH (i7-8559U 4-core, 32 GB RAM, Intel iGPU — **no CUDA**).
Consequences:
- All default backends must run CPU-only. Separation (Demucs) is the slow stage (~5–15 min per
  song); the artifact cache makes this a per-song one-time cost.
- Roformer-class separators are impractical locally; they remain a future optional backend.
- madmom is hard to install on native Windows; its optional package is expected to run under
  WSL2/Docker. The librosa backend runs natively on Windows.

## 7. Decision log

| # | Decision | Rationale |
|---|----------|-----------|
| A1 | Engine = host-agnostic library; CLI/desktop/SaaS are thin adapters | Eventual SaaS target; avoid rework |
| A2 | No HITL review layer; user edits in Guitar Pro afterwards | Simplicity; confidence data still carried internally |
| B3 | Guitar-only, steady tempo, standard-interval tuning (possibly downtuned) | Focused v1 |
| B3 | Tuning detection isolated behind an interface; v1 heuristic = lowest note vs E2 | Swappable without touching consumers |
| B4 | Stage B guitar split (rhythm-L / rhythm-R / center) in v1 scope | Central to the use case |
| B5 | Export path: MIDI/MusicXML → .gp5 (PyGuitarPro) → native GPIF later; all behind `ScoreExporter` | De-risk export; .gp5 mature; GPIF undocumented |
| C6 | Monorepo, uv workspace of independent packages, import-linter enforced | Convenience + enforced isolation; separable later |
| C7 | No Prefect/Celery in v1; library-level runner with disk artifact cache | Local-first; SaaS wraps stages later |
| — | Restricted-license libs (madmom et al.) allowed at prototype stage, quarantined in optional packages | Decide replace-vs-license later with zero blast radius |
| — | `Tuning` is a first-class general type (6–10 strings, arbitrary pitches) passed between stages | Consumers independent of detector limitations |
| D8 | CPU-only dev machine; cache-heavy workflow; WSL2/Docker for awkward deps | Hardware reality |
| D9 | Corpus: Smoke on the Water, Immigrant Song; audio/tabs git-ignored, manifest committed | User supplies legally-owned files |
| E10 | All modules designed upfront (these documents) before coding | User preference |
| F1 | **Build back-to-front**: milestone 1 = tab from an already-isolated guitar stem + supplied tuning + supplied fixed tempo. Separation, split, beat tracking, tuning detection come later. | Immediately useful to the user (transcribe his own click-recorded guitar drafts); isolates the transcription/tab-arrangement quality loop for debugging by pinning tuning & tempo to known values |
| F1 | Tuning & tempo are **supplied inputs** in milestone 1 (not detected). Engine skips any stage whose output is provided. | The contracts always passed `Tuning`/`TempoMap` between stages, so "supply now, detect later" needs no downstream change |
| F1 | Milestone-1 input: guitar drafts recorded **to a click** → constant-BPM map aligns bars; 7-string + downtuning common → tuning provided as a general per-string object via **file or inline string** (one at a time) | Matches the user's actual recordings |

## 8. Build order & milestones (revised 2026-07-20)

Reversed from the pipeline's data-flow order, because the back half is independently useful and
is the part whose quality needs the most iteration. Each milestone is additive and slots in
*front* of the previous slice without modifying it — enabled by the fact that `Tuning` and
`TempoMap` were always stage **inputs**, never internally detected.

- **Milestone 1 — Tab from guitar stem + given tuning + given fixed tempo.** The useful
  vertical slice. Input: one already-isolated guitar audio file (the user's own recordings),
  a `Tuning` (file or inline), a fixed BPM + time signature + optional guitar-start offset.
  Pipeline: transcription → quantization → tab arrangement → score assembly → export
  (MIDI/MusicXML/.gp5). Packages: `aitab-core`, `aitab-transcribe`, `aitab-rhythm` (quantizer
  + **manual constant-BPM `TempoMap` constructor only — no beat tracking**), `aitab-tab`,
  `aitab-score`, `aitab-export`, `aitab-engine` (reduced pipeline), `apps/aitab-cli`
  (`aitab tab ...`). Drop tunings/7-string work here immediately, since the standard-only v1
  *detector* is bypassed on this path.
- **Milestone 2 — Beat tracking.** Add `BeatTracker` (librosa default) so tempo need not be
  supplied; also support importing a DAW **tempo track** (MIDI/other) + guitar-start offset as
  an alternative to fixed BPM. Slots in front of quantization.
- **Milestone 3 — Tuning detection.** Add `aitab-tuning` (lowest-note heuristic) so tuning need
  not be supplied. Slots in front of tab arrangement.
- **Milestone 4 — Separation + guitar split.** Add `aitab-separation` and `aitab-guitar-split`
  so a full stereo mix can be the input. Completes the original front-to-back pipeline.

Design docs `02`–`05` describe milestones 3–4 work; `06`–`08` are milestone 1's core.

## 9. Document map

- `01-core-contracts.md` — foundation types and stage interfaces (`aitab-core`)
- `02-separation.md` — Stage A class separation
- `03-guitar-split.md` — Stage B part split (L/R/center)
- `04-rhythm.md` — beat tracking, tempo map, quantization
- `05-tuning.md` — tuning detection
- `06-transcription.md` — guitar transcription
- `07-tab-arrangement.md` — string/fret assignment
- `08-score-and-export.md` — score assembly and MIDI/MusicXML/.gp5 export
- `09-engine.md` — pipeline runner, artifact cache, public API
- `10-testing.md` — corpus, metrics, test strategy
