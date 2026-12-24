"""Timbre testing: test MIDI design, TimbreProfile extraction from a real render, and composition constraints."""
from __future__ import annotations

import statistics
from typing import Any

import numpy as np

from ..ir.model import NoteEv
from .analysis import adsr, analyze_signal, load, pitch_track, spectral_features, stereo


def test_plan(register: tuple[int, int] = (36, 84), tempo_bpm: float = 120.0, gap_s: float = 4.0, long_s: float = 3.0) -> dict:
    """Events in seconds and beats. Each event has a capture window long enough for its release tail."""
    lo, hi = register
    mid = (lo + hi) // 2
    regs = [lo + 5, mid, hi - 5]
    events: list[dict] = []
    t = .5

    def add(kind, pitches, dur, vel):
        nonlocal t
        events.append({"kind": kind, "pitches": pitches, "start_s": round(t, 4), "off_s": round(t + dur, 4),
                       "window_end_s": round(t + dur + gap_s, 4), "velocity": vel})
        t += dur + gap_s

    for p in regs:
        for v in (40, 80, 120):
            add("single", [p], long_s, v)
    add("short", [mid], .12, 100)
    events.append({"kind": "repeated", "pitches": [mid], "start_s": round(t, 4), "off_s": round(t + 2, 4),
                   "window_end_s": round(t + 2 + gap_s, 4), "velocity": 90, "repeat_every_s": .25})
    t += 2 + gap_s
    add("interval_fifth", [mid, mid + 7], long_s, 90)
    add("chord_minor", [mid - 12, mid - 5, mid, mid + 3], long_s, 90)
    add("cluster", [mid, mid + 1, mid + 2], long_s, 90)
    phrase = [mid, mid + 2, mid + 3, mid + 7, mid + 5, mid + 3, mid + 2, mid]
    events.append({"kind": "phrase", "pitches": phrase, "start_s": round(t, 4), "off_s": round(t + len(phrase) * .5, 4),
                   "window_end_s": round(t + len(phrase) * .5 + gap_s, 4), "velocity": 85, "step_s": .5})
    t += len(phrase) * .5 + gap_s
    spb = 60 / tempo_bpm
    notes: list[dict] = []
    for e in events:
        if e["kind"] == "repeated":
            k = 0
            while e["start_s"] + k * e["repeat_every_s"] < e["off_s"] - 1e-9:
                notes.append({"pitch": e["pitches"][0], "start": (e["start_s"] + k * .25) / spb, "duration": .2 / spb, "velocity": e["velocity"]})
                k += 1
        elif e["kind"] == "phrase":
            for i, p in enumerate(e["pitches"]):
                notes.append({"pitch": p, "start": (e["start_s"] + i * .5) / spb, "duration": .45 / spb, "velocity": e["velocity"]})
        else:
            for p in e["pitches"]:
                notes.append({"pitch": p, "start": e["start_s"] / spb, "duration": (e["off_s"] - e["start_s"]) / spb, "velocity": e["velocity"]})
    for n in notes:
        n["start"], n["duration"] = round(n["start"], 6), round(n["duration"], 6)
    return {"tempo_bpm": tempo_bpm, "length_s": round(t, 3), "events": events, "notes": notes}


