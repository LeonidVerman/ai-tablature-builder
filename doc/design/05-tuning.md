# 05 — Tuning Detection (`aitab-tuning`)

Detect the guitar's tuning from the transcribed material. Deliberately the simplest subsystem
in v1, and deliberately the most explicitly swappable (agreed B3): the *interface* is the
contract; the heuristic behind it is replaceable without touching any consumer.

## Build order note (milestone 1)

This whole package is **milestone 3** — in milestone 1 the tuning is *supplied* by the user
(file or inline string, see `09-engine.md`), not detected, so the engine skips this stage
entirely. Because tuning is provided directly, milestone 1 supports full 7–10 string and drop
tunings from the start — the standard-only limitation below applies only to the auto-detector
that arrives later. The consumers (tab arrangement, score, export) are identical either way;
they receive a `Tuning` and don't care about its origin.

## Interface recap (defined in core)

```python
class TuningDetector(ABC):
    def detect(self, stems: list[Stem], notes: dict[GuitarPart, NoteEventList]) -> Tuning: ...
```

Consumers (tab arrangement, score assembly, export) receive the returned `Tuning` object as an
explicit parameter and know nothing about how it was produced or what subset of tunings the
detector can emit.

## v1 heuristic: `LowestNoteDetector`

Assumption (agreed): the guitar uses the standard interval pattern, possibly transposed down
uniformly. No drop tunings.

1. Collect note events across **all** guitar parts (the lowest note may live in any track).
2. Filter to confident, sustained events (confidence ≥ threshold, duration ≥ ~80 ms) to avoid
   keying the decision off a transcription artifact or bleed-induced phantom note.
3. Let `L` = lowest surviving pitch (in cents-aware MIDI space).
4. If `L >= E2 (midi 40)` (within ±50 cents): return `Tuning.standard(6)`.
5. Else: `k = ceil(E2 - L)` semitones (rounded from the cents-aware distance) and return
   `Tuning.standard(6).transposed(-k)`.
6. The fractional remainder (e.g. everything consistently ~30 cents flat) goes into
   `a4_offset_cents` — captures slightly-off reference tuning without changing note names.

Guard: cap `k` at a configurable maximum (default 4 semitones → down to C standard); a lower
outlier beyond that is more likely a phantom/bass-bleed note than an actual tuning, so clamp
and record low confidence in the artifact metadata.

## Known limitations (accepted for v1)

- Drop tunings (drop D et al.) will be mis-detected as uniform downtuning → some low notes
  become unplayable for the tab arranger. Policy: the arranger must handle "pitch below any
  candidate position" gracefully (see `07-tab-arrangement.md`), never crash.
- 7+ string guitars are not detected (detector always returns 6 strings) even though every
  consumer supports them.
- Per-string fine detection (individual strings slightly off) is out of scope.

All three are interface-compatible future upgrades (e.g. a pitch-histogram or chroma-template
detector, or an ML classifier) — new `TuningDetector` implementation, zero downstream changes.

## Dependencies

`aitab-core`, `numpy` only. (It operates on transcription output, not raw audio — keeping it
audio-free makes it trivially testable with synthetic note lists.)
