"""Reference Analysis Engine (local files only; no DRM circumvention, no downloading).

Estimates with confidences: tempo (onset-envelope autocorrelation), tonal centre & mode (chroma -> Nocturne
mode detector), section boundaries (novelty on a self-similarity matrix of chroma+MFCC), repetition,
dynamics curve, spectral/spatial profile, density, tension proxy. Polyphonic recognition is uncertain:
every field carries `confidence` and nothing is presented as a certain transcription.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy import signal

from ..theory.core import Note
from .analysis import _dct, _mono, analyze_signal, load, mel_filterbank, stft_mag


def _features(y: np.ndarray, sr: int, hop: int = 2048):
    S, f = stft_mag(y, sr, 4096, hop)
    P = S ** 2
    fb = mel_filterbank(sr, 4096, 40)
    mf = _dct(np.log(fb @ P + 1e-10))[:13]
    # chroma needs fine low-frequency resolution: separate long-window STFT (2.9 Hz bins at 48 kHz)
    Sc, fc = stft_mag(y, sr, 16384, hop)
    n = min(Sc.shape[1], S.shape[1])
    Sc = Sc[:, :n]
    S = S[:, :n]
    mf = mf[:, :n]
    f = fc
    valid = (f > 60) & (f < 1500)
    midi = 69 + 12 * np.log2(f[valid] / 440)
    pcs = np.mod(np.round(midi), 12).astype(int)
    # emphasise fundamentals over overtones (1/f weighting) and use magnitude rather than power so loud bass
    # partials do not dominate; overtone pitch classes (fifths/thirds of the fundamentals) are the main error source
    w = 1.0 / np.maximum(f[valid], 50.0)
    M = Sc[valid] * w[:, None]
    ch = np.zeros((12, Sc.shape[1]))
    for p in range(12):
        ch[p] = M[pcs == p].sum(axis=0)
    ch = ch / (ch.max(axis=0, keepdims=True) + 1e-12)
    return S, mf, ch, hop / sr


def tempo_estimate(y: np.ndarray, sr: int) -> dict:
    hop = 512
    S, _ = stft_mag(y, sr, 2048, hop)
    on = np.sum(np.maximum(0, np.diff(np.log1p(S * 100), axis=1)), axis=0)
    on = on - on.mean()
    if on.size < 64:
        return {"bpm": None, "confidence": 0.0}
    ac = np.correlate(on, on, "full")[on.size - 1:]
    fps = sr / hop
    lags = np.arange(len(ac))
    bpm = 60 * fps / np.maximum(lags, 1)
    m = (bpm >= 40) & (bpm <= 200)
    weights = np.exp(-.5 * (np.log2(bpm[m] / 100) / 1.0) ** 2)  # mild prior around 100 bpm
    sc = ac[m] * weights
    i = int(np.argmax(sc))
    best = float(bpm[m][i])
    conf = float(sc[i] / (np.sum(np.abs(sc)) / max(1, sc.size) * 20 + 1e-9))
    return {"bpm": round(best, 1), "confidence": round(max(0.0, min(1.0, conf)), 2),
            "alternatives": [round(best / 2, 1), round(best * 2, 1)], "note": "half/double-time ambiguity is common in ambient material"}


def key_estimate(chroma_mean: np.ndarray, bass_pc: int | None = None) -> dict:
    """Chroma -> mode hypotheses. Audio has no phrase information, so the only 'final' evidence given to the detector
    is the strongest bass pitch class (sequence order is built so it comes last); no other tonic evidence is invented."""
    from ..theory.analysis import detect_modes
    items = [(p, float(w)) for p, w in enumerate(chroma_mean) if w > .05]
    items.sort(key=lambda x: (x[0] == bass_pc, x[1]))
    notes = []
    t = 0.0
    for p, w in items:
        d = w * 4 + 1e-3
        notes.append(Note(48 + p if p == bass_pc else 60 + p, t, d, 80))
        t += d
    hyps = detect_modes(notes, top=5)
    return {"hypotheses": [h.as_dict() for h in hyps], "bass_pitch_class": bass_pc,
            "method": "fundamental-weighted chroma + strongest bass pitch class -> Nocturne mode detector (no metric/phrase info)",
            "reliability": "confidence is RELATIVE between hypotheses; overtone-rich synths shift chroma toward fifths of the real notes — treat as a hint"}


def structure(mf: np.ndarray, ch: np.ndarray, frame_s: float, min_section_s: float = 12.0) -> dict:
    X = np.vstack([(mf - mf.mean(axis=1, keepdims=True)) / (mf.std(axis=1, keepdims=True) + 1e-9), ch * 2])
    # smooth over ~2 s
    k = max(1, int(2 / frame_s))
    X = signal.convolve2d(X, np.ones((1, k)) / k, mode="same")
    Xn = X / (np.linalg.norm(X, axis=0, keepdims=True) + 1e-9)
    SSM = Xn.T @ Xn
    n = SSM.shape[0]
    L = max(4, int(8 / frame_s))
    g = np.outer(signal.windows.gaussian(2 * L, L / 2), signal.windows.gaussian(2 * L, L / 2))
    ck = g * np.block([[np.ones((L, L)), -np.ones((L, L))], [-np.ones((L, L)), np.ones((L, L))]])
    nov = np.zeros(n)
    for i in range(L, n - L):
        nov[i] = np.sum(SSM[i - L:i + L, i - L:i + L] * ck)
    nov = np.maximum(nov, 0)
    if nov.max() > 0:
        nov /= nov.max()
    peaks, props = signal.find_peaks(nov, height=.25, distance=max(1, int(min_section_s / frame_s)))
    bounds = [0.0] + [round(float(p * frame_s), 2) for p in peaks] + [round(n * frame_s, 2)]
    secs = []
    letters = []
    feats = []
    for a, b in zip(bounds, bounds[1:]):
        ia, ib = int(a / frame_s), max(int(a / frame_s) + 1, int(b / frame_s))
        v = Xn[:, ia:ib].mean(axis=1)
        v /= np.linalg.norm(v) + 1e-9
        lab = None
        for j, fv in enumerate(feats):
            if float(v @ fv) > .92:
                lab = letters[j]
                break
        if lab is None:
            lab = chr(ord("A") + len(set(letters)))
        feats.append(v)
        letters.append(lab)
        secs.append({"start_s": a, "end_s": b, "label": lab})
    conf = float(np.mean(props["peak_heights"])) if len(peaks) else 0.0
    return {"sections": secs, "form": "".join(letters), "boundary_confidence": round(conf, 2),
            "repetition": round(1 - len(set(letters)) / max(1, len(letters)), 2)}


def analyze_reference(path: str | Path, max_seconds: float = 600) -> dict:
    x, sr = load(path)
    x = x[: int(max_seconds * sr)]
    y = _mono(x)
    base = analyze_signal(x, sr, spectral=True)
    S, mf, ch, frame_s = _features(y, sr)
    tempo = tempo_estimate(y, sr)
    Sb, fb = stft_mag(y, sr, 32768, 16384)
    vb = (fb > 30) & (fb < 220)
    bass = np.zeros(12)
    for fr, e in zip(fb[vb], (Sb[vb] ** 2).sum(axis=1)):
        bass[int(round(69 + 12 * math.log2(fr / 440))) % 12] += e
    key = key_estimate(ch.mean(axis=1), int(np.argmax(bass)) if bass.max() > 0 else None)
    st = structure(mf, ch, frame_s)
    # dynamics curve (short-term loudness proxy every 2 s)
    n = int(2 * sr)
    curve = [round(20 * math.log10(float(np.sqrt(np.mean(y[i:i + n] ** 2))) + 1e-9), 1) for i in range(0, max(1, y.size - n), n)]
    # tension proxy: chroma entropy (spread of pitch classes) & roughness from spectral flatness
    p = ch.mean(axis=1) / (ch.mean(axis=1).sum() + 1e-12)
    entropy = float(-(p * np.log2(p + 1e-12)).sum() / math.log2(12))
    for s in st["sections"]:
        a, b = int(s["start_s"] * sr), int(s["end_s"] * sr)
        seg = y[a:b]
        s["rms_db"] = round(20 * math.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-9), 1) if seg.size else None
    return {"source": str(path), "duration_s": base["duration_s"], "tempo": tempo, "key_mode": key, "structure": st,
            "loudness": {k: base[k] for k in ("integrated_lufs", "lra_lu", "true_peak_dbtp", "crest_factor_db")},
            "spectral": base.get("spectral"), "stereo": base["stereo"], "hpss": base.get("hpss"),
            "dynamics_curve_db_2s": curve[:300], "pitch_class_entropy": round(entropy, 3),
            "estimated_tension": round(min(1.0, .6 * entropy + .4 * (base.get("spectral", {}).get("flatness", 0) * 4)), 2),
            "confidence_note": "tempo/key/sections are estimates; polyphonic chord & instrument recognition is not attempted as fact"}


def style_profile_from_reference(analyses: list[dict]) -> dict:
    """ReferenceStyleProfile: principles abstracted from one or more analyses (no notes copied)."""
    tempos = [a["tempo"]["bpm"] for a in analyses if a["tempo"].get("bpm")]
    modes = {}
    for a in analyses:
        for h in a["key_mode"]["hypotheses"][:2]:
            modes[h["mode"]] = modes.get(h["mode"], 0) + h["confidence"]
    cent = [a["spectral"]["centroid_hz"] for a in analyses if a.get("spectral")]
    forms = [a["structure"]["form"] for a in analyses]
    secs = [len(a["structure"]["sections"]) for a in analyses]
    width = [a["stereo"].get("side_to_mid_db") for a in analyses if a["stereo"].get("channels") == 2]
    width = [w for w in width if w is not None]
    lra = [a["loudness"]["lra_lu"] for a in analyses]
    perc = [a["hpss"]["percussive_ratio"] for a in analyses if a.get("hpss") and a["hpss"].get("percussive_ratio") is not None]
    mean = lambda v: round(sum(v) / len(v), 2) if v else None
    return {
        "harmonic_language": {"preferred_modes": sorted(modes, key=modes.get, reverse=True)[:4], "tension": mean([a["estimated_tension"] for a in analyses]),
                              "pitch_class_entropy": mean([a["pitch_class_entropy"] for a in analyses])},
        "melodic_language": {"note": "derive from MIDI references when available; audio-only references give no reliable melody"},
        "bass_principles": {"low_band_db": mean([a["spectral"]["band_energy_db"]["bass"] for a in analyses if a.get("spectral")])},
        "rhythmic_language": {"tempo_bpm": mean(tempos), "percussive_ratio": mean(perc)},
        "timbral_profile": {"centroid_hz": mean(cent), "flatness": mean([a["spectral"]["flatness"] for a in analyses if a.get("spectral")])},
        "spatial_profile": {"side_to_mid_db": mean(width)},
        "structural_profile": {"forms": forms, "mean_sections": mean(secs)},
        "dynamics": {"lra_lu": mean(lra)},
        "transition_character": "gradual" if mean([a["structure"]["boundary_confidence"] for a in analyses]) or 0 < .5 else "marked",
        "development_principles": "inferred from section repetition and dynamics curves; treat as guidance, not a template",
        "suggested_nocturne_style_blend": _suggest_blend(mean(tempos), mean(perc), mean(cent)),
    }


def _suggest_blend(tempo, perc, cent) -> dict:
    tempo, perc, cent = tempo or 70, perc or .1, cent or 800
    if perc < .15 and tempo < 85:
        return {"dark_ambient": .6, "dark_space_ambient": .4} if cent > 900 else {"dark_ambient": .6, "drone_ambient": .4}
    if tempo > 95 and perc > .25:
        return {"dark_synthwave": .6, "darkwave": .4}
    if tempo > 80:
        return {"dark_berlin_school": .7, "dark_ambient": .3}
    return {"ritual_ambient": .5, "dark_ambient": .5}
