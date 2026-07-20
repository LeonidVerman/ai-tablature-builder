# 08 — Score Assembly (`aitab-score`) and Export (`aitab-export`)

Two packages; assembly builds the `Score`, export serializes it. Both are deterministic.

## Score assembly (`aitab-score`)

Input: per-part arranged `QuantizedNote`s + `Tuning` + `TempoMap`.
Output: `Score` (model defined in core).

Rules:
1. **Track per part.** One `Track` per `GuitarPart` stem, named from the stem label, carrying
   the shared `Tuning` and a MIDI program (30 Distortion / 27 Clean as a per-part default;
   parameterizable). Tracks whose note list is empty are dropped (empty-track policy).
2. **Measures from the TempoMap.** Measure boundaries at downbeats; pickup measure emitted if
   the map says so; 4/4 in v1 (model supports changes).
3. **Duration notation.** Tick durations → notated values (whole..64th + dotted). A note
   crossing a barline splits into tied notes. Durations that don't fit a single notated value
   decompose into tied values (e.g. 5/16 = quarter + 16th tied). Tuplets: out of scope v1
   (grid is straight 16ths); the `Beat` model reserves a tuplet field.
4. **Rests fill gaps** so every measure sums exactly to the time signature — .gp5 files with
   non-summing measures are corrupt or render wrong; the assembler validates this invariant
   and it is unit-tested.
5. **Single voice per track** (v1). Chords = one Beat with multiple ScoreNotes.

## Export (`aitab-export`)

`ScoreExporter` backends behind one interface (`format_id`):

### 1. `midi` (mido, MIT)
Format-1 SMF: conductor track (tempo from `TempoMap.display_tempo_bpm`, time signature) +
one track per score track. Purpose: fast round-trip sanity in any DAW/player. Note: MIDI
carries no string/fret — it validates pitches/rhythm only.

### 2. `musicxml` (music21, BSD)
Full score incl. string/fret as MusicXML technical notations. Purpose: visual validation in
MuseScore and import into Guitar Pro 7/8 (GP imports MusicXML well). music21 is used *only*
inside this exporter — it is not the internal model.

### 3. `gp5` (PyGuitarPro — verify exact license terms before any commercial distribution)
The v1 tab deliverable; opens natively in Guitar Pro 7/8 (Save As converts to modern .gp).
Mapping notes:
- Track: name, `strings` from `Tuning` (**.gp5 caps at 7 strings** — export raises a clear
  `UnsupportedByFormatError` for 8–10 string tunings rather than silently truncating; the
  GPIF backend will lift this), tuning as per-string MIDI numbers, midi program, 24 frets.
- Measures/beats/notes: direct mapping from our model (it was shaped .gp-like on purpose).
  Ties map to .gp5 tie notes; rests to rest beats; velocity to .gp5 dynamics.
- `a4_offset_cents` has no .gp5 representation — documented as dropped on this path.
- Validation: golden-file tests (byte-stable output committed for synthetic scores) + a
  manual checklist of "opens in GP8 without warnings, plays back correctly" per corpus song.

### 4. `gpif` (future package `aitab-export-gpif`)
Native GP7/8: zip container with `score.gpif` XML. Reverse-engineered format; separate
subproject once the score model is stable. Removes the 7-string cap and modernizes output.
Not in v1.

## Dependencies

`aitab-score`: `aitab-core` only. `aitab-export`: `aitab-core`, `mido`, `music21`,
`PyGuitarPro` — all permissive/verify-noted; no ML, no DSP.
