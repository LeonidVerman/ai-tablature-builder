"""Gp5Exporter: internal Score -> Guitar Pro 5 (.gp5) via PyGuitarPro.

.gp5 supports up to 7 strings; wider tunings raise UnsupportedByFormatError (the future GPIF
backend lifts this). Guitar Pro 7/8 open .gp5 natively (Save As converts to modern .gp).
"""
from __future__ import annotations

from pathlib import Path

import guitarpro as gp

from aitab.core import Beat, Measure, Score, ScoreExporter, Track

from .errors import UnsupportedByFormatError

GP5_MAX_STRINGS = 7
_QUARTER: int = int(gp.Duration.quarterTime)  # pyguitarpro's ticks-per-quarter (960)


def _duration(beat: Beat) -> gp.Duration:
    d = beat.duration
    return gp.Duration(value=d.value, isDotted=(d.dots >= 1))


def _measure_len_ticks(m: Measure) -> int:
    ts = m.time_signature
    return ts.numerator * (_QUARTER * 4 // ts.denominator)


class Gp5Exporter(ScoreExporter):
    format_id = "gp5"

    def export(self, score: Score, out_path: Path) -> Path:
        song = gp.Song()
        song.title = score.title
        song.tempo = int(round(score.tempo_bpm))
        song.tracks = []
        song.measureHeaders = []

        # Measure headers come from the longest track (all tracks share the grid in v1).
        n_measures = max((len(t.measures) for t in score.tracks), default=0)
        start = _QUARTER  # pyguitarpro's first measure starts at one quarter-tick
        for i in range(n_measures):
            ref = self._measure_at(score, i)
            ts = gp.TimeSignature()
            ts.numerator = ref.time_signature.numerator
            ts.denominator = gp.Duration(value=ref.time_signature.denominator)
            header = gp.MeasureHeader(number=i + 1, start=start, timeSignature=ts)
            song.measureHeaders.append(header)
            start += _measure_len_ticks(ref)

        for tnum, track in enumerate(score.tracks, start=1):
            song.tracks.append(self._track(song, track, tnum, n_measures))

        gp.write(song, str(out_path))
        return out_path

    # -- internals --------------------------------------------------------------
    def _measure_at(self, score: Score, i: int) -> Measure:
        for t in score.tracks:
            if i < len(t.measures):
                return t.measures[i]
        raise IndexError(i)

    def _track(self, song: gp.Song, track: Track, number: int, n_measures: int) -> gp.Track:
        if track.tuning.n_strings > GP5_MAX_STRINGS:
            raise UnsupportedByFormatError(
                f".gp5 supports at most {GP5_MAX_STRINGS} strings; track "
                f"{track.name!r} has {track.tuning.n_strings}. Use the GPIF exporter."
            )
        gp_track = gp.Track(song, number)
        gp_track.name = track.name
        gp_track.strings = [
            gp.GuitarString(i + 1, p.midi) for i, p in enumerate(track.tuning.strings)
        ]
        gp_track.channel.instrument = track.midi_program
        gp_track.measures = []

        tied_strings: set[int] = set()  # carried across measures so cross-barline ties survive
        for i in range(n_measures):
            header = song.measureHeaders[i]
            measure = gp.Measure(gp_track, header)
            src = track.measures[i] if i < len(track.measures) else None
            tied_strings = self._fill_voice(measure, src, tied_strings)
            gp_track.measures.append(measure)
        return gp_track

    def _fill_voice(self, measure: gp.Measure, src: Measure | None,
                    tied_strings: set[int]) -> set[int]:
        voice = measure.voices[0]
        voice.beats = []
        beats = src.voices[0].beats if (src and src.voices) else ()
        for b in beats:
            gp_beat = gp.Beat(voice, duration=_duration(b))
            if b.is_rest or not b.notes:
                gp_beat.status = gp.BeatStatus.rest
                tied_strings = set()
            else:
                gp_beat.status = gp.BeatStatus.normal
                next_tied: set[int] = set()
                for sn in b.notes:
                    note = gp.Note(gp_beat, value=sn.fret, string=sn.string,
                                   velocity=sn.velocity)
                    note.type = (gp.NoteType.tie if sn.string in tied_strings
                                 else gp.NoteType.normal)
                    if sn.tie_next:
                        next_tied.add(sn.string)
                    gp_beat.notes.append(note)
                tied_strings = next_tied
            voice.beats.append(gp_beat)
        # An empty measure needs a full-measure rest so the file stays valid.
        if not voice.beats:
            rest = gp.Beat(voice, duration=gp.Duration(value=1))
            rest.status = gp.BeatStatus.rest
            voice.beats.append(rest)
        return tied_strings
