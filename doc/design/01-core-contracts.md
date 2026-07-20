# 01 — Core Contracts (`aitab-core`)

The foundation package. Contains **only** data types, stage interfaces, and pure helpers on
them. No ML, no DSP, no I/O beyond (de)serialization of its own types. Every other package
depends on `aitab-core`; `aitab-core` depends on nothing but the standard library and numpy.

All types are immutable dataclasses (frozen) unless noted; all are JSON-serializable so that
every stage boundary can be a cached file artifact.

## 1. Pitch and Tuning

```python
@dataclass(frozen=True)
class Pitch:
    midi: int              # MIDI note number (E2 = 40)
    cents: float = 0.0     # deviation from equal temperament, [-50, +50)
```

```python
@dataclass(frozen=True)
class Tuning:
    """Open-string pitches, string 1 (highest-pitched, bottom tab line) first.

    Supports 6..10 strings and ARBITRARY pitches. Nothing in the engine may
    assume standard intervals, E-standard, or 6 strings — consumers work only
    with what this object says. (Agreed decision: detection is narrow in v1,
    consumption is general forever.)
    """
    strings: tuple[Pitch, ...]           # len 6..10
    a4_offset_cents: float = 0.0         # global reference-pitch offset (A != 440)

    # Constructors
    @staticmethod
    def standard(n_strings: int = 6) -> "Tuning": ...          # EADGBE (+B, +F# ...)
    def transposed(self, semitones: int) -> "Tuning": ...      # uniform down/up-tune

    # Queries used by tab arrangement / export
    @property
    def n_strings(self) -> int: ...
    def candidate_positions(self, pitch: Pitch, max_fret: int = 24)
        -> list[tuple[int, int]]: ...    # [(string_index, fret), ...]
```

v1 detection only ever *produces* `Tuning.standard(6)` or `Tuning.standard(6).transposed(-k)`,
but every consumer is written against the full contract.

## 2. Audio references and stems

Stages exchange audio as **file references + metadata**, not in-memory arrays (artifacts must
be cacheable and process-independent).

```python
@dataclass(frozen=True)
class AudioRef:
    path: Path                 # WAV (PCM float32) in the artifact store
    sample_rate: int
    channels: int              # 1 or 2
    duration_sec: float
    content_hash: str          # sha256 of samples; cache key component

class StemClass(Enum): GUITAR, BASS, DRUMS, VOCALS, OTHER, MIX

class GuitarPart(Enum): RHYTHM_L, RHYTHM_R, CENTER, FULL   # FULL = unsplit bucket

@dataclass(frozen=True)
class Stem:
    audio: AudioRef
    stem_class: StemClass
    part: GuitarPart | None = None       # set by Stage B for guitar stems
    label: str = ""                      # human-readable track name for export
```

## 3. Note events (transcription output)

```python
@dataclass(frozen=True)
class NoteEvent:
    onset_sec: float
    offset_sec: float
    pitch: Pitch
    velocity: int          # 0..127, best-effort
    confidence: float      # 0..1; carried through, unused by v1 logic

NoteEventList = tuple[NoteEvent, ...]    # sorted by onset
```

## 4. Tempo map (the shared metrical grid)

```python
@dataclass(frozen=True)
class TimeSignature:
    numerator: int; denominator: int     # v1 pipeline assumes 4/4; type does not

@dataclass(frozen=True)
class TempoMap:
    """Bidirectional mapping audio-seconds <-> musical ticks.

    Built exactly once per song (stage 2) and passed to every consumer.
    Internally: sorted beat times + downbeat indices + time signature(s).
    """
    ppq: int                              # ticks per quarter, default 960
    beats_sec: tuple[float, ...]          # beat instants (perceived pulse)
    downbeat_indices: tuple[int, ...]     # indices into beats_sec
    time_signatures: tuple[tuple[int, TimeSignature], ...]  # (measure_idx, ts)
    confidence: float

    def sec_to_tick(self, t: float) -> int: ...     # linear interp between beats
    def tick_to_sec(self, tick: int) -> float: ...
    def measure_of_tick(self, tick: int) -> int: ...
    def display_tempo_bpm(self) -> float: ...       # smoothed, for score header
```

