# 03 — Stage B: Guitar Part Split (`aitab-guitar-split`)

Split the stereo guitar bucket into individual guitar parts. Target layout (agreed): the
canonical rock mix — **RHYTHM_L, RHYTHM_R, CENTER (lead/solo)**. This is custom deterministic
DSP; no off-the-shelf model exists for same-class part separation.

## Physical basis and honest limits

The separating cue is **spatial position**, a deterministic property of the stereo signal.
Two guitars at the *same* pan position with similar timbre cannot be split spatially — that is
physics, not a tooling gap. v1 accepts this: co-located guitars come out as one part.

## Algorithm

All processing in the STFT domain (e.g. 4096-sample windows, 75% overlap) on the stereo
guitar bucket.

1. **Pan estimation per T-F bin.** For each time-frequency bin compute a panning index from
   the L/R magnitude ratio (ADRess/DUET-style azimuth). Result: a panogram (time × freq × pan).
2. **Pan clustering / masking.** Pool the panogram over time; find energy modes along the pan
   axis. Expected modes for the target layout: hard-left, hard-right, center. Build soft masks
   per mode (Gaussian around each mode's azimuth), apply to the STFT, invert → candidate part
   signals. Center extraction can be cross-checked with the trivial Mid/Side decomposition
   (M = (L+R)/2, S = (L−R)/2).
3. **L/R relationship analysis.** Short-time cross-correlation between the L and R candidate
   signals over the song:
   - persistently high correlation → L and R are one doubled part (mark as doubled pair; both
     are still emitted as separate stems since GP tabs conventionally show both tracks, but
     the metadata records `doubled_with` so a host or future policy can merge them);
   - correlation drops in a section → the parts genuinely diverge there (the user's stated
     real-world case); the split stands.
4. **Part-count policy (no human in the loop — agreed A2/B4):**
   - Default layout = L/R/center. A candidate part whose total energy is below an
     activity threshold (e.g. < −40 dB relative to the bucket, or active < 5% of frames) is
     dropped → songs with a single centered guitar yield one CENTER part, etc.
   - The layout is an optional engine parameter (`PartLayout`) so a host *can* override
     (force N parts, force merge); the engine decides by default, the interface allows
     correction. No interactive prompting anywhere.
5. **Labeling.** v1 labels come from geometry alone (L/R/center → RHYTHM_L/RHYTHM_R/CENTER).
   Timbre/role classification (rhythm vs lead vs clean by spectral features) is a documented
   future enhancement behind the same interface; geometry is sufficient for the target layout.

## Output

`list[Stem]` with `stem_class=GUITAR`, `part` set, `label` human-readable ("Guitar (Rhythm L)"),
plus per-part activity/confidence metadata in the artifact. Each part flows through
transcription → tab arrangement independently and becomes its own track in the score.

## Parameters (cache-key relevant)

STFT size/overlap, pan-mode detection sensitivity, mask width, activity thresholds,
correlation window. Defaults tuned on the corpus (both corpus songs have known layouts).

## Dependencies

`aitab-core`, `numpy`, `scipy`, `soundfile`. No ML frameworks — this package is pure DSP and
must stay lightweight (it is the showcase "independently deliverable subsystem").
