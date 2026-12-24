"""Scaler Capability Matrix: only what was really tried, on which version and in which host, read and write apart.

The base table holds the measurements of 2026-12-23 on Scaler 3 v3.4.0 standalone, IN_DAW those made with the plug-in in Cubase 16
on the same day. What SIE later proves on this computer in a DAW is added by `record`, never assumed."""
from __future__ import annotations

import json
import time
from pathlib import Path

NATIVE, MIDI, UI, MANUAL, NO = "NATIVE_VERIFIED", "MIDI_VERIFIED", "UI_VERIFIED", "MANUAL", "UNSUPPORTED"
MEASURED = {"version": "3.4.0", "host": "standalone", "date": "2026-12-23", "windows": "11"}

# operation: (read, write, how it was proved / what is missing)
BASE: dict[str, tuple[str | None, str | None, str]] = {
    "main_track_chords": (NATIVE, MIDI, "Write: Detect MIDI import -> Add to Main Track; read: Export MIDI, Multi Track. 128 chords / 512 notes exact"),
    "main_track_chord_lengths": (NATIVE, UI, "Double / Half Length on all chords; 1/2, 1, 2 and 4 bars exact. One length per import: longer chords are repeated slots"),
    "main_track_rhythm_velocity": (NATIVE, NO, "Imported chords become equal blocks, velocity 110. Exact rhythm goes to a User Track"),
    "user_track_notes": (NATIVE, MIDI, "Real-time recording from a MIDI port into an armed User Track; pitch, start, velocity exact and lengths unambiguous on a 1/16 grid at 100, 240 and 480 BPM (up to 1612 notes in one track). The window has to be active only at the start and at the end of a take"),
    "user_track_create_rename_delete": (UI, UI, "Motions > Create User Track, track menu. At most 13 tracks (Main Track included) are visible to UI Automation; more are refused beforehand"),
    "track_sound_volume_pan": (MANUAL, MANUAL, "Mixer strip and panel 'Sounds' > Internal Sounds (50 sounds of 3.4.0), read back from the strip. Tried in Cubase 16 on 2026-12-24, not in the standalone. About six strips are in view; instrument plug-ins are chosen by hand"),
    "audio_export": (MANUAL, None, "Export Audio, range Arrangement, one track at a time with Solo and Mute; faster than real time (4:40 in 11 s). SIE measures masking on it and deletes the files. Tried in Cubase 16 on 2026-12-24, not in the standalone"),
    "independent_tracks": (NATIVE, MIDI, "User Tracks stayed identical after the Main Track was cleared and replaced"),
    "sketch_lanes": (UI, MIDI, "Seven lanes, 8 chords each. Reading gives chord names only, not notes. SIE clears only lanes it wrote. Lane 6 was once shown with three cells taken but no names, in Cubase and in the standalone, and empty the next day; a lane that looks like that counts as taken"),
    "sketch_to_main": (None, MANUAL, "Scaler's own 'Add to Main Track' in Section C; SIE writes the chosen variant to the Main Track directly instead"),
    "detect_scale": (UI, None, "Scale name shown by Scaler after detection"),
    "tempo": (UI, UI, "Global tempo field; locked while DAW Sync is on"),
    "transport": (None, UI, "Rewind, play, stop"),
    "daw_sync": (None, None, "Plug-in only: menu of the Play button. SIE switches it off while it records and on again afterwards. In Cubase 16 Scaler follows start and stop (tried from bar 1), but misses the first start after it was stopped with its own button"),
    "auto_voice_leading": (NATIVE, UI, "Button in the chord editor when chords are selected; the result is read by MIDI export and compared with Nocturne"),
    "voice_grouping_motion_humanize": (UI, MANUAL, "Switch state is readable; not driven by SIE because it changes playback of exact notes"),
    "motion_tracks": (NATIVE, MANUAL, "Exported with the arrangement; choosing a Motion is left to the user"),
    "explore_colors_circle_modulation_pages": (None, MANUAL, "Pages open and their buttons are named; results are musical suggestions for the user, SIE has its own engine"),
    "midi_editor_note_edit": (None, NO, "Notes in the editor have no accessible elements. Edits are made by writing a new verified track"),
    "midi_channel_per_track": (MANUAL, MANUAL, "Track menu > MIDI Output Channel, set and read again per track (scaler_midi_channels). Tried in Cubase 16 on 2026-12-24, not in the standalone. The output device is left to the user"),
    "chord_set_export": (NATIVE, None, "Export Chord Set (XML, notes only)"),
    "user_preset_export": (None, MANUAL, "Works only after saving a preset to the user's library; not done automatically"),
    "full_state_backup": (NATIVE, NATIVE, "Standalone only: Options > Save / Load a saved state. Restore proved by identical export. In a DAW the project holds the state"),
    "drag_and_drop_out": (None, MANUAL, "Dragging MIDI to the DAW needs the mouse"),
    "undo": (None, UI, "Undo / Redo buttons; SIE uses its own versions instead"),
}

