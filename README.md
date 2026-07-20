# AI Tablature Builder

AI-powered tablature builder: analyze a song's audio (.wav, .mp3, .flac) and produce a Guitar
Pro tablature. Built as a host-agnostic Python library (CLI now; desktop/SaaS later as thin
adapters). See `doc/design/` for the full design and decision log.

## Status: milestone 1

**Tab from an isolated guitar recording + a supplied tuning + a fixed tempo.**
Pipeline: ingest → transcribe (Basic Pitch) → quantize → tab-arrange (DP) → assemble →
export (MIDI / MusicXML / .gp5). Beat tracking, tuning detection, and source separation are
later milestones (the engine skips a stage whenever its result is supplied).

## Layout

A [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/) of independent
`aitab.*` packages under `packages/` (+ the CLI under `apps/`). Package isolation is enforced in
CI by [import-linter](https://import-linter.readthedocs.io/). See `doc/design/00-overview.md`.

## Requirements

- **Python 3.11** (pinned). Basic Pitch depends on TensorFlow `< 2.15.1`, which has no wheels
  for 3.12+.
- Resolution is restricted to Windows and Linux (no macOS).

## Setup

```sh
pip install uv          # if not already installed
uv sync                 # creates .venv (Python 3.11), installs all packages + deps
```

`uv sync` installs everything including Basic Pitch/TensorFlow (large). `setuptools < 81` is
pinned because a Basic Pitch dependency (`resampy`) still imports `pkg_resources`.

## Usage

```sh
# Inline tuning (LOW string to HIGH):
uv run aitab tab draft.wav -o out/ --tuning "E2 A2 D3 G3 B3 E4" --bpm 120 \
    --formats gp5,musicxml,midi

# Or a tuning file (exactly one of --tuning / --tuning-file):
uv run aitab tab draft.wav -o out/ --tuning-file my.tuning.toml --bpm 120
```

Tuning file (`my.tuning.toml`) — strings listed low to high, 6–10 entries:

```toml
name = "7-string, down 1 step"
strings = ["A1", "D2", "G2", "C3", "F3", "A3", "D4"]
a4_hz = 440.0   # optional reference pitch
```

Transcription output is cached under `.aitab-cache/`, so re-running on the same audio is
instant (only the tuning/tempo/export stages re-run).

## Development

```sh
uv run pytest            # all tests
uv run lint-imports      # package-isolation contracts
uv run ruff check .      # lint
uv run mypy -p aitab.core -p aitab.engine   # types (per-package by module name)
```

> Note: `uv run` re-syncs the venv to the lockfile. Since Basic Pitch is a locked dependency it
> is preserved; if you install extra ad-hoc packages, use `uv run --no-sync` to keep them.
