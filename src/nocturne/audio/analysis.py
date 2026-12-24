"""Audio Intelligence: measurements on real rendered audio (never on track names / parameters).

Methods & units (also reported in every result under "method"):
  * Loudness: ITU-R BS.1770-4 K-weighting, 400 ms blocks / 75 % overlap, absolute gate -70 LUFS,
    relative gate -10 LU (integrated); short-term = 3 s window; LRA per EBU Tech 3342 (10..95 pct).
  * True peak: 4x polyphase oversampling (dBTP).
  * Spectral features: Hann STFT (2048 / hop 512); centroid & roll-off (85 %) in Hz, flatness (0..1),
    flux (mean positive L2 change); MFCC: 40 mel bands -> DCT-II (13 coeffs); chroma: 12 pitch classes.
  * HPSS: median filtering on the magnitude spectrogram (17-frame / 17-bin kernels).
  * Envelope: 10 ms RMS frames; attack = 10 %->90 % of first-event peak; release = time to fall 40 dB after
    the event end (or after peak when no end is given).
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Sequence

import numpy as np
from scipy import signal

BANDS = [("sub", 20, 60), ("bass", 60, 250), ("low_mid", 250, 500), ("mid", 500, 2000), ("high_mid", 2000, 4000),
         ("presence", 4000, 8000), ("air", 8000, 20000)]


def load(path: str | Path) -> tuple[np.ndarray, int]:
    import soundfile as sf
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    return x, sr  # shape (n, ch)


def db(x: float, floor: float = -150.0) -> float:
    return floor if x <= 0 else max(floor, 20 * math.log10(x))


# ------------------------------------------------------------------------------ loudness
def _k_weight(x: np.ndarray, sr: int) -> np.ndarray:
    # BS.1770 pre-filter (high shelf) + RLB high-pass, coefficients derived for arbitrary sr
    f0, G, Q = 1681.974450955533, 3.999843853973347, .7071752369554196
    K = math.tan(math.pi * f0 / sr)
    Vh = 10 ** (G / 20)
    Vb = Vh ** .4996667741545416
    a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    f0, Q = 38.13547087602444, .5003270373238773
    K = math.tan(math.pi * f0 / sr)
    a2 = [1, 2 * (K * K - 1) / (1 + K / Q + K * K), (1 - K / Q + K * K) / (1 + K / Q + K * K)]
    b2 = [1, -2, 1]
    y = signal.lfilter(b1, a1, x, axis=0)
    return signal.lfilter(b2, a2, y, axis=0)


def loudness(x: np.ndarray, sr: int) -> dict:
    if x.shape[0] < int(.4 * sr):
        pad = np.zeros((int(.4 * sr) - x.shape[0], x.shape[1]))
        x = np.vstack([x, pad])
    y = _k_weight(x, sr)
    w = [1.0, 1.0, 1.0, 1.41, 1.41][: y.shape[1]]

    def blocks(win_s, hop_s):
        n, h = int(win_s * sr), int(hop_s * sr)
        out = []
        for s in range(0, max(1, y.shape[0] - n + 1), h):
            seg = y[s:s + n]
            z = sum(w[c] * float(np.mean(seg[:, c] ** 2)) for c in range(y.shape[1]))
            out.append(z)
        return np.array(out)

    z = blocks(.4, .1)
    lk = np.where(z > 0, -0.691 + 10 * np.log10(np.maximum(z, 1e-30)), -200)
    g1 = z[lk > -70]
    if g1.size == 0:
        integrated = -200.0
    else:
        rel = -0.691 + 10 * math.log10(float(np.mean(g1))) - 10
        g2 = z[(lk > -70) & (lk > rel)]
        integrated = -0.691 + 10 * math.log10(float(np.mean(g2))) if g2.size else -200.0
    st = blocks(3.0, 1.0) if y.shape[0] >= 3 * sr else blocks(y.shape[0] / sr, 1.0)
    stl = np.where(st > 0, -0.691 + 10 * np.log10(np.maximum(st, 1e-30)), -200)
    stg = stl[stl > -70]
    lra = 0.0
    if stg.size > 2:
        rel = -0.691 + 10 * math.log10(float(np.mean(st[stl > -70]))) - 20
        s2 = np.sort(stl[(stl > -70) & (stl > rel)])
        if s2.size > 2:
            lra = float(np.percentile(s2, 95) - np.percentile(s2, 10))
    return {"integrated_lufs": round(integrated, 2), "short_term_max_lufs": round(float(stl.max()), 2) if stl.size else -200,
            "momentary_max_lufs": round(float(lk.max()), 2) if lk.size else -200, "lra_lu": round(lra, 2)}


def true_peak(x: np.ndarray) -> float:
    up = signal.resample_poly(x, 4, 1, axis=0)
    return db(float(np.max(np.abs(up))))


# ------------------------------------------------------------------------------ spectra
def _mono(x: np.ndarray) -> np.ndarray:
    if x.ndim < 2:
        return x
    m = x.mean(axis=1)
    e = (x ** 2).sum(axis=0)
    return x[:, int(e.argmax())] if (m ** 2).sum() < 1e-6 * e.sum() else m  # left and right in opposite phase: the sum would be silent


def stft_mag(y: np.ndarray, sr: int, n_fft: int = 2048, hop: int = 512) -> tuple[np.ndarray, np.ndarray]:
    if y.size < n_fft:
        y = np.pad(y, (0, n_fft - y.size))
    f, t, Z = signal.stft(y, sr, window="hann", nperseg=n_fft, noverlap=n_fft - hop, boundary=None, padded=False)
    return np.abs(Z), f


def mel_filterbank(sr: int, n_fft: int, n_mels: int = 40, fmin: float = 30, fmax: float | None = None) -> np.ndarray:
    fmax = fmax or sr / 2
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    imel = lambda m: 700 * (10 ** (m / 2595) - 1)
    pts = imel(np.linspace(mel(fmin), mel(fmax), n_mels + 2))
    bins = np.floor((n_fft + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1))
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        for k in range(l, c):
            fb[m - 1, k] = (k - l) / max(1, c - l)
        for k in range(c, r):
            fb[m - 1, k] = (r - k) / max(1, r - c)
    return fb


def spectral_features(x: np.ndarray, sr: int) -> dict:
    y = _mono(x)
    S, f = stft_mag(y, sr)
    P = S ** 2
    tot = P.sum(axis=0) + 1e-20
    centroid = (f[:, None] * P).sum(axis=0) / tot
    cum = np.cumsum(P, axis=0)
    roll = f[np.argmax(cum >= .85 * cum[-1:], axis=0)]
    flat = np.exp(np.mean(np.log(S + 1e-12), axis=0)) / (np.mean(S, axis=0) + 1e-12)
    flux = np.sqrt(np.sum(np.maximum(0, np.diff(S, axis=1)) ** 2, axis=0)) if S.shape[1] > 1 else np.zeros(1)
    active = tot > tot.max() * 1e-4
    w = tot[active] if active.any() else tot
    sel = lambda v: float(np.average(v[active] if active.any() else v, weights=w))
    bands = {}
    spec = P.sum(axis=1)
    total_e = spec.sum() + 1e-20
    for name, lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        bands[name] = round(10 * math.log10((spec[m].sum() + 1e-20) / total_e), 2)
    fb = mel_filterbank(sr, 2048)
    melspec = np.log(fb @ P + 1e-10)
    mfcc = _dct(melspec)[:13].mean(axis=1)
    chroma = _chroma(S, f)
    # main band: frequency range containing 10..90 % of energy
    cs = np.cumsum(spec) / total_e
    lo_hz = float(f[np.searchsorted(cs, .1)])
    hi_hz = float(f[min(len(f) - 1, np.searchsorted(cs, .9))])
    return {"centroid_hz": round(sel(centroid), 1), "rolloff85_hz": round(sel(roll), 1), "flatness": round(sel(flat), 4),
            "flux": round(float(np.mean(flux)), 5), "band_energy_db": bands, "band_low_hz": round(lo_hz, 1), "band_high_hz": round(hi_hz, 1),
            "mfcc": [round(float(v), 3) for v in mfcc], "chroma": [round(float(v), 3) for v in chroma]}


def _dct(m: np.ndarray) -> np.ndarray:
    n = m.shape[0]
    k = np.arange(n)
    basis = np.cos(np.pi / n * (k[:, None] + .5) * k[None, :]).T
    return basis @ m


def _chroma(S: np.ndarray, f: np.ndarray) -> np.ndarray:
    c = np.zeros(12)
    valid = (f > 50) & (f < 5000)
    midi = 69 + 12 * np.log2(f[valid] / 440.0)
    pcs = np.mod(np.round(midi), 12).astype(int)
    e = (S[valid] ** 2).sum(axis=1)
    for p, v in zip(pcs, e):
        c[p] += v
    return c / (c.max() + 1e-20)


def hpss_ratio(x: np.ndarray, sr: int) -> dict:
    y = _mono(x)
    S, _ = stft_mag(y, sr)
    if S.shape[1] < 17:
        return {"harmonic_ratio": None, "percussive_ratio": None}
    H = signal.medfilt2d(S, (1, 17))
    Pm = signal.medfilt2d(S, (17, 1))
    mh = H ** 2 / (H ** 2 + Pm ** 2 + 1e-20)
    eh, ep = float((S ** 2 * mh).sum()), float((S ** 2 * (1 - mh)).sum())
    return {"harmonic_ratio": round(eh / (eh + ep + 1e-20), 3), "percussive_ratio": round(ep / (eh + ep + 1e-20), 3)}


def onsets(x: np.ndarray, sr: int, hop: int = 512) -> list[float]:
    y = _mono(x)
    S, _ = stft_mag(y, sr, 2048, hop)
    if S.shape[1] < 3:
        return []
    fl = np.sum(np.maximum(0, np.diff(np.log1p(S * 100), axis=1)), axis=0)
    fl = (fl - fl.mean()) / (fl.std() + 1e-9)
    peaks, _ = signal.find_peaks(fl, height=1.5, distance=max(1, int(.05 * sr / hop)))
    return [round(float((p + 1) * hop / sr), 4) for p in peaks]


def envelope(x: np.ndarray, sr: int, frame_s: float = .01) -> tuple[np.ndarray, float]:
    y = _mono(x)
    n = max(1, int(frame_s * sr))
    k = y.size // n
    if k == 0:
        return np.array([float(np.sqrt(np.mean(y ** 2)))]), frame_s
    e = np.sqrt(np.mean(y[: k * n].reshape(k, n) ** 2, axis=1))
    return e, frame_s


def adsr(x: np.ndarray, sr: int, note_on_s: float = 0.0, note_off_s: float | None = None) -> dict:
    e, fs = envelope(x, sr)
    i0 = int(note_on_s / fs)
    seg = e[i0:]
    if seg.size == 0 or seg.max() <= 1e-9:
        return {"attack_s": None, "decay_s": None, "sustain_db": None, "release_s": None, "silent": True}
    end_i = int(note_off_s / fs) - i0 if note_off_s is not None else seg.size
    end_i = max(1, min(seg.size, end_i))
    held = seg[:end_i]
    pk_i = int(np.argmax(held))
    pk = float(held[pk_i])
    a10 = int(np.argmax(held >= .1 * pk))
    a90 = int(np.argmax(held >= .9 * pk))
    attack = max(0.0, (a90 - a10) * fs)
    sustain_level = float(np.median(held[max(pk_i, int(end_i * .7)):end_i])) if end_i - pk_i > 3 else pk
    dec_target = sustain_level + .1 * (pk - sustain_level)
    after = held[pk_i:]
    d_i = int(np.argmax(after <= dec_target)) if np.any(after <= dec_target) else len(after)
    rel_start = end_i if note_off_s is not None else pk_i
    tail = seg[rel_start:]
    ref = float(seg[max(0, rel_start - 1)]) if rel_start > 0 else pk
    thr = ref * 10 ** (-40 / 20)
    r_i = int(np.argmax(tail <= thr)) if np.any(tail <= thr) else None
    return {"attack_s": round(attack, 4), "peak_time_s": round(pk_i * fs, 4), "decay_s": round(d_i * fs, 4),
            "sustain_db_rel_peak": round(db(sustain_level / pk), 2), "release_s": round(r_i * fs, 3) if r_i is not None else None,
            "release_exceeds_capture": r_i is None, "silent": False}


def pitch_track(x: np.ndarray, sr: int, fmin: float = 30, fmax: float = 2000, frame_s: float = .046) -> dict:
    """Autocorrelation (YIN-style CMNDF) f0 per frame; returns median f0 and stability (cents std)."""
    y = _mono(x)
    n = int(frame_s * sr)
    hop = n // 2
    taus = np.arange(int(sr / fmax), int(sr / fmin))
    f0s = []
    for s in range(0, max(0, y.size - n - taus[-1]), hop * 2):
        fr = y[s:s + n + taus[-1]]
        if np.sqrt(np.mean(fr[:n] ** 2)) < 1e-3:
            continue
        d = np.array([np.sum((fr[:n] - fr[t:t + n]) ** 2) for t in taus])
        cm = d * np.arange(1, d.size + 1) / (np.cumsum(d) + 1e-20)
        below = np.where(cm < .15)[0]
        if below.size == 0:
            continue
        i = int(below[0])
        while i + 1 < cm.size and cm[i + 1] < cm[i]:
            i += 1
        # parabolic interpolation
        if 0 < i < cm.size - 1:
            a, b, c = cm[i - 1], cm[i], cm[i + 1]
            off = .5 * (a - c) / (a - 2 * b + c + 1e-20)
        else:
            off = 0.0
        f0s.append(sr / (taus[i] + off))
    if not f0s:
        return {"f0_hz": None, "pitch_stability_cents_std": None, "voiced_frames": 0}
    f0 = float(np.median(f0s))
    cents = 1200 * np.log2(np.array(f0s) / f0)
    octave_err = float(np.mean(np.abs(cents) > 600))
    folded = (cents + 600) % 1200 - 600  # octave errors of the estimator are folded, then reported separately
    mad = float(np.median(np.abs(folded - np.median(folded)))) * 1.4826
    return {"f0_hz": round(f0, 2), "midi": round(69 + 12 * math.log2(f0 / 440), 2), "pitch_stability_cents_std": round(mad, 2),
            "octave_error_ratio": round(octave_err, 3), "voiced_frames": len(f0s)}


def stereo(x: np.ndarray) -> dict:
    if x.shape[1] < 2:
        return {"channels": 1}
    L, R = x[:, 0], x[:, 1]
    M, S = (L + R) / 2, (L - R) / 2
    corr = float(np.corrcoef(L, R)[0, 1]) if np.std(L) > 0 and np.std(R) > 0 else 1.0
    el, er = float(np.mean(L ** 2)), float(np.mean(R ** 2))
    em, es = float(np.mean(M ** 2)), float(np.mean(S ** 2))
    mono_loss = db(math.sqrt(em)) - db(math.sqrt((el + er) / 2)) if el + er > 0 else 0
    return {"channels": 2, "correlation": round(corr, 3), "balance_db_L_minus_R": round(db(math.sqrt(el)) - db(math.sqrt(er)), 2),
            "side_to_mid_db": round(db(math.sqrt(es)) - db(math.sqrt(em)), 2) if em > 0 else None,
            "mono_sum_change_db": round(mono_loss, 2), "mono_compatible": corr > -.2 and mono_loss > -6}


def analyze_file(path: str | Path, *, spectral: bool = True, pitch: bool = False, note_on_s: float | None = None,
                 note_off_s: float | None = None) -> dict:
    x, sr = load(path)
    return analyze_signal(x, sr, spectral=spectral, pitch=pitch, note_on_s=note_on_s, note_off_s=note_off_s, source=str(path))


def analyze_signal(x: np.ndarray, sr: int, *, spectral: bool = True, pitch: bool = False, note_on_s=None, note_off_s=None,
                   source: str = "") -> dict:
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    rms = float(np.sqrt(np.mean(x ** 2))) if x.size else 0.0
    res = {"source": source, "sample_rate": sr, "channels": x.shape[1], "duration_s": round(x.shape[0] / sr, 4),
           "peak_dbfs": round(db(peak), 2), "true_peak_dbtp": round(true_peak(x), 2) if x.size else -150, "rms_dbfs": round(db(rms), 2),
           "crest_factor_db": round(db(peak) - db(rms), 2) if rms > 0 else None,
           "dc_offset": [round(float(v), 6) for v in x.mean(axis=0)], "clipped_samples": int(np.sum(np.abs(x) >= .9999)),
           "silent": peak < 1e-5, **loudness(x, sr), "stereo": stereo(x)}
    e, fs = envelope(x, sr, .05)
    if e.size > 4:
        hi, lo = np.percentile(db_arr(e[e > 1e-6]) if np.any(e > 1e-6) else [-150], [95, 10])
        res["dynamic_range_db"] = round(float(hi - lo), 2)
    if spectral and not res["silent"]:
        res["spectral"] = spectral_features(x, sr)
        res["hpss"] = hpss_ratio(x, sr)
        res["onsets_s"] = onsets(x, sr)[:200]
    if note_on_s is not None and not res["silent"]:
        res["envelope"] = adsr(x, sr, note_on_s, note_off_s)
    if pitch and not res["silent"]:
        res["pitch"] = pitch_track(x, sr)
    res["method"] = __doc__.split("Methods & units")[1].strip()[:600]
    return res


def db_arr(a: np.ndarray) -> np.ndarray:
    return 20 * np.log10(np.maximum(a, 1e-15))


def compare(a: dict, b: dict) -> dict:
    keys = ["integrated_lufs", "true_peak_dbtp", "rms_dbfs", "crest_factor_db", "lra_lu", "dynamic_range_db"]
    d = {k: round(b[k] - a[k], 2) for k in keys if isinstance(a.get(k), (int, float)) and isinstance(b.get(k), (int, float))}
    if "spectral" in a and "spectral" in b:
        d["centroid_hz"] = round(b["spectral"]["centroid_hz"] - a["spectral"]["centroid_hz"], 1)
        d["band_db"] = {k: round(b["spectral"]["band_energy_db"][k] - a["spectral"]["band_energy_db"][k], 2) for k in a["spectral"]["band_energy_db"]}
        ma, mb = np.array(a["spectral"]["mfcc"][1:]), np.array(b["spectral"]["mfcc"][1:])
        d["timbre_distance_mfcc"] = round(float(np.linalg.norm(ma - mb)), 3)
    if a.get("stereo", {}).get("channels") == 2 and b.get("stereo", {}).get("channels") == 2:
        d["correlation"] = round(b["stereo"]["correlation"] - a["stereo"]["correlation"], 3)
    return d


def masking(x1: np.ndarray, x2: np.ndarray, sr: int, threshold_db: float = -40.0) -> dict:
    """Per-band simultaneous masking risk between two signals: both active & within 6 dB in the same frame/band."""
    S1, f = stft_mag(_mono(x1), sr)
    S2, _ = stft_mag(_mono(x2), sr)
    n = min(S1.shape[1], S2.shape[1])
    S1, S2 = S1[:, :n] ** 2, S2[:, :n] ** 2
    ref = max(S1.max(), S2.max()) + 1e-20
    out = {}
    worst = None
    for name, lo, hi in BANDS:
        m = (f >= lo) & (f < hi)
        e1 = 10 * np.log10(S1[m].sum(axis=0) / ref + 1e-20)
        e2 = 10 * np.log10(S2[m].sum(axis=0) / ref + 1e-20)
        both = (e1 > threshold_db) & (e2 > threshold_db)
        close = both & (np.abs(e1 - e2) < 6)
        frac = float(close.mean()) if n else 0.0
        out[name] = {"overlap_ratio": round(frac, 3), "a_dominant": round(float(((e1 - e2) > 6)[both].mean()) if both.any() else 0, 3)}
        if worst is None or frac > out[worst]["overlap_ratio"]:
            worst = name
    return {"bands": out, "worst_band": worst, "masking_index": round(max(v["overlap_ratio"] for v in out.values()), 3)}