IN_DAW: dict[str, dict[str, tuple[str | None, str | None]]] = {
    "Cubase 16": {"main_track_chords": (NATIVE, MIDI), "main_track_chord_lengths": (NATIVE, UI), "user_track_notes": (NATIVE, MIDI), "user_track_create_rename_delete": (UI, UI),
                  "tempo": (UI, UI), "transport": (UI, UI), "daw_sync": (UI, UI), "independent_tracks": (NATIVE, MIDI), "sketch_lanes": (UI, MIDI), "auto_voice_leading": (NATIVE, UI),
                  "track_sound_volume_pan": (UI, UI), "audio_export": (NATIVE, None), "midi_channel_per_track": (UI, UI)},
}


def _store(ws: Path) -> Path:
    return Path(ws) / "scaler" / "verified_hosts.json"


def load(ws: Path) -> dict:
    p = _store(ws)
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except ValueError:
        return {}


def record(ws: Path, host: str, version: str, op: str, side: str, status: str):
    """Called after a verified operation. Standalone entries of the base table need no record."""
    d = load(ws)
    d.setdefault(host, {}).setdefault(op, {})[side] = {"status": status, "scaler": version, "date": time.strftime("%Y-%m-%d")}
    p = _store(ws)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def matrix(ws: Path | None = None, host: str | None = None) -> dict:
    """Without a host: the measured table. For a DAW: only what has been proved there; everything else says so."""
    rows = {}
    seen = load(ws).get(host, {}) if ws and host else {}
    daw = host not in (None, "standalone")
    for k, (r, w, note) in BASE.items():
        row = {"read": r, "write": w, "note": note}
        if daw:
            mine, base = seen.get(k, {}), IN_DAW.get(host, {}).get(k, (None, None))
            row = {"read": mine.get("read", {}).get("status") or base[0] or (r if r in (None, NO) else MANUAL), "write": mine.get("write", {}).get("status") or base[1] or (w if w in (None, NO) else MANUAL),
                   "in_standalone": {"read": r, "write": w}, "verified_here": bool(mine) or any(base), "note": note}
            if k == "full_state_backup":
                row.update(read=MANUAL, write=MANUAL, note="save a version of the DAW project")
        rows[k] = row
    return {"measured": MEASURED, "host": host or "standalone", "levels": [NATIVE, MIDI, UI, MANUAL, NO], "operations": rows,
            **({"note": "in this host an operation counts as MANUAL until SIE has proved it here by readback"} if daw else {})}


def markdown() -> str:
    cub = matrix(None, "Cubase 16")["operations"]
    out = ["| Операция | Чтение | Запись | В Cubase 16: чтение / запись | Как проверено |", "|---|---|---|---|---|"]
    out += [f"| `{k}` | {r or '—'} | {w or '—'} | {cub[k]['read'] or '—'} / {cub[k]['write'] or '—'} | {n} |" for k, (r, w, n) in BASE.items()]
    return "\n".join(out)
