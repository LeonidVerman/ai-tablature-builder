# 04 — Rhythm: Beat Tracking, Tempo Map, Quantization (`aitab-rhythm`)

Three concerns in one package (they share the `TempoMap` intimately), with the AI part behind
a swappable interface:

1. **BeatTracker** (perception, AI/DSP) — audio → beat instants + downbeats.
2. **Tempo-map assembly** (deterministic, ours) — beats → `TempoMap`.
3. **Quantizer** (deterministic, ours) — `NoteEvent`s + `TempoMap` → `QuantizedNote`s.

## 1. Beat tracking

Input: **the full mix** (primary; trackers are trained on mixes), plus optional stem evidence.
Evidence fusion, not substitution: onset-strength envelopes computed from the drum stem and
bass stem are combined (weighted sum, weights gated by stem activity) with the mix envelope
before decoding. Missing/partial drums degrade gracefully by construction: absent evidence
just isn't fused; the map stays continuous across sections (never switch algorithms
mid-song).

Backends:

| Backend | Package | License | Notes |
|---|---|---|---|
| `librosa` (default) | `aitab-rhythm` | ISC ✅ | onset_strength + DP beat tracker; permissive, Windows-native; no downbeat detection → downbeats from phase heuristic below |
| `madmom` | `aitab-beat-madmom` (optional) | ⛔ patent-encumbered for commercial use | RNN+DBN, better accuracy incl. downbeats; prototype/benchmark only; runs under WSL2/Docker |

The madmom backend exists to *measure* what accuracy we give up with librosa; per the agreed
licensing rule it can never become a load-bearing default. `beat_this` (CPJKU transformer) is
a candidate third backend once its license is confirmed.

Downbeat heuristic for the librosa backend (v1, 4/4): choose the beat phase (0..3) that
maximizes low-frequency onset energy + harmonic-change coincidence at candidate downbeats.
Steady-tempo assumption (agreed B3) makes this tractable.

Known failure mode to guard: **tempo octave/phase errors** (half/double tempo, off-by-one-beat
phase). Cross-check the tracked tempo against the note-onset density of the guitar bucket;
expose `tempo_hint_bpm`, `tempo_multiplier`, and `phase_shift_beats` as engine parameters so a
host can correct a bad lock without any engine change (the no-HITL equivalent of tap-tempo).

### Build order note (milestone 1)

Milestone 1 does **not** run beat tracking at all — tempo is supplied. `aitab-rhythm` ships
first with only the deterministic halves: the **manual constant-BPM `TempoMap` constructor**
(from `ManualTempoSpec`, see `09-engine.md`) and the quantizer. The `BeatTracker` backends
(librosa default, madmom optional) land in milestone 2, and DAW tempo-track import
(`TempoTrackSpec`) alongside them. Everything below §1 describes that later work; §2–§3 are
milestone 1.

## 2. Tempo-map assembly (deterministic)

- Beats → tick grid at `ppq=960`.
- v1 steady-tempo policy: fit a single BPM (median inter-beat interval); if drift across the
  song exceeds a threshold (> ~2 BPM), fit piecewise-constant segments. Raw beat instants are
  preserved in `beats_sec` regardless — quantization aligns to *performed* beats, the score
  displays the *fitted* tempo. (The "two representations" principle.)
- Anacrusis/count-in: if the first downbeat is not the first beat, insert a pickup measure
  rather than shifting bar 1 mid-phrase.
- Time signature: fixed 4/4 in v1 (from scope); the `TempoMap` type already supports changes.

## 3. Quantization (deterministic)

- Grid: configurable `GridSpec`, default 1/16 straight. Swing detection deferred (steady-tempo
  rock scope); the parameter exists.
- Onsets snap to nearest grid position **in beat-relative space** (using raw `beats_sec`, so
  drift doesn't skew late-song notes).
- Durations: offset snaps to grid, minimum one grid unit; overlapping same-pitch events merge;
  notes crossing barlines are split and tied at score-assembly time (the quantizer emits raw
  tick durations; ties are a notation concern).
- Chord grouping: onsets within a tolerance window (default 30 ms) collapse to one grid
  position so simultaneities stay simultaneous — important for the tab arranger, which treats
  chords atomically.
- Confidence: each quantized note records its snap error (ms) — cheap quality signal for
  later.

## Dependencies

`aitab-core`, `librosa`, `numpy`, `scipy`. (`aitab-beat-madmom`: + `madmom`, optional.)
