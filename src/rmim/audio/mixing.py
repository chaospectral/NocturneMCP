"""Mixing & pre-mastering analysis/planning and an offline master preview (gain + true-peak limiter).

Style-aware: dark/ambient profiles keep wide dynamics and darkness; nothing is pushed to a generic target.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .analysis import analyze_signal, load, masking, true_peak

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


def master_preview(path: str | Path, out_path: str | Path, style: str = "dark_ambient", target_lufs: float | None = None,
                   ceiling_dbtp: float | None = None, max_gain_db: float = 12.0) -> dict:
    tgt, ceil = STYLE_MASTER.get(style, (-16.0, -1.0))
    tgt = target_lufs if target_lufs is not None else tgt
    ceil = ceiling_dbtp if ceiling_dbtp is not None else ceil
    x, sr = load(path)
    before = analyze_signal(x, sr, spectral=False)
    gain_db = max(-24.0, min(max_gain_db, tgt - before["integrated_lufs"])) if before["integrated_lufs"] > -100 else 0.0
    y = x * 10 ** (gain_db / 20)
    y = _limit(y, sr, ceil)
    after = analyze_signal(y, sr, spectral=False)
    import soundfile as sf
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_path), y, sr, subtype="FLOAT")
    gr = round(after["integrated_lufs"] - (before["integrated_lufs"] + gain_db), 2)
    return {"preview": str(out_path), "style": style, "target_lufs": tgt, "ceiling_dbtp": ceil, "gain_db": round(gain_db, 2),
            "limiter_loudness_change_db": gr, "before": {k: before[k] for k in ("integrated_lufs", "true_peak_dbtp", "lra_lu", "crest_factor_db")},
            "after": {k: after[k] for k in ("integrated_lufs", "true_peak_dbtp", "lra_lu", "crest_factor_db")},
            "warning": "limiter reduced loudness by >2 dB: target too hot for this material" if gr < -2 else None,
            "note": "Preview only. Final mastering is intended in Cubase."}


def _limit(x: np.ndarray, sr: int, ceiling_dbtp: float, lookahead_ms: float = 5.0, release_ms: float = 120.0) -> np.ndarray:
    """Look-ahead peak limiter on the 4x-oversampled peak envelope (true-peak aware)."""
    from scipy import signal
    c = 10 ** (ceiling_dbtp / 20) * .995
    up = signal.resample_poly(x, 4, 1, axis=0)
    pk = np.max(np.abs(up), axis=1).reshape(-1, 4).max(axis=1) if up.shape[0] >= 4 * x.shape[0] else np.max(np.abs(x), axis=1)
    pk = pk[: x.shape[0]]
    need = np.minimum(1.0, c / np.maximum(pk, 1e-12))
    la = max(1, int(lookahead_ms * sr / 1000))
    # minimum over look-ahead window
    from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(need, size=2 * la + 1, mode="nearest")
    # smooth release
    B = 32  # block processing keeps the per-sample Python loop out (lookahead > block length keeps it safe)
    nb = math.ceil(g.size / B)
    gb = np.pad(g, (0, nb * B - g.size), constant_values=1.0).reshape(nb, B).min(axis=1)
    rel = math.exp(-B / (release_ms * sr / 1000))
    ob = np.empty_like(gb)
    cur = 1.0
    for i, v in enumerate(gb):
        cur = v if v < cur else v + (cur - v) * rel
        ob[i] = cur
    out = np.minimum(np.repeat(ob, B)[: g.size], g)
    return x * out[:, None]
