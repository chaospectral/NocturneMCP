"""Plugin Intelligence: installed-plugin inventory, capability profiles from real scans, semantic parameter
resolution (never invented: only names the plugin reported), preset discovery (.vstpreset files
on disk) and vendor adapters describing *verified-or-not* control surfaces.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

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
                             "programs via .vstpreset, loaded by hand in the plug-in header of Cubase", "multi-out up to 70 channels"],
                 "limits": ["internal zone/layer editing is not exposed as VST parameters",
                            "MediaBay factory content lives in .vstsound containers: load via saved .vstpreset only"],
                 "articulations": "per-program trigger pads/keyswitches: build map by test-note discovery"},
    "Padshop": {"match": r"padshop", "kind": "granular/spectral synth",
                "control": ["Inspect exposed parameters and available presets on the current instance"],
                "limits": ["Presets: MediaBay or .vstpreset files, by hand"]},
    "Falcon": {"match": r"falcon", "kind": "hybrid instrument",
               "control": ["host-automatable params are the Macros / exposed controls of the loaded program",
                           "34 outputs (VST3i)"],
               "limits": ["deep program tree (layers/keygroups/oscillators/modulators) is not reachable from the host",
                          "UVI script/UI only; use Macros for sound design"]},
    "Pigments": {"match": r"pigments", "kind": "wavetable/virtual-analog/granular/sample synth",
                 "control": ["engine, filter, envelope, macro params are exposed as VST3 params (verify per version by scan)"],
                 "limits": ["preset browser content: load via .vstpreset if exported; the Arturia factory bank is not visible from outside"]},
    "Omnisphere": {"match": r"omnisphere", "kind": "multi-layer synth",
                   "control": ["host automation must be mapped inside Omnisphere ('Automation' learn) before params appear meaningful"],
                   "limits": ["patch browsing is internal (STEAM library); .prt_omn patches not loadable by host API",
                              "for recall save a .vstpreset or track preset in Cubase"]},
    "Groove Agent": {"match": r"groove agent", "kind": "drum instrument",
                     "control": ["kit pads via MIDI notes (check the map with test notes)",
                                 "64 outputs"],
                     "limits": ["kit note maps differ per kit: never assume General MIDI"]},
    "EZdrummer 3": {"match": r"ezdrummer", "kind": "drum instrument", "control": ["ezdrummer_scan", "ezdrummer_midi", "ezdrummer_probe", "rhythm via measured palette"], "limits": ["Confirm version, kit and note names. No direct EZX browser access assumed."]},
    "Scaler 3": {"match": r"scaler", "kind": "harmony assistant (MIDI effect/instrument)",
                 "control": ["the scaler_* operations work in its open window (UI Automation, read back and verified)", "MIDI in and out on Cubase tracks"],
                 "limits": ["no documented API: what cannot be read back is reported as MANUAL_ACTION_REQUIRED"]},
}


def describe_plugin(item: dict) -> dict:
    """One entry of Cubase's own plug-in list (name, vendor, sub_categories, uid) with what Nocturne knows about it."""
    sub = item.get("sub_categories") or ""
    d = {"name": item.get("name"), "vendor": item.get("vendor"), "version": item.get("version"), "uid": item.get("uid"), "categories": sub, "instrument": "instrument" in sub.lower()}
    for aname, a in ADAPTERS.items():
        if re.search(a["match"], d["name"] or "", re.I):
            d["adapter"] = aname
    return d


def capability_profile(fx_name: str, scan: dict, vstpresets: list[str] | None = None) -> dict:
    """Build a capability profile from a REAL parameter scan — nothing is assumed."""
    params = scan.get("params", [])
    semantic = resolve_all(params)
    adapter = next((a for a in ADAPTERS.values() if re.search(a["match"], fx_name, re.I)), None)
    return {"plugin": fx_name, "parameter_count": scan.get("count", len(params)), "scanned": len(params),
            "semantic_map": semantic, "unresolved_semantics": [k for k, v in semantic.items() if not v],
            "vstpreset_files": len(vstpresets or []), "adapter": adapter, "verified": {"parameters": bool(params), "vstpresets_on_disk": bool(vstpresets)},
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
