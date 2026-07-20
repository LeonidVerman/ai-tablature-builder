"""DefaultQuantizer: snap NoteEvents to the shared metric grid (deterministic).

Snaps onsets/offsets to the grid in tick space, groups near-simultaneous onsets into chords,
enforces a minimum duration, and de-duplicates. Swing and triplets are reserved (v1 = straight).
"""
from __future__ import annotations

from dataclasses import replace

from aitab.core import (
    GridSpec,
    NoteEvent,
    NoteEventList,
    QuantizedNote,
    Quantizer,
    TempoMap,
)


class DefaultQuantizer(Quantizer):
    def quantize(self, notes: NoteEventList, tempo_map: TempoMap, *,
                 grid: GridSpec) -> tuple[QuantizedNote, ...]:
        grid_ticks = tempo_map.ppq * 4 // grid.subdivision
        chord_window_ticks = self._ms_to_ticks(grid.chord_window_ms, tempo_map)

        placed: list[QuantizedNote] = []
        for ev in notes:
            placed.append(self._place(ev, tempo_map, grid_ticks))

        placed.sort(key=lambda n: (n.tick, n.pitch.midi))
        snapped = self._group_chords(placed, chord_window_ticks)
        return tuple(self._dedupe(snapped))

    # -- internals --------------------------------------------------------------
    def _place(self, ev: NoteEvent, tm: TempoMap, grid_ticks: int) -> QuantizedNote:
        onset_tick_raw = tm.sec_to_tick(ev.onset_sec)
        offset_tick_raw = tm.sec_to_tick(ev.offset_sec)
        onset = self._snap(onset_tick_raw, grid_ticks)
        offset = self._snap(offset_tick_raw, grid_ticks)
        duration = max(grid_ticks, offset - onset)
        snap_error_ms = abs(tm.tick_to_sec(onset) - ev.onset_sec) * 1000.0
        return QuantizedNote(
            tick=onset,
            duration_ticks=duration,
            pitch=ev.pitch,
            velocity=ev.velocity,
            confidence=ev.confidence,
            snap_error_ms=snap_error_ms,
        )

    @staticmethod
    def _snap(tick: int, grid_ticks: int) -> int:
        return int(round(tick / grid_ticks)) * grid_ticks

    @staticmethod
    def _ms_to_ticks(ms: float, tm: TempoMap) -> int:
        # Convert a duration in ms to ticks using the local tempo at the start of the piece.
        sec_per_tick = (tm.tick_to_sec(tm.ppq) - tm.tick_to_sec(0)) / tm.ppq
        if sec_per_tick <= 0:
            return 0
        return int(round((ms / 1000.0) / sec_per_tick))

    def _group_chords(self, notes: list[QuantizedNote], window_ticks: int
                      ) -> list[QuantizedNote]:
        """Collapse onsets within ``window_ticks`` to a shared tick so chords stay aligned."""
        if not notes or window_ticks <= 0:
            return notes
        out: list[QuantizedNote] = []
        anchor = notes[0].tick
        for n in notes:
            if n.tick - anchor <= window_ticks and n.tick != anchor:
                out.append(replace(n, tick=anchor))
            else:
                anchor = n.tick
                out.append(n)
        return out

    def _dedupe(self, notes: list[QuantizedNote]) -> list[QuantizedNote]:
        """Keep one note per (tick, pitch); prefer the higher confidence / longer duration."""
        best: dict[tuple[int, int], QuantizedNote] = {}
        for n in notes:
            key = (n.tick, n.pitch.midi)
            cur = best.get(key)
            if cur is None or (n.confidence, n.duration_ticks) > (cur.confidence,
                                                                  cur.duration_ticks):
                best[key] = n
        return sorted(best.values(), key=lambda n: (n.tick, n.pitch.midi))
