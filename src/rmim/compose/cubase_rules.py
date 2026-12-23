"""Standing RMIM rules for every project that goes from REAPER to Cubase (user rules, 2026-12-16).

1. REAPER: every project has a muted MIDI track with the chords ("CHORDS to Cubase (muted)", role harmony_guide):
   block chords, no instrument, one MIDI item per composition block (= future Arranger Track part).
2. Cubase Chord Track: scales are set explicitly, not left to Automatic Scales. The plan below gives, for every
   chord span, the mode on the section's tonal centre that contains all chord tones (base mode first).
3. MIDI events are split at the starts of the Arranger Track parts (composition blocks).
"""
from __future__ import annotations

from typing import Any

from ..ir.model import Clip, NoteEv, Project, Track
from ..midi.smf import chase
from ..theory.core import CHORD_TEMPLATES, MODES, mode_intervals

CHORDS_TRACK_NAME = "CHORDS to Cubase (muted)"
CHORDS_ROLE = "harmony_guide"

# Cubase 16 scale-type labels exactly as stored in the program ("Myxolydian" is Steinberg's spelling)
CUBASE_SCALE = {"major": "Major", "ionian": "Major", "natural_minor": "Aeolian (nat. minor)", "aeolian": "Aeolian (nat. minor)",
                "minor": "Aeolian (nat. minor)", "harmonic_minor": "Harmonic Minor", "melodic_minor": "Melodic Minor",
                "dorian": "Dorian", "phrygian": "Phrygian", "lydian": "Lydian", "mixolydian": "Myxolydian", "locrian": "Locrian",
                "whole_tone": "Whole Tone"}
# Cubase also lists Pentatonic, Hungarian, Hungarian 2, Oriental, Arabian, Persian, Blues 1-3 ... Their notes are not documented,
# so RMIM never claims a match with them: such modes get the nearest scale above, `exact: False` and the list of notes to compare.
MIN_TAIL = .05  # beats: a shorter rest of a note behind a part boundary is trimmed, not written as a new note
# candidates tried when the base mode does not contain all chord tones (closest first is decided by distance)
CANDIDATES = ["natural_minor", "dorian", "phrygian", "harmonic_minor", "melodic_minor", "major", "mixolydian", "lydian", "locrian"]
PC_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]  # Cubase root list uses sharps


