from __future__ import annotations

from pathlib import Path

import guitarpro as gp
import mido
import pytest
from music21 import converter

from aitab.core import Score
from aitab.export import (
    Gp5Exporter,
    MidiExporter,
    MusicXmlExporter,
    UnsupportedByFormatError,
    available_formats,
    get_exporter,
)


def test_registry() -> None:
    assert set(available_formats()) == {"midi", "musicxml", "gp5"}
    assert isinstance(get_exporter("gp5"), Gp5Exporter)
    with pytest.raises(ValueError):
        get_exporter("nope")


def test_midi_roundtrip(sample_score: Score, tmp_path: Path) -> None:
    out = MidiExporter().export(sample_score, tmp_path / "s.mid")
    mid = mido.MidiFile(str(out))
    assert mid.ticks_per_beat == 960
    assert mid.type == 1
    # 1 conductor + 1 instrument track
    assert len(mid.tracks) == 2
    notes_on = [m for tr in mid.tracks for m in tr if m.type == "note_on" and m.velocity > 0]
    # 6 source notes, but the two tied E2 pieces merge into fewer note_ons; chord = 2 note_ons
    assert len(notes_on) >= 5
    # tempo present
    assert any(m.type == "set_tempo" for m in mid.tracks[0])


def test_midi_tie_merges_into_one_note(sample_score: Score, tmp_path: Path) -> None:
    out = MidiExporter().export(sample_score, tmp_path / "s.mid")
    mid = mido.MidiFile(str(out))
    # E2 (midi 40) should sound exactly once despite being split across the barline
    e2_ons = [m for tr in mid.tracks for m in tr
              if m.type == "note_on" and m.note == 40 and m.velocity > 0]
    assert len(e2_ons) == 1


def test_gp5_roundtrip(sample_score: Score, tmp_path: Path) -> None:
    out = Gp5Exporter().export(sample_score, tmp_path / "s.gp5")
    song = gp.parse(str(out))
    assert song.title == "Sample"
    assert song.tempo == 120
    assert len(song.tracks) == 1
    assert [s.value for s in song.tracks[0].strings] == [64, 59, 55, 50, 45, 40]
    beat0 = song.tracks[0].measures[0].voices[0].beats[0]
    assert {(n.string, n.value) for n in beat0.notes} == {(6, 3), (5, 5)}
    # a tie note exists somewhere (the cross-barline E2)
    types = [str(n.type) for m in song.tracks[0].measures
             for v in m.voices for b in v.beats for n in b.notes]
    assert any(t.endswith("tie") for t in types)


def test_gp5_seven_string_ok(seven_string_score: Score, tmp_path: Path) -> None:
    out = Gp5Exporter().export(seven_string_score, tmp_path / "s7.gp5")
    song = gp.parse(str(out))
    assert len(song.tracks[0].strings) == 7


def test_gp5_rejects_eight_strings(tmp_path: Path) -> None:
    from aitab.core import GuitarPart, Pitch, QuantizedNote, TempoMap, TimeSignature, Tuning
    from aitab.score import DefaultScoreAssembler
    tm = TempoMap(ppq=960, beats_sec=tuple(i * 0.5 for i in range(9)),
                  downbeat_indices=(0, 4, 8), time_signatures=((0, TimeSignature(4, 4)),))
    note = QuantizedNote(tick=0, duration_ticks=960, pitch=Pitch.from_name("F1"),
                         string=8, fret=0)
    score = DefaultScoreAssembler().assemble(
        {GuitarPart.FULL: (note,)}, Tuning.standard(8), tm)
    with pytest.raises(UnsupportedByFormatError):
        Gp5Exporter().export(score, tmp_path / "s8.gp5")


def test_musicxml_roundtrip(sample_score: Score, tmp_path: Path) -> None:
    out = MusicXmlExporter().export(sample_score, tmp_path / "s.musicxml")
    assert out.exists()
    parsed = converter.parse(str(out))
    parts = list(parsed.parts)
    assert len(parts) == 1
    pitched = list(parts[0].recurse().notes)
    assert len(pitched) >= 4
