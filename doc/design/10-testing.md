# 10 — Testing Strategy, Corpus, Metrics

## Test layers

1. **Unit tests (per package, no audio).** Core types (Tuning math incl. 7–10 string and
   exotic-tuning fixtures), quantizer edge cases, tab-arranger cost function and DP (synthetic
   sequences with known-optimal fingerings), score-assembly invariants (measures sum to the
   time signature; ties valid), exporter golden files (byte-stable .gp5/MusicXML/MIDI for
   synthetic scores).
2. **Synthetic-audio integration tests.** Rendered fixtures we generate ourselves (sine/karplus
   -strong renditions of known note sequences, click tracks at known BPM, hard-panned doubled
   signals): beat tracker recovers the BPM; Stage B recovers a synthetic L/R/center layout;
   transcriber recovers a rendered riff. Free of copyright, run in CI.
3. **Corpus evaluation (local only, not CI).** Real songs, ground truth from user-verified
   tabs. Produces a metrics report per pipeline run — the regression dashboard for quality
   work.

## Corpus

Initial entries (agreed D9): **Deep Purple — Smoke on the Water**, **Led Zeppelin — Immigrant
Song**. Both have canonical, well-known riffs (and Smoke on the Water is the classic
tab-arrangement trap: fourths double-stops on strings 5/4, low frets).

- `corpus/manifest.yaml` (committed) describes each entry: title, expected tuning, BPM,
  time signature, part layout ("rhythm doubled L/R, solo center"), riff time ranges with
  ground-truth note lists or a reference tab path, local file paths.
- `corpus/audio/`, `corpus/tabs/` are **git-ignored** — copyrighted material never enters the
  repo. The user supplies legally-owned audio (WAV/FLAC preferred) and verified reference
  tabs (.gp5/.gp). Ground truth for the *riff sections* is sufficient; full-song note-perfect
  tabs are not required.
- Evaluation runner skips entries whose local files are absent → CI stays green without data.
- **Files are first needed when implementation reaches Stage A smoke tests and the evaluation
  harness — not before.**

## Metrics (via `mir_eval`, MIT)

| Stage | Metric |
|---|---|
| Beat tracking | F-measure ±70 ms; plus AMLt/CMLt-style continuity to distinguish "wrong octave/phase" (2-parameter fix) from "lost the pulse" |
| Separation / split | No SDR ground truth for real songs; proxy = downstream transcription F on each part + manual listening checklist |
| Transcription | Note F-measure (onset ±50 ms, pitch exact); precision split out (bleed shows as precision loss) |
| Tuning | Exact match on detected transposition (corpus songs: E standard) |
| Tab arrangement | % notes matching reference tab's string choice on riff sections; hand-movement cost vs reference |
| End-to-end | "Opens clean in Guitar Pro 8" manual checklist + all of the above from one pipeline run |

## Tooling

pytest per package; workspace-level `pytest` run; import-linter as a CI gate (the modularity
enforcement — see `01-core-contracts.md` §8); ruff + mypy across the workspace. Corpus
evaluation is a CLI (`aitab eval corpus/manifest.yaml`) producing a JSON+markdown report so
quality changes are diffable over time.
