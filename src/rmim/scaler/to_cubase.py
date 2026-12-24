"""From Scaler to Cubase: voices cut at the parts, repeated chords tied to held ones, chords and scales for the Chord Track, parts for the Arranger Track.

Nothing here touches Cubase. The proof that the notes arrived is a comparison with what Cubase itself writes out (check)."""
from __future__ import annotations

import math
from typing import Sequence

from ..compose import cubase_rules
from ..ir.model import ChordEv, CompositionBlock, Project, TempoMap, TempoPoint, TimeSig
from ..theory.core import Chord, Note, TimedChord
from . import midi_io

OVERLAP = .25  # beats: a voice that moves lets go this much after the new note has begun
GUIDE = "Chord guide (delete later)"
CUBASE_NAMES = {"quartal": "sus4/7"}  # no such chord in Cubase; this is the nearest one with the same tones
_LOW = 60  # chord tones that the voicing leaves out are added from here up, only in the guide


def tie(notes: Sequence[Note], cuts: Sequence[float] = (), overlap: float = OVERLAP) -> list[Note]:
    """Scaler's Main Track strikes a held chord anew in every slot. Here the same pitch goes on, and a voice that moves overlaps the next one a little.
    At a cut (start of a part) everything begins anew, so that parts can be moved about."""
    is_cut = lambda t: any(abs(t - c) < .02 for c in cuts)
    out: list[list] = []
    last: dict[int, list] = {}
    for n in sorted(notes, key=lambda n: (n.start, n.pitch)):
        p = last.get(n.pitch)
        if p and abs(p[2] - n.start) <= .1 and not is_cut(n.start):
            p[2] = max(p[2], n.end)
        else:
            last[n.pitch] = p = [n.pitch, n.start, n.end, n.velocity]
            out.append(p)
    starts = sorted({x[1] for x in out})
    ties = []
    for pitch, a, b, v in out:
        nxt = next((s for s in starts if abs(s - b) <= .1), None)
        if nxt is not None and not is_cut(nxt) and not any(q == pitch and abs(s - nxt) < .02 for q, s, *_ in out):
            b = nxt + overlap
        ties.append(Note(pitch, a, b - a, v))
    return ties


def cut(notes: Sequence[Note], cuts: Sequence[float]) -> list[Note]:
    """A note held over the start of a part is divided there; a rest shorter than 1/20 of a beat is trimmed."""
    out = []
    for n in notes:
        xs = [c for c in cuts if n.start + 1e-6 < c < n.end - 1e-6]
        for a, b in zip([n.start, *xs], [*xs, n.end]):
            if b - a > cubase_rules.MIN_TAIL:
                out.append(Note(n.pitch, a, b - a, n.velocity))
    return sorted(out, key=lambda n: (n.start, n.pitch))


