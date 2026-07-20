"""Deterministic post-filtering of raw transcription note events.

This is where much of the practical accuracy lives: it removes out-of-range and bleed-induced
phantom notes, merges fragmented same-pitch events, and caps simultaneous polyphony.
"""
from __future__ import annotations

from aitab.core import NoteEvent

from .params import TranscribeParams


def postfilter(events: list[NoteEvent], p: TranscribeParams) -> list[NoteEvent]:
    events = [e for e in events if p.range_min_midi <= e.pitch.midi <= p.range_max_midi]
    events = [e for e in events if e.confidence >= p.confidence_gate]
    floor = p.duration_floor_ms / 1000.0
    events = [e for e in events if e.duration_sec >= floor]
    events = _merge_same_pitch(events, p.merge_gap_ms / 1000.0)
    events = _cap_polyphony(events, p.polyphony_cap)
    events.sort(key=lambda e: (e.onset_sec, e.pitch.midi))
    return events


def _merge_same_pitch(events: list[NoteEvent], gap: float) -> list[NoteEvent]:
    """Merge consecutive same-pitch events separated by less than ``gap`` seconds."""
    by_pitch: dict[int, list[NoteEvent]] = {}
    for e in events:
        by_pitch.setdefault(e.pitch.midi, []).append(e)
    out: list[NoteEvent] = []
    for group in by_pitch.values():
        group.sort(key=lambda e: e.onset_sec)
        cur = group[0]
        for nxt in group[1:]:
            if nxt.onset_sec - cur.offset_sec <= gap:
                cur = NoteEvent(
                    onset_sec=cur.onset_sec,
                    offset_sec=max(cur.offset_sec, nxt.offset_sec),
                    pitch=cur.pitch,
                    velocity=max(cur.velocity, nxt.velocity),
                    confidence=max(cur.confidence, nxt.confidence),
                )
            else:
                out.append(cur)
                cur = nxt
        out.append(cur)
    return out


def _cap_polyphony(events: list[NoteEvent], cap: int) -> list[NoteEvent]:
    """At any instant keep at most ``cap`` notes, preferring higher confidence.

    Uses a sweep over onset/offset boundaries; when more than ``cap`` notes overlap, the
    lowest-confidence ones starting in that window are dropped.
    """
    if cap <= 0 or len(events) <= cap:
        return events
    ordered = sorted(events, key=lambda e: e.onset_sec)
    kept: list[NoteEvent] = []
    for e in ordered:
        active = [k for k in kept if k.offset_sec > e.onset_sec and k.onset_sec < e.offset_sec]
        if len(active) < cap:
            kept.append(e)
            continue
        weakest = min(active, key=lambda k: k.confidence)
        if e.confidence > weakest.confidence:
            kept.remove(weakest)
            kept.append(e)
    return kept
