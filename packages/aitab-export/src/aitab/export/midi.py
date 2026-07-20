"""MidiExporter: internal Score -> format-1 SMF via mido.

Purpose: fast round-trip sanity in any DAW/player. MIDI has no string/fret; it validates
pitches and rhythm only. Tied note pieces are merged into single sustained notes.
"""
from __future__ import annotations

from pathlib import Path

import mido

from aitab.core import Score, ScoreExporter, Track


class MidiExporter(ScoreExporter):
    format_id = "midi"

    def export(self, score: Score, out_path: Path) -> Path:
        mid = mido.MidiFile(type=1, ticks_per_beat=score.ppq)

        conductor = mido.MidiTrack()
        conductor.append(mido.MetaMessage("set_tempo",
                                          tempo=mido.bpm2tempo(score.tempo_bpm), time=0))
        ts = self._first_time_signature(score)
        conductor.append(mido.MetaMessage("time_signature",
                                          numerator=ts[0], denominator=ts[1], time=0))
        mid.tracks.append(conductor)

        for i, track in enumerate(score.tracks):
            mid.tracks.append(self._track(track, score.ppq, channel=i % 16))

        mid.save(str(out_path))
        return out_path

    def _first_time_signature(self, score: Score) -> tuple[int, int]:
        for t in score.tracks:
            if t.measures:
                sig = t.measures[0].time_signature
                return (sig.numerator, sig.denominator)
        return (4, 4)

    def _track(self, track: Track, ppq: int, channel: int) -> mido.MidiTrack:
        mt = mido.MidiTrack()
        mt.append(mido.MetaMessage("track_name", name=track.name, time=0))
        mt.append(mido.Message("program_change", channel=channel,
                               program=max(0, min(127, track.midi_program)), time=0))

        events: list[tuple[int, int, int, int]] = []  # (tick, on=1/off=0, midi, velocity)
        for start, end, midi, vel in self._merge_notes(track, ppq):
            events.append((start, 1, midi, vel))
            events.append((end, 0, midi, vel))
        # At equal tick, emit note_off before note_on so a re-struck pitch isn't silenced.
        events.sort(key=lambda e: (e[0], e[1]))

        prev = 0
        for tick, kind, midi, vel in events:
            delta = tick - prev
            prev = tick
            if kind == 1:
                mt.append(mido.Message("note_on", channel=channel, note=midi,
                                       velocity=vel, time=delta))
            else:
                mt.append(mido.Message("note_off", channel=channel, note=midi,
                                       velocity=0, time=delta))
        return mt

    def _merge_notes(self, track: Track, ppq: int) -> list[tuple[int, int, int, int]]:
        """Return sustained notes as (start_tick, end_tick, midi, velocity), ties merged."""
        out: list[tuple[int, int, int, int]] = []
        open_notes: dict[tuple[int, int], tuple[int, int]] = {}  # (string, midi) -> (start, vel)
        for measure in track.measures:
            if not measure.voices:
                continue
            for beat in measure.voices[0].beats:
                if beat.is_rest or not beat.notes:
                    continue
                end = beat.start_tick + beat.duration.ticks(ppq)
                for sn in beat.notes:
                    key = (sn.string, sn.pitch.midi)
                    start = open_notes.pop(key)[0] if key in open_notes else beat.start_tick
                    if sn.tie_next:
                        open_notes[key] = (start, sn.velocity)
                    else:
                        out.append((start, end, sn.pitch.midi, sn.velocity))
        for (_, midi), (start, vel) in open_notes.items():
            out.append((start, start, midi, vel))
        return out
