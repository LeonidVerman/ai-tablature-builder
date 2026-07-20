"""aitab.export — serialize the Score model to MIDI, MusicXML, and .gp5."""
from __future__ import annotations

from aitab.core import ScoreExporter

from .errors import ExportError, UnsupportedByFormatError
from .gp5 import Gp5Exporter
from .midi import MidiExporter
from .musicxml import MusicXmlExporter

_EXPORTERS: dict[str, type[ScoreExporter]] = {
    MidiExporter.format_id: MidiExporter,
    MusicXmlExporter.format_id: MusicXmlExporter,
    Gp5Exporter.format_id: Gp5Exporter,
}


def available_formats() -> list[str]:
    return list(_EXPORTERS)


def get_exporter(format_id: str) -> ScoreExporter:
    try:
        return _EXPORTERS[format_id]()
    except KeyError:
        raise ValueError(
            f"unknown export format {format_id!r}; available: {available_formats()}"
        ) from None


__all__ = [
    "MidiExporter",
    "MusicXmlExporter",
    "Gp5Exporter",
    "get_exporter",
    "available_formats",
    "ExportError",
    "UnsupportedByFormatError",
]