def profile_from_render(path: str, plan: dict, name: str = "", plugin: str = "", preset: str = "") -> dict:
    x, sr = load(path)
    per = []
    for e in plan["events"]:
        a, b = int(e["start_s"] * sr), min(x.shape[0], int(e["window_end_s"] * sr))
        seg = x[a:b]
        if seg.shape[0] < sr * .1:
            continue
        r = analyze_signal(seg, sr, spectral=True, pitch=e["kind"] == "single", note_on_s=0.0, note_off_s=e["off_s"] - e["start_s"])
        per.append({"event": e, "analysis": r})
    singles = [p for p in per if p["event"]["kind"] == "single" and not p["analysis"]["silent"]]
    if not singles:
        return {"name": name, "plugin": plugin, "preset": preset, "silent": True,
                "note": "render was silent: instrument not producing audio (offline plugin, missing library, routing?)"}
    med = lambda vals: round(statistics.median(vals), 4) if vals else None
    env = [p["analysis"].get("envelope", {}) for p in singles]
    att = [e["attack_s"] for e in env if e.get("attack_s") is not None]
    rel = [e["release_s"] for e in env if e.get("release_s") is not None]
    sus = [e["sustain_db_rel_peak"] for e in env if e.get("sustain_db_rel_peak") is not None]
    cents = [p["analysis"]["spectral"]["centroid_hz"] for p in singles]
    flat = [p["analysis"]["spectral"]["flatness"] for p in singles]
    lows = [p["analysis"]["spectral"]["band_low_hz"] for p in singles]
    highs = [p["analysis"]["spectral"]["band_high_hz"] for p in singles]
    stab = [p["analysis"].get("pitch", {}).get("pitch_stability_cents_std") for p in singles]
    stab = [s for s in stab if s is not None]
    # velocity response: loudness/centroid at v40 vs v120 for the middle register
    byv = {}
    for p in singles:
        byv.setdefault(p["event"]["velocity"], []).append(p["analysis"])
    vel_resp = None
    if 40 in byv and 120 in byv:
        l40 = statistics.mean(a["integrated_lufs"] for a in byv[40])
        l120 = statistics.mean(a["integrated_lufs"] for a in byv[120])
        c40 = statistics.mean(a["spectral"]["centroid_hz"] for a in byv[40])
        c120 = statistics.mean(a["spectral"]["centroid_hz"] for a in byv[120])
        vel_resp = {"loudness_range_db": round(l120 - l40, 2), "brightness_change_hz": round(c120 - c40, 1),
                    "velocity_sensitive": abs(l120 - l40) > 3}
    chord = next((p for p in per if p["event"]["kind"] == "chord_minor"), None)
    single_mid = next((p for p in singles if p["event"]["velocity"] == 80 and p["event"]["pitches"][0] == plan["events"][3]["pitches"][0]), singles[0])
    poly = None
    if chord and not chord["analysis"]["silent"]:
        poly = {"chord_vs_single_lufs": round(chord["analysis"]["integrated_lufs"] - single_mid["analysis"]["integrated_lufs"], 2),
                "chord_flatness": chord["analysis"]["spectral"]["flatness"],
                "note": "expected about +6 dB for 4 independent voices; much less suggests voice stealing/mono or strong compression"}
    short = next((p for p in per if p["event"]["kind"] == "short"), None)
    short_ok = bool(short and not short["analysis"]["silent"] and short["analysis"]["peak_dbfs"] > single_mid["analysis"]["peak_dbfs"] - 12)
    rep = next((p for p in per if p["event"]["kind"] == "repeated"), None)
    rep_onsets = len(rep["analysis"].get("onsets_s", [])) if rep and not rep["analysis"]["silent"] else 0
    width = [p["analysis"]["stereo"].get("side_to_mid_db") for p in singles if p["analysis"]["stereo"].get("channels") == 2]
    width = [w for w in width if w is not None]
    loud_by_reg = {}
    for p in singles:
        loud_by_reg.setdefault(p["event"]["pitches"][0], []).append(p["analysis"]["integrated_lufs"])
    density = min(1.0, .5 * med(flat) * 4 + .5 * min(1.0, (statistics.median(highs) / max(1, statistics.median(lows))) / 200))
    prof = {
        "name": name, "plugin": plugin, "preset": preset, "source_render": path, "sample_rate": sr,
        "attack_s": med(att), "sustain_db_rel_peak": med(sus), "release_s": med(rel),
        "release_exceeds_capture": any(e.get("release_exceeds_capture") for e in env),
        "spectral_centroid_hz": med(cents), "band_low_hz": med(lows), "band_high_hz": med(highs), "noise_flatness": med(flat),
        "spectral_density": round(density, 3), "pitch_stability_cents_std": med(stab), "pitched": bool(stab) and statistics.median(stab) < 40,
        "velocity_response": vel_resp, "polyphony": poly, "short_notes_speak": short_ok, "repeated_note_onsets_detected": rep_onsets,
        "stereo_side_to_mid_db": med(width), "loudness_by_register_lufs": {k: round(statistics.mean(v), 2) for k, v in loud_by_reg.items()},
        "events_analyzed": len(per),
    }
    prof["constraints"] = constraints(prof)
    return prof


def constraints(prof: dict, tempo_bpm: float = 80.0) -> dict:
    """Composition rules derived from a TimbreProfile (consumed by melody/counterpoint/bass/rhythm generators)."""
    att = prof.get("attack_s") or 0.0
    rel = prof.get("release_s") or 0.0
    spb = 60 / tempo_bpm
    c = {"min_note_beats": round(max(.25, att * 1.5 / spb), 3), "overlap_beats_from_release": round(rel / spb, 2),
         "max_notes_per_beat": round(2.0 if att < .05 else 1.0 if att < .3 else .5 if att < 1.0 else .25, 2), "rules": []}
    if att >= 1.0:
        c["rules"].append(f"slow attack ({att:.1f}s): avoid notes shorter than {c['min_note_beats']} beats unless a swell is intended")
    if rel >= 3.0:
        c["rules"].append(f"long release ({rel:.1f}s): consecutive chords overlap ~{c['overlap_beats_from_release']} beats; prefer common tones / slower harmonic rhythm")
    if (prof.get("spectral_density") or 0) > .6:
        c["rules"].append("spectrally dense: use sparser parts and leave register space for the melody")
    if prof.get("polyphony") and prof["polyphony"]["chord_vs_single_lufs"] < 2:
        c["rules"].append("weak polyphony response (mono/voice-limited?): avoid chords on this patch")
    if not prof.get("short_notes_speak", True):
        c["rules"].append("very short notes do not speak: unsuitable for fast sequences")
    if prof.get("pitched") is False:
        c["rules"].append("unpitched/unstable pitch: use as texture, not for melodic lines")
    return c
