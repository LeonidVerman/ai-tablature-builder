"""Pitch: a MIDI note number with a cents deviation, plus name parsing/formatting."""
from __future__ import annotations

from dataclasses import dataclass

_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
_NAME_TO_SEMITONE = {
    "C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11,
}


@dataclass(frozen=True, order=True)
class Pitch:
    """A pitch as MIDI note number + cents offset from equal temperament.

    Ordering is by (midi, cents), so pitches sort low-to-high.
    MIDI convention: C-1 = 0, A4 = 69, E2 = 40.
    """

    midi: int
    cents: float = 0.0

    def __post_init__(self) -> None:
        if not -50.0 <= self.cents < 50.0:
            raise ValueError(f"cents must be in [-50, 50), got {self.cents}")

    @staticmethod
    def from_name(name: str) -> Pitch:
        """Parse scientific pitch notation, e.g. 'E2', 'C#3', 'Bb1', 'G#0', 'A-1'."""
        s = name.strip()
        if not s:
            raise ValueError("empty pitch name")
        letter = s[0].upper()
        if letter not in _NAME_TO_SEMITONE:
            raise ValueError(f"bad note letter in {name!r}")
        semitone = _NAME_TO_SEMITONE[letter]
        i = 1
        while i < len(s) and s[i] in "#b♯♭":
            semitone += 1 if s[i] in "#♯" else -1
            i += 1
        octave_str = s[i:]
        try:
            octave = int(octave_str)
        except ValueError as e:
            raise ValueError(f"bad octave in {name!r}") from e
        return Pitch(midi=(octave + 1) * 12 + semitone)

    @property
    def name(self) -> str:
        """Sharp-spelled scientific name of the nearest equal-tempered semitone."""
        octave = self.midi // 12 - 1
        return f"{_NAMES_SHARP[self.midi % 12]}{octave}"

    @property
    def frequency(self) -> float:
        """Frequency in Hz at A4 = 440 (ignores any global reference offset)."""
        return float(440.0 * 2.0 ** ((self.midi - 69 + self.cents / 100.0) / 12.0))

    def transposed(self, semitones: int) -> Pitch:
        return Pitch(midi=self.midi + semitones, cents=self.cents)

    def __str__(self) -> str:
        if abs(self.cents) < 0.5:
            return self.name
        return f"{self.name}{self.cents:+.0f}c"