def suggest_parts(chords: Sequence[TimedChord], tracks: dict[str, Sequence[Note]], bars: int, centres: Sequence[dict] | None, meter: int = 4) -> list[dict]:
    """Parts by what is heard: they begin where a voice enters or the tonal centre changes, and none is longer than 16 bars. A suggestion; the user's own parts win."""
    grid = 8 if bars >= 32 else 4
    entries = {k: min(n.start for n in v) / meter for k, v in tracks.items() if v}
    starts = {0} | {int(e // grid) * grid for e in entries.values()} | {round((c["from_bar"] - 1) / grid) * grid for c in (centres or [])[1:]}
    starts = sorted(s for s in starts if s < bars)
    for a, b in list(zip(starts, [*starts[1:], bars])):
        starts += range(a + 16, b - grid + 1, 16)
    starts = sorted(set(starts))
    turning = [c["from_bar"] - 1 for c in (centres or [])[1:]]
    lead = min((e for k, e in entries.items() if any(w in k.lower() for w in ("melody", "lead"))), default=0)
    out, dev = [], 0
    for a, b in zip(starts, [*starts[1:], bars]):
        if b <= lead or (a == 0 and lead >= grid):
            name = "Intro"
        elif any(a <= t < b for t in turning):
            name = "Transition"
        elif not any(p["name"] == "Theme" for p in out):
            name = "Theme"
        elif b == bars:
            name = "Coda"
        else:
            dev += 1
            name = "Development" if dev == 1 else f"Development {dev}"
        out.append({"name": name, "from_bar": a + 1, "to_bar": b})
    return out


def check_parts(parts: Sequence[dict], bars: int) -> list[dict]:
    """Every bar belongs to exactly one part."""
    out = sorted(({"name": str(p["name"]).strip(), "from_bar": int(p["from_bar"]), "to_bar": int(p["to_bar"])} for p in parts), key=lambda p: p["from_bar"])
    at = 1
    for p in out:
        if not p["name"]:
            raise ValueError("a part needs a name")
        if p["from_bar"] != at or p["to_bar"] < p["from_bar"]:
            raise ValueError(f"part '{p['name']}' covers bars {p['from_bar']}-{p['to_bar']}, but bar {at} comes next: parts must follow each other without gaps")
        at = p["to_bar"] + 1
    if at != bars + 1:
        raise ValueError(f"the parts end at bar {at - 1}, the piece at bar {bars}")
    return out


def names_from_plan(chords: Sequence[TimedChord], plan: Sequence[TimedChord]) -> list[TimedChord] | None:
    """The names under which the harmony was composed, if this plan is exactly what Scaler holds now. Notes alone do not tell 'Gsus2' from a bare G."""
    if not chords or not plan or abs(plan[-1].end - chords[-1].end) > .05:
        return None
    for p in plan:
        here = [c for c in chords if c.start < p.end - .05 and c.end > p.start + .05]
        if not here or any(tuple(sorted(c.voicing)) != tuple(sorted(p.voicing)) for c in here):
            return None
    return [TimedChord(p.chord, p.start, p.duration, p.voicing) for p in plan]


def _blocks(parts: Sequence[dict], centres: Sequence[dict] | None, chords: Sequence[TimedChord], meter: int, split_centres: bool) -> list[CompositionBlock]:
    from ..theory.core import pc
    out = []
    edges = []
    for c in centres or []:  # a new centre begins with the chord nearest to it, never inside one
        t = (c["from_bar"] - 1) * meter
        edges.append((min((x.start for x in chords), key=lambda s: abs(s - t), default=t) if t else 0.0, pc(c["root"]), c["mode"]))
    for p in parts:
        a, z = (p["from_bar"] - 1) * meter, p["to_bar"] * meter
        xs = [a, *[e[0] for e in edges if split_centres and a < e[0] < z], z]
        for s, e in zip(xs, xs[1:]):
            home = [x for x in edges if x[0] <= s + 1e-6]
            out.append(CompositionBlock(name=p["name"], start=s, end=e, tonal_center=home[-1][1] if home else None, mode=home[-1][2] if home else None))
    return out


def _by_hand(spans: list[dict], chords: list[Chord]) -> None:
    """What 'Create Chord Events' of Cubase 16 leaves out (seen on 2026-12-24): a chord it has no name for, and one with the same tones as the chord before."""
    before = None
    for s, c in zip(spans, chords):
        tones = {p % 12 for p in s["notes"]}
        if c.quality in CUBASE_NAMES:
            s["cubase_name"] = s["chord"].replace(c.quality, CUBASE_NAMES[c.quality])
            s["draw_by_hand"] = "Cubase has no such chord"
        elif tones == before:
            s["draw_by_hand"] = "same tones as the chord before"
        before = tones


def build(chords: Sequence[TimedChord], main: Sequence[Note], tracks: dict[str, Sequence[Note]], parts: Sequence[dict], centres: Sequence[dict] | None, bpm: float, title: str, meter: int = 4) -> dict:
    """Notes for the MIDI file and the plans for Chord Track and Arranger Track."""
    cuts = [(p["from_bar"] - 1) * meter for p in parts][1:]
    voices = {"Main Track": tie(main, cuts), **{k: cut(v, cuts) for k, v in tracks.items()}}
    ev = [ChordEv(start=c.start, duration=c.duration, symbol=c.chord.symbol(True), root_pc=c.chord.root, quality=c.chord.quality, bass_pc=c.chord.bass, voicing=sorted(c.voicing)) for c in chords]
    prj = Project(title=title, tempo_map=TempoMap(points=[TempoPoint(beat=0, bpm=bpm)], time_sigs=[TimeSig(bar=1, num=meter)]), harmony=ev, blocks=_blocks(parts, centres, chords, meter, False))
    scales = cubase_rules.scale_plan(prj.model_copy(update={"blocks": _blocks(parts, centres, chords, meter, True)}))
    guide, spans, named = [], [], []
    for b in prj.blocks:
        for c in chords:
            a, z = max(c.start, b.start), min(c.end, b.end)
            if z - a <= cubase_rules.MIN_TAIL:
                continue
            have = {p % 12 for p in c.voicing}
            tones = sorted({*c.voicing, *[_LOW + (p - _LOW) % 12 for p in c.chord.pcs if p % 12 not in have]})
            guide += [Note(p, a, z - a, 80) for p in tones]
            spans.append({"bar": a / meter + 1, "bars": round((z - a) / meter, 3), "chord": c.chord.symbol(True), "part": b.name, "notes": tones})
            named.append(c.chord)
    _by_hand(spans, named)
    return {"voices": voices, "guide": guide, "chords": spans, "scales": scales, "arranger": cubase_rules.arranger_plan(prj)}


def steps_ru(title: str, r: dict, tracks: dict[str, dict]) -> str:
    """The way that was tried in Cubase 16 on 2026-12-24."""
    L = [f"# {title}: из Scaler в Cubase", "", "## 1. Ноты", "- File → Import → MIDI File, файл `Voices.mid`. На вопрос «Do you want to create a new project?» ответить **No**.", "- Перенести части на дорожки с инструментами (вырезать, выбрать дорожку, вставить в такт 1):", "",
         "| Из файла | На дорожку Cubase | Нот |", "|---|---|---|"]
    L += [f"| {k} | {t['cubase_track'] or '—'} | {t['notes']} |" for k, t in tracks.items()]
    L += ["", "- Выключить Monitor на этих дорожках: иначе вместе с партиями звучит и сам Scaler. Снова слушать Scaler: включить Monitor и заглушить партии. Пока играют партии, правки в Scaler не слышны: после них экспорт нужно повторить.",
          f"- Разрезать партии на тактах: {', '.join(map(str, r['arranger']['split_midi_at_bars'])) or '—'}.", "", "## 2. Chord Track",
          f"- Выделить партию «{GUIDE}» → команда Create Chord Events, с Include Bass Notes и Include Tensions.", "- Отмеченные ниже аккорды Cubase пропускает: поставить их карандашом и выбрать имя двойным щелчком.",
          "- Заглушить Chord Track кнопкой M: иначе он сам играет аккорды на всех дорожках с включённым Monitor.", "- Automatic Scales выключить, лады поставить по таблице.",
          "- Удалить дорожку с подсказкой и опустевшие дорожки импорта.", "", "| Такт | Аккорд | Часть | Поставить руками |", "|---|---|---|---|"]
    L += [f"| {c['bar']:g} | {c['chord']} | {c['part']} | {'да' + (', как ' + c['cubase_name'] if 'cubase_name' in c else '') if 'draw_by_hand' in c else ''} |" for c in r["chords"]]
    L += ["", "| Такты | Лад в Cubase |", "|---|---|"]
    L += [f"| {s['start_bar'][0]}–{s['end_bar'][0] - (s['end_bar'][1] == 0)} | {s['cubase_root'] or '—'} {s['cubase_scale'] or 'задать вручную'}{' (' + s['note'] + ')' if s['note'] else ''} |" for s in r["scales"]]
    L += ["", "## 3. Arranger Track", "- Нарисовать части карандашом (Snap: Bar), назвать по таблице, двойным щелчком в инспекторе собрать их в Arranger Chain 1.", "", "| Часть | Такты |", "|---|---|"]
    L += [f"| {p['event_name']} | {p['start_bar']}–{p['end_bar'] - 1} |" for p in r["arranger"]["parts"]]
    return "\n".join([*L, ""])


def check(want: dict[str, Sequence[Note]], got: dict[str, Sequence[Note]]) -> dict:
    """Each voice against the Cubase track that should have it. Cubase track names are given as keys."""
    return {k: midi_io.compare(v, got[k]) if k in got else {"exact": False, "planned": len(v), "read": 0, "why": "Cubase wrote no such track: it is empty, muted, or has another name"} for k, v in want.items()}


def total_bars(all_notes: Sequence[Note], meter: int = 4) -> int:
    return math.ceil(max((n.end for n in all_notes), default=0) / meter - .02)


__all__ = ["tie", "cut", "suggest_parts", "check_parts", "names_from_plan", "build", "steps_ru", "check", "total_bars", "GUIDE", "OVERLAP", "Chord"]
