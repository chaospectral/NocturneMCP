"""The sound of an album as numbers: every finished piece is measured once (the mix, and what every role does in it), the pieces together give a target with a range, and a new mix is compared with it.

Kept in files of the user, config/sound_profiles/<profile>/<sub-profile>.json: a profile is the artist or the series, a sub-profile one album. No audio and no notes are stored, only measurements, facts and the rules
the user has given. Everything is measured in one pass over the file, block by block, so that stems of 18 minutes need no memory worth mentioning."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Iterable, Optional, Sequence

import numpy as np
import soundfile as sf
from scipy import signal
from scipy.fft import rfft

from .mixdown import _k_curve, _loudness
from .stems import _db

THIRDS = [25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000]
OCTAVES = [31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]
WIDTH = [(20, 120), (120, 500), (500, 2000), (2000, 8000)]
REGIONS = [("sub", 25, 50), ("lows", 63, 125), ("low mids", 160, 400), ("mids", 500, 1250), ("high mids", 1600, 4000), ("highs", 5000, 10000), ("air", 12500, 16000)]
LOUD = 90.0        # seconds of the loudest passage that are looked at separately
ROOM = 1.5         # dB beside the range of the pieces that still count as the same sound
NUMBERS = {"lufs": 1.0, "lra": 1.5, "true_peak_db": 1.0, "peak_to_loudness_db": 1.5, "crest_db": 1.5}
GUIDE = ("wanted", "avoid", "harmony", "form", "instruments", "mix")


def scan(paths: Sequence[str | Path]) -> dict:
    """One file, or several that are added up (the tracks of one role)."""
    files = [sf.SoundFile(str(p)) for p in paths]
    try:
        sr = files[0].samplerate
        if any(f.samplerate != sr for f in files):
            raise ValueError("the files have different sample rates")
        n = 2 ** round(np.log2(sr * .68))
        total = max(f.frames for f in files)
        k = total // n
        if k < 4:
            raise ValueError("the file is too short: a few seconds at least")
        fr, win, weight = np.fft.rfftfreq(n, 1 / sr), np.hanning(n).astype(np.float32), _k_curve(n, sr)
        edge = lambda cs, w: [np.flatnonzero((fr >= c / 2 ** w) & (fr < c * 2 ** w)) for c in cs]  # noqa: E731
        third = edge(THIRDS, 1 / 6)
        wide = [(fr >= a) & (fr < b) for a, b in WIDTH]
        bands, ms, heard, power, peak, tp = np.zeros((k, len(THIRDS))), np.zeros((k, len(WIDTH), 2)), np.zeros(k), np.zeros(k), np.zeros(k), 0.0
        for i in range(0, k, 64):
            z = min(k, i + 64)
            x = np.zeros(((z - i) * n, 2), np.float32)
            for f in files:
                y = f.read((z - i) * n, dtype="float32", always_2d=True)
                x[:len(y)] += y if y.shape[1] == 2 else np.repeat(y[:, :1], 2, 1)
            if float(np.abs(x).max()) > 1e-5:
                tp = max(tp, float(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max()))
            q = x.reshape(z - i, n, 2)
            power[i:z], peak[i:z] = (q ** 2).mean((1, 2)), np.abs(q).max((1, 2))
            left, right = (rfft(q[:, :, c] * win, axis=1) for c in (0, 1))
            e = np.abs(left) ** 2 + np.abs(right) ** 2
            heard[i:z] = e @ weight
            for j, m in enumerate(third):
                if m.size:
                    bands[i:z, j] = e[:, m].sum(1)
            mid, side = np.abs(left + right) ** 2, np.abs(left - right) ** 2
            for j, m in enumerate(wide):
                ms[i:z, j] = np.stack([mid[:, m].sum(1), side[:, m].sum(1)], 1)
    finally:
        for f in files:
            f.close()
    return {"sr": sr, "step": n / sr, "duration": total / sr, "bands": bands, "ms": ms, "heard": heard / (n * n * .375 / 2), "power": power, "peak": peak, "true_peak": tp}


def _shape(bands: np.ndarray) -> list[float]:
    v = bands.sum(0)
    return [round(max(-90.0, float(x)), 1) for x in _db(v / max(v.sum(), 1e-30))]


def mix_numbers(s: dict) -> dict:
    """What a listener hears of a finished piece, without its notes."""
    lufs, lra = _loudness(s["heard"])
    if lufs <= -199:
        raise ValueError("the mix is silent")
    step, k = s["step"], len(s["heard"])
    level = _db(s["power"])
    alive = level > level.max() - 25
    w = min(k, max(1, round(LOUD / step)))
    at = int(np.convolve(s["heard"], np.ones(w) / w, "valid").argmax())
    short = np.convolve(s["heard"], np.ones(4) / 4, "valid")
    parts = np.array_split(s["heard"], 10)
    tp = float(_db(s["true_peak"] ** 2))
    above, heard = np.flatnonzero(-.691 + _db(s["heard"]) > lufs - 6), np.flatnonzero(level > -60)
    return {"duration_s": round(s["duration"], 1), "lufs": lufs, "lra": lra, "short_term_max_lufs": round(float(-.691 + _db(short.max())), 1), "true_peak_db": round(tp, 1),
            "peak_to_loudness_db": round(tp - lufs, 1), "crest_db": round(float(np.median((_db(s["peak"] ** 2) - level)[alive])), 1), "spectrum_db": _shape(s["bands"]), "loud_spectrum_db": _shape(s["bands"][at:at + w]),
            "side_to_mid_db": {f"{a}-{b}": round(float(_db(s["ms"][:, j, 1].sum() / max(s["ms"][:, j, 0].sum(), 1e-30))), 1) for j, (a, b) in enumerate(WIDTH)},
            "course_db": [round(float(max(-60.0, -.691 + _db(p.mean()) - lufs)), 1) for p in parts], "loudest_at": round((at + w / 2) * step / s["duration"], 2),
            "fade_out_s": round(float((heard[-1] - above[-1]) * step), 1) if heard.size and above.size else 0.0}


def together(parts: Sequence[dict]) -> np.ndarray:
    """What all roles are heard as, side by side. Not the Stereo Out: its gain and its limiter differ from piece to piece, and the roles lie before them."""
    out = np.zeros(max(len(p["heard"]) for p in parts))
    for p in parts:
        out[:len(p["heard"])] += p["heard"]
    return out


def role_numbers(s: dict, all_heard: np.ndarray, tracks: Iterable[str]) -> Optional[dict]:
    """How loud a role is against all roles together while it sounds, how often it sounds, and its colour. None: silent."""
    k = min(len(s["heard"]), len(all_heard))
    h, m = s["heard"][:k], all_heard[:k]
    if h.max() < 1e-9:
        return None
    on = h > h.max() * .01
    oct_ = np.zeros(len(OCTAVES))
    for j, c in enumerate(THIRDS):
        oct_[int(np.argmin(np.abs(np.log2(np.array(OCTAVES) / c))))] += s["bands"][on[:len(s["bands"])].nonzero()[0], j].sum()
    return {"tracks": list(tracks), "against_all_db": round(float(_db(h[on].mean() / max(m[on].mean(), 1e-30))), 1), "sounds_%": round(100 * float(on.mean())),
            "octaves_db": [round(max(-90.0, float(x)), 1) for x in _db(oct_ / max(oct_.sum(), 1e-30))],
            "side_to_mid_db": round(float(_db(s["ms"][:, 1:, 1].sum() / max(s["ms"][:, 1:, 0].sum(), 1e-30))), 1)}


# ------------------------------------------------------------------ the pieces together
def _range(v: Sequence[float]) -> dict:
    return {"middle": round(float(np.mean(v)), 1), "from": round(float(min(v)), 1), "to": round(float(max(v)), 1)}


def target(pieces: Sequence[dict]) -> dict:
    """The range that the finished pieces span, and its middle."""
    if not pieces:
        raise ValueError("the profile holds no measured piece yet: sound_profile_add_piece")
    mixes = [p["mix"] for p in pieces]
    out = {"pieces": [p["title"] for p in pieces], "duration_s": _range([m["duration_s"] for m in mixes]), **{k: _range([m[k] for m in mixes]) for k in NUMBERS},
           "side_to_mid_db": {k: _range([m["side_to_mid_db"][k] for m in mixes]) for k in mixes[0]["side_to_mid_db"]}, "loudest_at": _range([m["loudest_at"] for m in mixes]),
           "fade_out_s": _range([m["fade_out_s"] for m in mixes]), "course_db": [round(float(np.mean(c)), 1) for c in zip(*(m["course_db"] for m in mixes))], "hz": THIRDS}
    for k in ("spectrum_db", "loud_spectrum_db"):
        a = np.array([m[k] for m in mixes])
        out[k] = {"middle": a.mean(0).round(1).tolist(), "from": a.min(0).round(1).tolist(), "to": a.max(0).round(1).tolist()}
    roles: dict[str, list[dict]] = {}
    for p in pieces:
        for r, v in (p.get("roles") or {}).items():
            roles.setdefault(r, []).append(v)
    out["octaves_hz"] = OCTAVES
    out["roles"] = {r: {"pieces": len(v), "against_all_db": _range([x["against_all_db"] for x in v]), "sounds_%": _range([x["sounds_%"] for x in v]), "side_to_mid_db": _range([x["side_to_mid_db"] for x in v]),
                        "octaves_db": np.mean([x["octaves_db"] for x in v], 0).round(1).tolist()} for r, v in roles.items()}
    facts = [p.get("facts") or {} for p in pieces]
    blend: dict[str, float] = {}
    for f in facts:
        for s, w in (f.get("style_blend") or {}).items():
            blend[s] = blend.get(s, 0) + float(w)
    if blend:
        out["style_blend"] = {s: round(w / sum(blend.values()), 2) for s, w in sorted(blend.items(), key=lambda q: -q[1])}
    if tempos := [t for f in facts for t in ([f["tempo"]] if isinstance(f.get("tempo"), (int, float)) else f.get("tempo") or [])]:
        out["tempo"] = [min(tempos), max(tempos)]
    if keys := [k for f in facts for k in ([f["keys"]] if isinstance(f.get("keys"), str) else f.get("keys") or [])]:
        out["keys_used"] = list(dict.fromkeys(keys))
    return out


def _off(v: float, r: dict, room: float) -> float:
    """By how much v lies outside the range and its room; 0 = inside."""
    return round(v - (r["to"] + room), 1) if v > r["to"] + room else round(v - (r["from"] - room), 1) if v < r["from"] - room else 0.0


def compare(mix: dict, t: dict, roles: Optional[dict] = None) -> dict:
    """A mix against the target: what lies outside the range, and the smallest step that brings it back. The middle is no order: inside the range nothing is proposed."""
    off = {k: d for k, room in NUMBERS.items() if (d := _off(mix[k], t[k], room))}
    steps, shape = [], []
    if d := off.get("lufs"):
        steps.append({"what": "level of the whole mix", "by_db": -d, "how": "gain before the limiter" if d > 0 else "gain, with an eye on the true peak"})
    if off.get("true_peak_db", 0) > 0 and "lufs" not in off:
        steps.append({"what": "true peak", "by_db": -off["true_peak_db"], "how": "all faders alike, or tame the single peaks"})
    if off.get("peak_to_loudness_db", 0) < 0 or off.get("crest_db", 0) < 0:
        steps.append({"what": "dynamics", "how": "flatter than the album: less limiter, less compression in the groups"})
    hz = np.array(THIRDS)
    for name, a, b in REGIONS:
        m = (hz >= a) & (hz <= b)
        row = {"region": name, "hz": f"{a:g}-{b:g}"}
        for key, label in (("spectrum_db", "whole"), ("loud_spectrum_db", "loudest")):
            p = lambda v: float(_db((10 ** (np.array(v)[m] / 10)).sum()))  # noqa: E731
            row[label] = _off(p(mix[key]), {"from": p(t[key]["from"]), "to": p(t[key]["to"])}, ROOM)
        if row["whole"] or row["loudest"]:
            shape.append(row)
            if row["whole"] * row["loudest"] > 0:
                d = min(row["whole"], row["loudest"], key=abs)
                steps.append({"what": f"{name} ({row['hz']} Hz)", "by_db": -round(float(np.clip(d, -3, 3)), 1), "how": "broad and gentle; first on the track that carries this region, then on the mix" + ("; the rest in a second round" if abs(d) > 3 else "")})
    width = {k: d for k, v in mix["side_to_mid_db"].items() if (d := _off(v, t["side_to_mid_db"][k], ROOM))}
    out = {"inside": not (off or shape or width), "numbers_outside": {k: {"is": mix[k], "album": t[k], "outside_by": d} for k, d in off.items()}, "tone_outside_db": shape, "width_outside_db": width, "steps": steps,
           "note": "ranges of the finished pieces plus a little room; places to listen to, not orders. A piece may differ on purpose"}
    if roles:
        out["roles_outside"] = {r: {"is": v["against_all_db"], "album": t["roles"][r]["against_all_db"], "outside_by": d} for r, v in roles.items() if r in t["roles"] and (d := _off(v["against_all_db"], t["roles"][r]["against_all_db"], 2.0))}
    return out


# ------------------------------------------------------------------ the files
def slug(name: str) -> str:
    s = re.sub(r"[^\w-]+", "_", name.strip().casefold()).strip("_")
    if not s:
        raise ValueError("give the profile a name")
    return s


class Shelf:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _file(self, profile: str, sub: str) -> Path:
        return self.root / slug(profile) / f"{slug(sub)}.json"

    def names(self) -> dict[str, list[dict]]:
        out: dict[str, list[dict]] = {}
        for f in sorted(self.root.glob("*/*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            out.setdefault(d["profile"], []).append(d)
        return out

    def read(self, profile: str, sub: Optional[str] = None) -> list[dict]:
        """One sub-profile, or all of the profile."""
        hits = [d for n, ds in self.names().items() if slug(n) == slug(profile) for d in ds if sub is None or slug(d["subprofile"]) == slug(sub)]
        if not hits:
            raise KeyError(f"no sound profile '{profile}{'/' + sub if sub else ''}'. Known: { {n: [d['subprofile'] for d in ds] for n, ds in self.names().items()} }")
        return hits

    def open(self, profile: str, sub: str) -> dict:
        try:
            return self.read(profile, sub)[0]
        except KeyError:
            return {"profile": profile.strip(), "subprofile": sub.strip(), "about": "", "pieces": [], "guide": {}}

    def write(self, d: dict) -> Path:
        f = self._file(d["profile"], d["subprofile"])
        f.parent.mkdir(parents=True, exist_ok=True)
        d["updated"] = time.strftime("%Y-%m-%d")
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(f)
        return f