Two representations, one object: quantization uses the raw beat grid (`beats_sec`); the score
shows the smoothed `display_tempo_bpm` (v1: one number, steady-tempo assumption).

## 5. Quantized notes

```python
@dataclass(frozen=True)
class QuantizedNote:
    tick: int              # onset, in TempoMap ticks
    duration_ticks: int
    pitch: Pitch
    velocity: int
    confidence: float
    string: int | None = None   # filled by tab arrangement (1-based)
    fret: int | None = None
```

## 6. Score model

Minimal hierarchical model owned by us (music21 is used *inside* the MusicXML exporter, not as
the internal model — keeps core dependency-free and the model .gp-shaped).

```
Score
 ├─ metadata: title, tempo_bpm, time signatures  (from TempoMap)
 └─ tracks: [Track]
     ├─ name, tuning: Tuning, midi_program, part: GuitarPart
     └─ measures: [Measure]
         └─ voices: [Voice]          # v1: exactly one voice per track
             └─ beats: [Beat]        # a rhythmic position
                 ├─ start_tick, duration (notated value: whole..64th, dotted)
                 ├─ notes: [ScoreNote(string, fret, pitch, tie, confidence)]
                 └─ is_rest: bool
```

Technique fields (bend, slide, hammer-on, palm-mute...) are **reserved as an enum + optional
field on ScoreNote now**, unpopulated in v1, so adding technique detection later does not
change the model shape.

## 7. Stage interfaces

Every stage is a class implementing a small ABC; every ABC lives in core. Backends register by
entry point. All methods are synchronous and pure (same inputs + params -> same outputs);
progress is reported via an optional callback, never stdout.

```python
class SourceSeparator(ABC):        # Stage A
    def separate(self, mix: AudioRef, *, on_progress=None) -> list[Stem]: ...

class GuitarPartSplitter(ABC):     # Stage B
    def split(self, guitar_bucket: Stem, *, layout: PartLayout | None = None,
              on_progress=None) -> list[Stem]: ...

class BeatTracker(ABC):
    def track(self, mix: AudioRef, evidence: list[Stem] = (),
              *, on_progress=None) -> TempoMap: ...

class GuitarTranscriber(ABC):
    def transcribe(self, stem: Stem, *, on_progress=None) -> NoteEventList: ...

class TuningDetector(ABC):
    def detect(self, stems: list[Stem], notes: dict[GuitarPart, NoteEventList])
        -> Tuning: ...

class Quantizer(ABC):
    def quantize(self, notes: NoteEventList, tempo_map: TempoMap,
                 *, grid: GridSpec) -> tuple[QuantizedNote, ...]: ...

class TabArranger(ABC):
    def arrange(self, notes: tuple[QuantizedNote, ...], tuning: Tuning)
        -> tuple[QuantizedNote, ...]: ...    # returns notes with string/fret set

class ScoreAssembler(ABC):
    def assemble(self, per_track: dict[GuitarPart, tuple[QuantizedNote, ...]],
                 tuning: Tuning, tempo_map: TempoMap) -> Score: ...

class ScoreExporter(ABC):
    format_id: str                           # "midi" | "musicxml" | "gp5" | "gpif"
    def export(self, score: Score, out_path: Path) -> Path: ...
```

## 8. Dependency rules (enforced by import-linter)

- `aitab-core` imports nothing from other `aitab-*` packages.
- Every other package imports `aitab-core` and its own declared third-party deps only.
- No sibling imports between subsystem packages. `aitab-engine` is the only package that
  imports multiple subsystems (it wires the pipeline).
- Restricted-license backends (`aitab-beat-madmom`, ...) are never imported by name anywhere;
  the engine discovers backends via entry points, so their absence is invisible.
