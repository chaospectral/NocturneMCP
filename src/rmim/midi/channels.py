"""Which MIDI channel a track leaves RMIM on (REAPER push, SMF, DAWproject and every check use this one rule).

Falcon and Omnisphere play channel 1 only until parts are assigned to other channels, so a melodic track that carries
channel 3 or 10 is silent there. Rule: everything on a melodic track goes to the track's own channel (`midi_channel`,
channel 1 by default). Drum tracks keep the channels of their notes, unless they drive one of those instruments.
"""
from __future__ import annotations

import re

DRUM_ROLES = {"rhythm", "drums", "perc", "percussion"}
CHANNEL_1_INSTRUMENTS = re.compile(r"falcon|omnisphere", re.I)


def out_channel(track, instrument: str | None = None) -> int | None:
    """0-based channel for all events of the track; None = keep the channel of each event.
    midi_channel -1: a part imported from Cubase that really uses several channels."""
    if track.role not in DRUM_ROLES:
        return track.midi_channel if track.midi_channel >= 0 else None
    name = instrument or (track.instrument.name if track.instrument else "")
    return 0 if CHANNEL_1_INSTRUMENTS.search(name or "") else None


def planned_notes(track, instrument: str | None = None) -> list[dict]:
    """The track's notes in project beats exactly as they are written out."""
    from .smf import window_notes
    return window_notes(track.clips, None, out_channel(track, instrument))
