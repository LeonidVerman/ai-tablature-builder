# 07 — Tab Arrangement (`aitab-tab`)

Assign each pitched note a `(string, fret)` position given the `Tuning`. Deterministic
constrained optimization — no ML. This stage disproportionately drives *perceived* output
quality: correct pitches with absurd fingerings read as a bad tab.

## Contract

```python
class TabArranger(ABC):
    def arrange(self, notes: tuple[QuantizedNote, ...], tuning: Tuning)
        -> tuple[QuantizedNote, ...]   # same notes, string/fret filled
```

Works against the **general** `Tuning` (any 6–10 strings, any pitches) — agreed hard rule:
no knowledge of the v1 detector's standard/downtuned limitation may leak in here.

## Formulation: dynamic programming over hand positions

1. **Group into events.** Notes sharing a tick = one chord event; sequence of events ordered
   by tick.
2. **Candidate generation.** Per pitch: `tuning.candidate_positions(pitch, max_fret=24)`.
   Per chord: the Cartesian product filtered by feasibility —
   - one note per string;
   - fret span within the chord ≤ 4 (open strings exempt from span);
   - prefer ≤ 4 fretted notes + barre-compatible shapes (soft cost, not hard filter).
3. **DP/Viterbi.** State = (chord voicing, hand position ≈ min fretted fret). Transition cost
   between consecutive events + local cost per voicing; find the min-total-cost path.
   Beam-limit states per event (e.g. top 50 voicings) to bound the chord Cartesian blowup.

### Cost function (initial weights; tuned on corpus)

Local (per voicing):
- high-fret penalty (prefer positions ≤ fret 12 for rhythm material): `w_high * max(0, fret-12)`
- wide-span penalty within chord: `w_span * (span - 2)^2` for span > 2
- open-string bonus (small negative cost)
- string-set compactness for chords (adjacent strings preferred)

Transition (between consecutive events):
- hand travel: `w_move * |pos_t - pos_(t-1)|`, scaled down when the inter-onset gap is large
  (time to move) — gap-aware movement cost
- position-stability bonus for staying in one position across a phrase

Calibration target: the corpus riffs (e.g. Smoke on the Water must land as 5th/4th-string
fourths around frets 0–5, not on the high strings; this is the canonical regression test).

### Unplayable pitches

A pitch below the lowest open string or above `max_fret` (possible under v1's tuning-detection
limitations, e.g. an actual drop-D low D against a detected E-standard) must **never crash**:
policy = transpose the offending note up an octave into range, mark `confidence = 0`, and
record the incident in the stage report. The tab stays loadable; the anomaly is visible.

## Doubled tracks

Each track is arranged independently (parts may genuinely differ). A future enhancement can
share DP state between doubled tracks for consistent fingerings; interface unchanged.

## Dependencies

`aitab-core` only (+ stdlib). Pure algorithmic package — fully unit-testable with synthetic
note sequences and exotic `Tuning` fixtures (7-string, open tunings) to prove generality.