def _letter(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _chord_pcs(ch) -> set[int]:
    pcs = {(ch.root_pc + i) % 12 for i in CHORD_TEMPLATES.get(ch.quality, (0, 7))}
    if ch.bass_pc is not None:
        pcs.add(ch.bass_pc % 12)
    if ch.voicing:
        pcs |= {p % 12 for p in ch.voicing}
    return pcs


def _voicing(ch) -> list[int]:
    if ch.voicing:
        return sorted(set(ch.voicing))
    root = 48 + ch.root_pc
    v = [root + i for i in CHORD_TEMPLATES.get(ch.quality, (0, 7))]
    if ch.bass_pc is not None and ch.bass_pc != ch.root_pc:
        v = [36 + ch.bass_pc] + v
    return v


def _block_chords(prj: Project, blk) -> list:
    """Chords that sound in the block, cut at its borders (a chord held over a border belongs to both parts)."""
    def inside(chords):
        out = []
        for h in sorted(chords, key=lambda h: h.start):
            a, z = max(h.start, blk.start), min(h.start + h.duration, blk.end)
            if z - a > MIN_TAIL:
                out.append(h.model_copy(update={"start": a, "duration": z - a}))
        return out
    return inside(prj.harmony) or inside(blk.harmony)


# ---------------------------------------------------------------------------- rule 1 (+3 inside REAPER)
def ensure_chords_track(prj: Project) -> Track:
    """Create/refresh the muted chords track: one clip per block, named '<letter> <block> - <chords>'."""
    tr = next((t for t in prj.tracks if t.role == CHORDS_ROLE), None)
    if tr is None:
        tr = Track(name=CHORDS_TRACK_NAME, role=CHORDS_ROLE, color="#6E6E6E", order=max([t.order for t in prj.tracks] + [-1]) + 1)
        prj.tracks.append(tr)
    tr.name, tr.mute, tr.kind, tr.instrument = CHORDS_TRACK_NAME, True, "midi", None
    mine = [c for c in tr.clips if c.locked or c.source != "generated"]  # the user's own clips stay and win over generated ones
    clips: list[Clip] = list(mine)
    blocks = sorted(prj.blocks, key=lambda b: b.start) or []
    if not blocks and prj.harmony:
        end = max(h.start + h.duration for h in prj.harmony)
        blocks = [type("B", (), {"id": None, "name": "Song", "start": 0.0, "end": end, "harmony": []})()]
    for i, b in enumerate(blocks):
        chords = _block_chords(prj, b)
        if not chords or any(c.start < b.end - 1e-6 and c.start + c.length > b.start + 1e-6 for c in mine):
            continue
        syms = " ".join(c.symbol for c in chords)
        notes = [NoteEv(pitch=p, start=round(c.start - b.start, 6), duration=round(c.duration, 6), velocity=80)
                 for c in chords for p in _voicing(c)]
        clips.append(Clip(name=f"{_letter(i)} {b.name} - {syms}"[:120], start=b.start, length=b.end - b.start, notes=notes,
                          source="generated", block_id=b.id, generator={"engine": "cubase_rules.chords_track"}))
    tr.clips = sorted(clips, key=lambda c: c.start)
    return tr


# ---------------------------------------------------------------------------- rule 2
def _base(prj: Project, blk) -> tuple[int, str] | None:
    if blk is not None and blk.tonal_center is not None and blk.mode:
        return blk.tonal_center % 12, blk.mode
    at = blk.start if blk is not None else 0.0
    sc = next((s for s in prj.scales if s.start - 1e-6 <= at < s.end), prj.scales[0] if prj.scales else None)
    if sc:
        return sc.root_pc % 12, sc.mode
    return None  # reported in the plan as a manual step; it must not stop a push or an export


def choose_mode(root: int, base_mode: str, pcs: set[int]) -> str:
    """Mode on `root` that contains all chord pitch classes; base mode wins, then fewest altered degrees."""
    def fits(m):
        return pcs <= {(root + i) % 12 for i in mode_intervals(m)}
    if fits(base_mode):
        return base_mode
    base = set(mode_intervals(base_mode))
    ok = [m for m in CANDIDATES if fits(m)]
    if not ok:
        return base_mode
    return min(ok, key=lambda m: (len(set(MODES[m]) ^ base), CANDIDATES.index(m)))


def cubase_label(root: int, mode: str, pcs: set[int]) -> tuple[str, bool]:
    """(Cubase scale name, exact). Without an exact name: the nearest named scale, preferring one that contains the chord."""
    if mode in CUBASE_SCALE:
        return CUBASE_SCALE[mode], True
    want = set(mode_intervals(mode))
    rel = {(p - root) % 12 for p in pcs}
    best = min(CUBASE_SCALE, key=lambda m: (not rel <= set(mode_intervals(m)), len(set(mode_intervals(m)) ^ want)))
    return CUBASE_SCALE[best], False


def _names(pcs) -> str:
    return " ".join(PC_NAMES_SHARP[p] for p in pcs)


def scale_plan(prj: Project) -> list[dict[str, Any]]:
    """Explicit Cubase Chord Track scale events (Automatic Scales OFF), merged where consecutive spans agree.
    `exact` is False when Cubase has no such scale or the chord has notes outside it; `note` then says what to check."""
    spans = []
    blocks = sorted(prj.blocks, key=lambda b: b.start) or [None]
    for b in blocks:
        base = _base(prj, b)
        chords = _block_chords(prj, b) if b is not None else sorted(prj.harmony, key=lambda h: h.start)
        for c in chords:
            sp = {"start": c.start, "end": c.start + c.duration, "chord": c.symbol, "root_pc": None, "mode": None, "cubase_scale": None,
                  "exact": False, "scale_pcs": [], "outside_pcs": [], "note": "no tonal centre in this section: choose the scale by hand"}
            if base:
                root, pcs = base[0], _chord_pcs(c)
                m = choose_mode(root, base[1], pcs)
                scale = [(root + i) % 12 for i in mode_intervals(m)]
                label, exact = cubase_label(root, m, pcs)
                outside = sorted(pcs - set(scale))
                note = "" if exact else f"Cubase has no confirmed name for {m} ({_names(scale)}); {label} is the nearest"
                if outside:
                    note = (note + "; " if note else "") + f"{c.symbol}: {_names(outside)} outside the scale"
                sp.update(root_pc=root, mode=m, cubase_scale=label, exact=exact and not outside, scale_pcs=scale, outside_pcs=outside, note=note)
            spans.append(sp)
    merged: list[dict] = []
    for sp in spans:
        last = merged[-1] if merged else None
        if last and all(last[k] == sp[k] for k in ("root_pc", "mode", "cubase_scale", "note")) and abs(last["end"] - sp["start"]) < 1e-6:
            last["end"] = sp["end"]
            last["chords"].append(sp["chord"])
        else:
            merged.append({**{k: v for k, v in sp.items() if k != "chord"}, "chords": [sp["chord"]]})
    tm = prj.tempo_map
    for m in merged:
        m["start_bar"] = tm.beat_to_bar(m["start"])
        m["end_bar"] = tm.beat_to_bar(m["end"])
        m["cubase_root"] = None if m["root_pc"] is None else PC_NAMES_SHARP[m["root_pc"]]
    return merged


# ---------------------------------------------------------------------------- rule 3
def arranger_plan(prj: Project) -> dict[str, Any]:
    tm = prj.tempo_map
    parts = []
    for i, b in enumerate(sorted(prj.blocks, key=lambda b: b.start)):
        syms = " ".join(c.symbol for c in _block_chords(prj, b))
        parts.append({"letter": _letter(i), "name": f"{b.name}", "event_name": f"{_letter(i)} {b.name}", "chords": syms,
                      "start_beat": b.start, "end_beat": b.end, "start_bar": tm.beat_to_bar(b.start)[0], "end_bar": tm.beat_to_bar(b.end)[0]})
    splits = sorted({p["start_bar"] for p in parts[1:]})
    return {"parts": parts, "split_midi_at_bars": splits,
            "note": "Arranger Track events = parts; add all to Arranger Chain 1; split every MIDI part at split_midi_at_bars"}


def split_clips_at_blocks(prj: Project) -> int:
    """Rule 3 inside the IR/REAPER: cut every MIDI clip that spans a block boundary. Returns number of new clips.
    Each part works on its own: held notes are cut and go on in the next part, controllers, pitch bend, programs and
    aftertouch start with the value in force there."""
    bounds = sorted({b.start for b in prj.blocks} | {b.end for b in prj.blocks})
    keys = {"cc": lambda e: (e.controller, e.channel), "pitch_bend": lambda e: e.channel, "programs": lambda e: e.channel,
            "aftertouch": lambda e: (e.pitch, e.channel)}
    added = 0
    for t in prj.tracks:
        if t.kind != "midi":
            continue
        out = []
        for c in t.clips:
            cuts = [x for x in bounds if c.start + 1e-6 < x < c.start + c.length - 1e-6]
            if not cuts or c.audio_file:
                out.append(c)
                continue
            edges = [c.start] + cuts + [c.start + c.length]
            for i, (a, z) in enumerate(zip(edges, edges[1:])):
                last = i == len(edges) - 2
                part = c.model_copy(deep=True, update={"start": a, "length": z - a, "reaper_item_guid": None})
                part.id = f"{c.id}_{int(round(a * 1000))}"
                part.notes = []
                for n in c.notes:
                    n0, n1 = c.start + n.start, c.start + n.start + n.duration
                    begins = (i == 0 or n0 >= a - 1e-6) and n0 < z - 1e-6
                    if not begins and not (n0 < a and n1 > a + MIN_TAIL):
                        continue
                    s0, s1 = max(n0, a), n1 if last else min(n1, z)
                    part.notes.append(NoteEv(**{**n.model_dump(), "start": round(s0 - a, 6), "duration": round(s1 - s0, 6)}))
                for kind, key in keys.items():
                    ev = chase(((c.start + e.time, key(e), e) for e in getattr(c, kind)), a, z)
                    setattr(part, kind, [e.model_copy(update={"time": round(x, 6)}) for x, e in ev])
                blk = next((b for b in prj.blocks if b.start - 1e-6 <= a < b.end - 1e-6), None)
                part.block_id = blk.id if blk else c.block_id
                out.append(part)
            added += len(edges) - 2
        t.clips = out
    return added


def apply_all(prj: Project) -> dict[str, Any]:
    """Apply rules 1 and 3 to the IR (before push/export) and return the rule-2/3 plans."""
    added = split_clips_at_blocks(prj)
    tr = ensure_chords_track(prj)
    return {"chords_track": {"name": tr.name, "muted": tr.mute, "items": [c.name for c in tr.clips]},
            "clips_split": added, "scale_plan": scale_plan(prj) if (prj.blocks or prj.scales) else [], "arranger": arranger_plan(prj)}


def cubase_steps_md(prj: Project) -> str:
    sp = scale_plan(prj) if (prj.blocks or prj.scales) else []
    ap = arranger_plan(prj)
    L = [f"# {prj.title} — Cubase: Chord Track, гаммы, Arranger Track", "",
         "Правила RMIM для всех проектов. Выполнять после импорта MIDI (Full_Project.mid).", "",
         "## 1. Chord Track из дорожки «CHORDS to Cubase (muted)»",
         "- Выделить все MIDI-события этой дорожки → Project → Chord Track → Create Chord Events;",
         "  включить Include Bass Notes и Include Tensions.", "- Нажать Mute (M) на дорожке CHORDS: MIDI-файл не хранит состояние Mute, поэтому после импорта она звучит.",
         "  После создания аккордов дорожку можно удалить.", "",
         "## 2. Гаммы Chord Track (Automatic Scales выключить в инспекторе Chord Track)", "",
         "| Такты | Root | Scale (Cubase) | Аккорды |", "|---|---|---|---|"]
    for s in sp:
        a, z = s['start_bar'][0], s['end_bar'][0] - (1 if s['end_bar'][1] == 0 else 0)
        L.append(f"| {a if a >= z else f'{a}–{z}'} | {s['cubase_root'] or '—'} | {s['cubase_scale'] or 'задать вручную'} | {' '.join(s['chords'])} |")
    todo = [s for s in sp if s["note"]]
    if todo:
        L += ["", "Проверить вручную (точного имени лада в Cubase нет или аккорд выходит за лад):"]
        L += [f"- такт {s['start_bar'][0]}: {s['note']}" for s in todo]
    L += ["", "## 3. Arranger Track и разрезы MIDI", "", "| Часть | Такты | Аккорды |", "|---|---|---|"]
    for p in ap["parts"]:
        L.append(f"| {p['event_name']} | {p['start_bar']}–{p['end_bar'] - 1} | {p['chords']} |")
    L += ["", f"- Добавить все части в Arranger Chain 1 по порядку.",
          f"- Разрезать все MIDI-события на тактах: {', '.join(map(str, ap['split_midi_at_bars'])) or '—'} "
          "(выделить MIDI-события рамкой → курсор на такт → Edit → Split at Cursor; аудио не трогать).", ""]
    return "\n".join(L)
