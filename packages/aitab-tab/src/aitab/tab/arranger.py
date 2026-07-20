"""DpTabArranger: assign (string, fret) to each note by dynamic programming.

Chord events are Viterbi-decoded over candidate voicings to minimise total playing cost (local
ergonomics + hand travel). Works against the general Tuning contract (any 6..10 strings, any
open pitches) and never crashes on out-of-range pitches — those are octave-shifted into range
and flagged with confidence 0.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import groupby

from aitab.core import Pitch, QuantizedNote, TabArranger, Tuning

from .cost import CostWeights, Voicing, local_cost, transition_cost

_MAX_FRET = 24
_MAX_SPAN = 5             # max fret span within a chord (open strings exempt)
_MAX_OCTAVE_SHIFTS = 3    # attempts to bring an out-of-range pitch into playable range
_MAX_VOICINGS = 4000      # safety cap on a chord's Cartesian expansion


@dataclass
class _NotePlan:
    """A note's fretting options after range handling."""

    note: QuantizedNote
    positions: list[tuple[int, int]]   # candidate (string, fret)
    adjusted_pitch: Pitch
    confidence_factor: float           # 1.0 normally, 0.0 if octave-shifted / clamped to fit


class DpTabArranger(TabArranger):
    def __init__(self, weights: CostWeights | None = None) -> None:
        self.w = weights or CostWeights()

    def arrange(self, notes: tuple[QuantizedNote, ...],
                tuning: Tuning) -> tuple[QuantizedNote, ...]:
        if not notes:
            return ()
        events = self._group_events(notes)
        plans_per_event = [[self._plan_note(n, tuning) for n in ev] for ev in events]
        voicings_per_event = [self._candidate_voicings(p) for p in plans_per_event]
        chosen = self._viterbi(voicings_per_event)
        return self._apply(plans_per_event, chosen)

    # -- grouping ---------------------------------------------------------------
    def _group_events(self, notes: tuple[QuantizedNote, ...]) -> list[list[QuantizedNote]]:
        ordered = sorted(notes, key=lambda n: (n.tick, n.pitch.midi))
        return [list(g) for _, g in groupby(ordered, key=lambda n: n.tick)]

    # -- range handling ---------------------------------------------------------
    def _plan_note(self, note: QuantizedNote, tuning: Tuning) -> _NotePlan:
        pitch = note.pitch
        positions = tuning.candidate_positions(pitch, _MAX_FRET)
        factor = 1.0
        shifts = 0
        while not positions and shifts < _MAX_OCTAVE_SHIFTS:
            pitch = pitch.transposed(12)   # too low to fret -> raise an octave
            positions = tuning.candidate_positions(pitch, _MAX_FRET)
            factor = 0.0
            shifts += 1
        if not positions:
            # Still unplayable (e.g. above the top of the neck): clamp to the lowest open
            # string, mark confidence 0. Never crash; keep the tab loadable.
            positions = [(tuning.n_strings, 0)]
            pitch = tuning.open_pitch(tuning.n_strings)
            factor = 0.0
        return _NotePlan(note=note, positions=positions, adjusted_pitch=pitch,
                         confidence_factor=factor)

    # -- candidate voicings for a chord -----------------------------------------
    def _candidate_voicings(self, plans: list[_NotePlan]) -> list[Voicing]:
        results: list[Voicing] = []
        current: list[tuple[int, int]] = []
        used: set[int] = set()

        def backtrack(i: int) -> None:
            if len(results) >= _MAX_VOICINGS:
                return
            if i == len(plans):
                if self._span_ok(current):
                    results.append(tuple(current))
                return
            for string, fret in plans[i].positions:
                if string in used:
                    continue
                current.append((string, fret))
                used.add(string)
                backtrack(i + 1)
                used.remove(string)
                current.pop()

        backtrack(0)
        if not results:
            # No conflict-free assignment within the span limit; greedy fallback so we still
            # produce a voicing (span constraint relaxed).
            results = [self._greedy(plans)]
        return results

    def _span_ok(self, voicing: list[tuple[int, int]]) -> bool:
        fretted = [f for _, f in voicing if f > 0]
        return not fretted or (max(fretted) - min(fretted)) <= _MAX_SPAN

    def _greedy(self, plans: list[_NotePlan]) -> Voicing:
        used: set[int] = set()
        out: list[tuple[int, int]] = []
        for p in plans:
            choice = next((pos for pos in p.positions if pos[0] not in used), p.positions[0])
            used.add(choice[0])
            out.append(choice)
        return tuple(out)

    # -- DP (full Viterbi, back-pointers into the previous layer) ---------------
    def _viterbi(self, voicings_per_event: list[list[Voicing]]) -> list[Voicing]:
        if not voicings_per_event:
            return []
        # Per event: parallel lists of (best_total_cost, back_index_into_prev_layer).
        layers: list[list[tuple[float, int]]] = []
        for i, voicings in enumerate(voicings_per_event):
            row: list[tuple[float, int]] = []
            for v in voicings:
                lc = local_cost(v, self.w)
                if i == 0:
                    row.append((lc, -1))
                    continue
                prev_row = layers[i - 1]
                prev_voicings = voicings_per_event[i - 1]
                best_c = None
                best_k = 0
                for k, (pcost, _) in enumerate(prev_row):
                    c = pcost + transition_cost(prev_voicings[k], v, self.w) + lc
                    if best_c is None or c < best_c:
                        best_c = c
                        best_k = k
                row.append((best_c if best_c is not None else lc, best_k))
            layers.append(row)

        # Backtrack from the cheapest final state.
        chosen_rev: list[Voicing] = []
        idx = min(range(len(layers[-1])), key=lambda k: layers[-1][k][0])
        for i in range(len(layers) - 1, -1, -1):
            chosen_rev.append(voicings_per_event[i][idx])
            idx = layers[i][idx][1]
            if idx < 0:
                break
        chosen_rev.reverse()
        return chosen_rev

    # -- apply ------------------------------------------------------------------
    def _apply(self, plans_per_event: list[list[_NotePlan]],
               chosen: list[Voicing]) -> tuple[QuantizedNote, ...]:
        out: list[QuantizedNote] = []
        for plans, voicing in zip(plans_per_event, chosen, strict=True):
            for plan, (string, fret) in zip(plans, voicing, strict=True):
                conf = plan.note.confidence * plan.confidence_factor
                out.append(replace(
                    plan.note, string=string, fret=fret,
                    pitch=plan.adjusted_pitch, confidence=conf,
                ))
        out.sort(key=lambda n: (n.tick, n.string or 0))
        return tuple(out)
