"""DefaultScoreAssembler: quantized notes + tuning + tempo map -> Score.

Single voice per track (v1). Builds measures from the tempo map's meter, groups simultaneous
notes into chords, clamps each event to the next onset (plain-notes model), fills gaps with
rests, splits durations across barlines into tied notes, and guarantees every measure sums
exactly to its time signature.
"""
from __future__ import annotations

from collections import defaultdict

from aitab.core import (
    Beat,
    Duration,
    GuitarPart,
    Measure,
    QuantizedNote,
    Score,
    ScoreAssembler,
    ScoreNote,
    TempoMap,
    TimeSignature,
    Track,
    Tuning,
    Voice,
)

from .durations import decompose

_PART_NAMES = {
    GuitarPart.RHYTHM_L: "Guitar (Rhythm L)",
    GuitarPart.RHYTHM_R: "Guitar (Rhythm R)",
    GuitarPart.CENTER: "Guitar (Center)",
    GuitarPart.FULL: "Guitar",
}
# Deterministic track order in the score.
_PART_ORDER = [GuitarPart.CENTER, GuitarPart.RHYTHM_L, GuitarPart.RHYTHM_R, GuitarPart.FULL]


class _Event:
    """A chord: simultaneous notes sharing an onset tick, with a clamped duration."""

    __slots__ = ("tick", "notes", "dur")

    def __init__(self, tick: int, notes: list[QuantizedNote], dur: int) -> None:
        self.tick = tick
        self.notes = notes
        self.dur = dur


class DefaultScoreAssembler(ScoreAssembler):
    def assemble(self, per_track: dict[GuitarPart, tuple[QuantizedNote, ...]],
                 tuning: Tuning, tempo_map: TempoMap, *, title: str = "") -> Score:
        ppq = tempo_map.ppq
        measure_ticks = tempo_map.beats_per_measure(0) * ppq
        ts = tempo_map.time_signature_at(0)

        tracks: list[Track] = []
        for part in _PART_ORDER:
            notes = per_track.get(part)
            if not notes:
                continue
            measures = self._build_measures(notes, ppq, measure_ticks, ts)
            if not measures:
                continue
            tracks.append(Track(
                name=_PART_NAMES.get(part, "Guitar"),
                tuning=tuning,
                midi_program=30,
                part=part,
                measures=tuple(measures),
            ))

        return Score(
            title=title or "Untitled",
            tempo_bpm=round(tempo_map.display_tempo_bpm(), 3),
            ppq=ppq,
            tracks=tuple(tracks),
        )

    # -- internals --------------------------------------------------------------
    def _events(self, notes: tuple[QuantizedNote, ...]) -> list[_Event]:
        """Group notes by onset tick into chord events; clamp each to the next onset."""
        by_tick: dict[int, list[QuantizedNote]] = defaultdict(list)
        for n in notes:
            by_tick[n.tick].append(n)
        ticks = sorted(by_tick)
        events: list[_Event] = []
        for i, tk in enumerate(ticks):
            chord = by_tick[tk]
            ring = max(n.duration_ticks for n in chord)
            gap = (ticks[i + 1] - tk) if i + 1 < len(ticks) else ring
            events.append(_Event(tk, chord, max(1, min(ring, gap))))
        return events

    def _build_measures(self, notes: tuple[QuantizedNote, ...], ppq: int,
                        measure_ticks: int, ts: TimeSignature) -> list[Measure]:
        events = self._events(notes)
        if not events:
            return []
        end_tick = max(e.tick + e.dur for e in events)
        n_measures = max(1, -(-end_tick // measure_ticks))  # ceil division
        total = n_measures * measure_ticks

        # Per-measure list of beats.
        beats: list[list[Beat]] = [[] for _ in range(n_measures)]

        cursor = 0
        for e in events:
            if e.tick > cursor:
                self._emit_rest(beats, cursor, e.tick, ppq, measure_ticks)
            self._emit_notes(beats, e, ppq, measure_ticks)
            cursor = e.tick + e.dur
        if cursor < total:
            self._emit_rest(beats, cursor, total, ppq, measure_ticks)

        return [
            Measure(index=m, time_signature=ts, voices=(Voice(beats=tuple(beats[m])),))
            for m in range(n_measures)
        ]

    def _segments_by_measure(self, start: int, stop: int, measure_ticks: int
                             ) -> list[tuple[int, int, int]]:
        """Split [start, stop) at barlines -> [(measure_index, seg_start, seg_len), ...]."""
        segs: list[tuple[int, int, int]] = []
        pos = start
        while pos < stop:
            m = pos // measure_ticks
            m_end = (m + 1) * measure_ticks
            seg_end = min(stop, m_end)
            segs.append((m, pos, seg_end - pos))
            pos = seg_end
        return segs

    def _emit_rest(self, beats: list[list[Beat]], start: int, stop: int,
                   ppq: int, measure_ticks: int) -> None:
        for m, seg_start, seg_len in self._segments_by_measure(start, stop, measure_ticks):
            tick = seg_start
            for dur in decompose(seg_len, ppq):
                beats[m].append(Beat(start_tick=tick, duration=dur, is_rest=True))
                tick += dur.ticks(ppq)

    def _emit_notes(self, beats: list[list[Beat]], e: _Event,
                    ppq: int, measure_ticks: int) -> None:
        # Flatten the event into ordered (measure, tick, Duration) pieces across barlines.
        pieces: list[tuple[int, int, Duration]] = []
        for m, seg_start, seg_len in self._segments_by_measure(
                e.tick, e.tick + e.dur, measure_ticks):
            tick = seg_start
            for dur in decompose(seg_len, ppq):
                pieces.append((m, tick, dur))
                tick += dur.ticks(ppq)

        last = len(pieces) - 1
        for i, (m, tick, dur) in enumerate(pieces):
            tie_next = i < last  # every piece but the last is tied into the following one
            score_notes = tuple(
                ScoreNote(
                    string=n.string if n.string is not None else 0,
                    fret=n.fret if n.fret is not None else 0,
                    pitch=n.pitch,
                    velocity=n.velocity,
                    tie_next=tie_next,
                    confidence=n.confidence,
                )
                for n in e.notes
            )
            beats[m].append(Beat(start_tick=tick, duration=dur, notes=score_notes))
