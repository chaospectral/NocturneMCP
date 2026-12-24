"""Mixing and pre-mastering: analysis and plan.

Style-aware: dark/ambient profiles keep wide dynamics and darkness; nothing is pushed to a generic target.
"""
from __future__ import annotations

from .analysis import analyze_signal, load, masking

ROLE_TARGET_REL_LU = {"lead": 0.0, "counter": -4.0, "pad": -6.0, "drone": -8.0, "choir": -6.0, "bass": -3.0, "rhythm": -4.0,
                      "arp": -6.0, "sequence": -4.0, "bells": -8.0}
STYLE_MASTER = {"dark_ambient": (-20.0, -1.0), "ritual_ambient": (-18.0, -1.0), "drone_ambient": (-22.0, -1.0), "dark_space_ambient": (-20.0, -1.0),
                "dungeon_synth": (-16.0, -1.0), "dark_berlin_school": (-15.0, -1.0), "dark_cinematic": (-16.0, -1.0),
                "dark_synthwave": (-12.0, -1.0), "darkwave": (-12.0, -1.0)}
LOW_PRIORITY_IN_BAND = {"sub": ["pad", "drone", "choir"], "bass": ["pad", "choir", "drone"], "low_mid": ["pad", "choir", "drone"],
                        "mid": ["pad", "arp"], "high_mid": ["pad", "arp", "rhythm"], "presence": ["pad", "rhythm"], "air": ["pad"]}


def analyze_stems(stems: dict[str, dict]) -> dict:
    """stems: {name: {"path":..., "role":...}} -> per-stem analysis + pairwise masking for the most relevant pairs."""
    res, sigs = {}, {}
    for name, d in stems.items():
        x, sr = load(d["path"])
        sigs[name] = (x, sr, d.get("role", "other"))
        a = analyze_signal(x, sr, spectral=True)
        res[name] = {"role": d.get("role"), "integrated_lufs": a["integrated_lufs"], "true_peak_dbtp": a["true_peak_dbtp"],
                     "crest_factor_db": a["crest_factor_db"], "band_energy_db": a.get("spectral", {}).get("band_energy_db"),
                     "centroid_hz": a.get("spectral", {}).get("centroid_hz"), "stereo": a["stereo"], "silent": a["silent"]}
    pairs = []
    names = [n for n in sigs if not res[n]["silent"]]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = sigs[names[i]], sigs[names[j]]
            if a[1] != b[1]:
                continue
            m = masking(a[0], b[0], a[1])
            pairs.append({"a": names[i], "b": names[j], **m})
    pairs.sort(key=lambda p: -p["masking_index"])
    return {"stems": res, "masking": pairs[:20]}


def mix_plan(analysis: dict, style: str = "dark_ambient", lead: str | None = None) -> dict:
    stems = analysis["stems"]
    if lead is None:
        lead = next((n for n, s in stems.items() if s.get("role") == "lead"), None)
    ref = stems[lead]["integrated_lufs"] if lead and stems[lead]["integrated_lufs"] > -100 else max(s["integrated_lufs"] for s in stems.values())
    moves = []
    for n, s in stems.items():
        if s["silent"]:
            moves.append({"stem": n, "action": "check", "why": "silent render"})
            continue
        tgt = ref + ROLE_TARGET_REL_LU.get(s.get("role") or "other", -6.0)
        delta = round(tgt - s["integrated_lufs"], 1)
        if abs(delta) >= 1.0:
            moves.append({"stem": n, "action": "gain", "db": max(-18.0, min(12.0, delta)),
                          "why": f"role '{s.get('role')}' target {ROLE_TARGET_REL_LU.get(s.get('role') or 'other', -6)} LU relative to lead"})
    for p in analysis.get("masking", []):
        if p["masking_index"] < .35:
            continue
        band = p["worst_band"]
        ra, rb = stems[p["a"]].get("role"), stems[p["b"]].get("role")
        victim = p["b"] if rb in LOW_PRIORITY_IN_BAND.get(band, []) else p["a"] if ra in LOW_PRIORITY_IN_BAND.get(band, []) else None
        if victim:
            moves.append({"stem": victim, "action": "eq_cut", "band": band, "db": -2.5 if p["masking_index"] < .6 else -4.0,
                          "why": f"masking index {p['masking_index']} with {p['b'] if victim == p['a'] else p['a']} in {band}"})
    for n, s in stems.items():
        st = s.get("stereo") or {}
        if st.get("channels") == 2 and st.get("correlation") is not None and st["correlation"] < -.1:
            moves.append({"stem": n, "action": "check_phase", "why": f"negative L/R correlation {st['correlation']}"})
    return {"style": style, "reference_stem": lead, "moves": moves,
            "principles": ["no automatic normalisation", "keep intentional darkness/noise", "cut the less important role in a masked band"]}
