"""MusicXmlExporter: internal Score -> MusicXML via music21.

Purpose: visual validation in MuseScore and import into Guitar Pro 7/8. Carries string/fret as
MusicXML technical notations. music21 is used *only* here, never as the internal model.
"""
from __future__ import annotations

from pathlib import Path

from music21 import articulations, chord, instrument, metadata, meter, note, stream, tempo, tie

from aitab.core import Beat, Score, ScoreExporter, ScoreNote, Track


class MusicXmlExporter(ScoreExporter):
    format_id = "musicxml"

    def export(self, score: Score, out_path: Path) -> Path:
        m21 = stream.Score()
        m21.metadata = metadata.Metadata()
        m21.metadata.title = score.title

        for track in score.tracks:
            m21.append(self._part(track, score.ppq, score.tempo_bpm))

        m21.write("musicxml", fp=str(out_path))
        return out_path

    def _part(self, track: Track, ppq: int, bpm: float) -> stream.Part:
        part = stream.Part()
        part.partName = track.name
        part.insert(0, instrument.ElectricGuitar())

        tied: set[int] = set()  # strings tied from the previous beat
        for i, measure in enumerate(track.measures):
            m = stream.Measure(number=i + 1)
            if i == 0:
                m.insert(0, meter.TimeSignature(
                    f"{measure.time_signature.numerator}/{measure.time_signature.denominator}"))
                m.insert(0, tempo.MetronomeMark(number=bpm))
            beats = measure.voices[0].beats if measure.voices else ()
            for b in beats:
                el, tied = self._element(b, ppq, tied)
                m.append(el)
            part.append(m)
        return part

    def _element(self, b: Beat, ppq: int, tied: set[int]
                 ) -> tuple[note.GeneralNote, set[int]]:
        ql = b.duration.ticks(ppq) / ppq
        if b.is_rest or not b.notes:
            return note.Rest(quarterLength=ql), set()

        new_tied: set[int] = set()
        m21_notes: list[note.Note] = []
        for sn in b.notes:
            n = note.Note(sn.pitch.midi)
            n.articulations.append(articulations.StringIndication(sn.string))
            n.articulations.append(articulations.FretIndication(sn.fret))
            n.volume.velocity = sn.velocity
            self._apply_tie(n, sn, sn.string in tied)
            if sn.tie_next:
                new_tied.add(sn.string)
            m21_notes.append(n)

        el: note.GeneralNote
        if len(m21_notes) == 1:
            el = m21_notes[0]
            el.duration.quarterLength = ql
        else:
            el = chord.Chord(m21_notes)
            el.duration.quarterLength = ql
        return el, new_tied

    def _apply_tie(self, n: note.Note, sn: ScoreNote, continues: bool) -> None:
        if continues and sn.tie_next:
            n.tie = tie.Tie("continue")
        elif continues:
            n.tie = tie.Tie("stop")
        elif sn.tie_next:
            n.tie = tie.Tie("start")
