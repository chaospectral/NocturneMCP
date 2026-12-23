"""Plugin Intelligence: installed-plugin inventory, capability profiles from real scans, semantic parameter
resolution (never invented: only names the plugin reported), preset discovery (.vstpreset on disk +
REAPER-enumerable programs) and vendor adapters describing *verified-or-not* control surfaces.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

SEMANTIC = {
    "filter_cutoff": [r"\bcut ?off\b", r"\bcutoff\b", r"\bfilter.*freq", r"\bfreq.*filter", r"\bflt.*cut", r"\bcutoff\b"],
    "filter_resonance": [r"\breso", r"\bresonance\b", r"\bq\b", r"\bemphasis\b"],
    "amp_attack": [r"\bamp.*attack", r"\battack\b", r"\benv ?1 attack", r"\baeg.*att"],
    "amp_release": [r"\bamp.*release", r"\brelease\b", r"\benv ?1 release", r"\baeg.*rel"],
    "reverb_mix": [r"\breverb.*(mix|level|amount|send|dry/?wet)", r"\bfx.*reverb", r"\brev.*mix"],
    "delay_mix": [r"\bdelay.*(mix|level|amount|send)", r"\bdly.*mix"],
    "delay_feedback": [r"\bdelay.*feedback", r"\bfeedback\b"],
    "lfo_rate": [r"\blfo.*(rate|speed|freq)"],
    "mod_depth": [r"\b(mod|lfo).*(depth|amount|amt)"],
    "macro": [r"\bmacro\b", r"\bquick ?control", r"\bqc ?\d", r"\bm\d\b", r"\bmorph\b"],
    "master_volume": [r"\bmaster.*vol", r"\bmain.*vol", r"\boutput.*(gain|level|vol)", r"^volume$"],
    "stereo_width": [r"\bwidth\b", r"\bspread\b", r"\bstereo\b"],
    "pitch": [r"\btune\b", r"\bpitch\b", r"\bcoarse\b", r"\bdetune\b"],
    "drive": [r"\bdrive\b", r"\bsaturat", r"\bdistort"],
}

# Vendor/plugin adapters: knowledge about *how* to reach things, each claim tagged with its status.
ADAPTERS: dict[str, dict] = {
    **{name:{"match":match,"kind":kind,"control":["Host-published parameters only"],"limits":["Check local scan, library and preset access"],"suggested_roles":roles}
       for name,match,kind,roles in [
       ("Knif Audio Knifonium","knifonium","synth",["bass","lead","sequence","drone"]),
       ("Audiomodern Soundbox","soundbox","sample instrument",["pad","choir","texture"]),
       ("VPS Avenger 2","avenger","synth",["arp","sequence","bass","lead"])]},
    "HALion 7": {"match": r"halion 7", "kind": "sampler/synth workstation",
                 "control": ["VST3 automation params (Quick Controls, slot/program params as published)",
                             "programs via .vstpreset (TrackFX_SetPreset with file path)", "multi-out up to 70 channels"],
                 "limits": ["internal zone/layer editing is not exposed as VST parameters",
                            "MediaBay factory content lives in .vstsound containers: load via saved .vstpreset only"],
                 "articulations": "per-program trigger pads/keyswitches: build map by test-note discovery"},
    "Padshop": {"match": r"padshop", "kind": "granular/spectral synth",
                "control": ["Inspect exposed parameters and available presets on the current instance"],
                "limits": ["Check host preset enumeration and available .vstpreset files"]},
    "Falcon": {"match": r"falcon", "kind": "hybrid instrument",
               "control": ["host-automatable params are the Macros / exposed controls of the loaded program",
                           "34 outputs (VST3i)"],
               "limits": ["deep program tree (layers/keygroups/oscillators/modulators) is not reachable from the host",
                          "UVI script/UI only; use Macros for sound design"]},
    "Pigments": {"match": r"pigments", "kind": "wavetable/virtual-analog/granular/sample synth",
                 "control": ["engine, filter, envelope, macro params are exposed as VST3 params (verify per version by scan)"],
                 "limits": ["preset browser content: load via .vstpreset if exported; Arturia factory bank not enumerated by REAPER"]},
    "Omnisphere": {"match": r"omnisphere", "kind": "multi-layer synth",
                   "control": ["host automation must be mapped inside Omnisphere ('Automation' learn) before params appear meaningful"],
                   "limits": ["patch browsing is internal (STEAM library); .prt_omn patches not loadable by host API",
                              "use saved REAPER FX presets / state chunks for recall"]},
    "Groove Agent": {"match": r"groove agent", "kind": "drum instrument",
                     "control": ["kit pads via MIDI notes (map discovered with test notes / reaper-daemon discover_drum_map)",
                                 "64 outputs"],
                     "limits": ["kit note maps differ per kit: never assume General MIDI"]},
    "EZdrummer 3": {"match": r"ezdrummer", "kind": "drum instrument", "control": ["ezdrummer_scan", "ezdrummer_midi", "ezdrummer_probe", "rhythm via measured palette"], "limits": ["Confirm version, kit and note names. No direct EZX browser access assumed."]},
    "Scaler 3": {"match": r"scaler", "kind": "harmony assistant (MIDI effect/instrument)",
                 "control": ["MIDI in (melody/chords) and MIDI out (generated parts) through REAPER routing",
                             "state recall via REAPER FX state chunk"],
                 "limits": ["no documented API for its internal chord sets / detection results: RMIM uses its own Harmony Engine and",
                            "exchanges plain MIDI with Scaler; it never pretends to drive Scaler's internal UI"]},
}


def parse_installed(entry: str) -> dict:
    """'VST3i: Padshop (Steinberg Media Technologies) || C:\\...\\Padshop.vst3' -> fields."""
    name, _, ident = entry.partition(" || ")
    m = re.match(r"^(?P<fmt>[A-Z0-9]+i?):\s*(?P<name>.+?)(?:\s*\((?P<vendor>[^()]+)\))?(?:\s*\((?P<io>[^()]*)\))?\s*$", name)
    d = {"raw": entry, "ident": ident}
    if m:
        fmt = m.group("fmt")
        d.update({"format": fmt.rstrip("i"), "instrument": fmt.endswith("i"), "name": m.group("name").strip(),
                  "vendor": (m.group("vendor") or "").strip() or None, "io": m.group("io")})
        if d["io"] and not re.search(r"\d", d["io"] or ""):
            d["vendor"], d["io"] = d["io"], None
    else:
        d.update({"name": name})
    for aname, a in ADAPTERS.items():
        if re.search(a["match"], d.get("name", ""), re.I):
            d["adapter"] = aname
    return d


def capability_profile(fx_name: str, scan: dict, presets: dict | None = None, vstpresets: list[str] | None = None) -> dict:
    """Build a capability profile from a REAL parameter scan (fx_params) — nothing is assumed."""
    params = scan.get("params", [])
    semantic = resolve_all(params)
    discrete = [p["index"] for p in params if p.get("toggle") or (p.get("step") and p["step"] >= .01)]
    adapter = next((a for a in ADAPTERS.values() if re.search(a["match"], fx_name, re.I)), None)
    return {"plugin": fx_name, "parameter_count": scan.get("count", len(params)), "scanned": len(params),
            "discrete_params": len(discrete), "toggles": sum(1 for p in params if p.get("toggle")),
            "semantic_map": semantic, "unresolved_semantics": [k for k, v in semantic.items() if not v],
            "reaper_programs": (presets or {}).get("count", 0), "vstpreset_files": len(vstpresets or []),
            "current_preset": scan.get("preset"), "adapter": adapter,
            "verified": {"parameters": bool(params), "presets_enumerable": bool((presets or {}).get("count")) or bool(vstpresets)},
            "note": "Only parameters reported by the plugin are listed. Internal modules not published as parameters are unreachable."}


def resolve(params: list[dict], semantic: str, top: int = 3) -> list[dict]:
    pats = SEMANTIC.get(semantic, [re.escape(semantic)])
    out = []
    for p in params:
        n = (p.get("name") or "").lower()
        for rank, pat in enumerate(pats):
            if re.search(pat, n):
                score = 1.0 - rank * .1
                if re.search(r"\b(a|layer ?1|osc ?1|env ?1|filter ?1)\b", n):
                    score += .05
                if any(w in n for w in ("enable", "type", "mode", "sync", "on/off")):
                    score -= .5
                out.append({"index": p["index"], "name": p["name"], "display": p.get("display"), "score": round(score, 2)})
                break
    out.sort(key=lambda x: (-x["score"], x["index"]))
    return out[:top]


def resolve_all(params: list[dict]) -> dict[str, list[dict]]:
    return {k: resolve(params, k) for k in SEMANTIC}


def find_vstpresets(plugin_name: str, vendor: str | None = None, extra_dirs: list[str] | None = None, limit: int = 2000) -> list[str]:
    """Search standard VST3 preset locations (and configured library roots such as D:/Z:) for .vstpreset files."""
    home = Path(os.environ.get("USERPROFILE", str(Path.home())))
    roots = [home / "Documents" / "VST3 Presets", Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "VST3 Presets",
             Path(os.environ.get("APPDATA", str(home))) / "VST3 Presets"] + [Path(d) for d in (extra_dirs or [])]
    key = re.sub(r"[^a-z0-9]", "", plugin_name.lower())
    found = []
    for r in roots:
        if not r.exists():
            continue
        for dirpath, _, files in os.walk(r):
            if key and key not in re.sub(r"[^a-z0-9]", "", dirpath.lower()):
                continue
            for f in files:
                if f.lower().endswith(".vstpreset"):
                    found.append(str(Path(dirpath) / f))
                    if len(found) >= limit:
                        return found
    return found


def vstpreset_info(path: str) -> dict:
    """Read the VST3 preset header (class id) without loading the plugin."""
    with open(path, "rb") as f:
        head = f.read(48)
    if head[:4] != b"VST3":
        return {"path": path, "valid": False}
    class_id = head[8:40].decode("ascii", "replace")
    return {"path": path, "valid": True, "version": int.from_bytes(head[4:8], "little"), "class_id": class_id}


def score_preset_name(name: str, keywords: list[str], avoid: list[str] | None = None) -> float:
    n = name.lower()
    s = sum(1.0 for k in keywords if k.lower() in n)
    s -= sum(1.5 for k in (avoid or []) if k.lower() in n)
    return s
