"""MPE melodies as MIDI files: one channel per sounding note, pitch bend, channel pressure and CC 74 of its own.

Legato: one held note per phrase, the pitch moves by bend while pressure and brightness run on. Why: on 2026-12-25 a melody of separate notes, end to end, still sounded struck. Before every
note the level fell by 11 dB and rose again, because each note starts the voice anew; a longer attack in the instrument did not help. Held phrases left a dip of 1.5 dB."""
from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import mido

TPB = 480
REST = .25      # s; a longer silence ends a phrase
OVERLAP = .35   # s a phrase sounds into the next one that follows at once
RELEASE = .8    # s a channel stays reserved after its note: a bend would still be heard in the release
FINE, COARSE = 1 / 120, 1 / 48  # s between controller points, in glides and elsewhere


@dataclass(frozen=True)
class MpeNote:
    pitch: int
    start: float                # beats
    duration: float
    peak: float = .6            # pressure at the top of the note, 0..1
    brightness: float = .4      # CC 74, 0..1
    vibrato: float = 0.0        # cents, opens late in the note
    voice: int = 1
    phrase: bool = False       # a new phrase begins here

    @property
    def end(self) -> float:
        return self.start + self.duration


@dataclass(frozen=True)
class Held:
    """One note as the instrument gets it. points: (beat, semitones from pitch, pressure, brightness)"""
    pitch: int
    start: float
    end: float
    points: tuple[tuple[float, float, float, float], ...]
    written: tuple[MpeNote, ...]
    glides: tuple[float, ...]


def _smooth(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def notes_of(rows: Sequence[dict]) -> list[MpeNote]:
    out = []
    for r in rows:
        extra = set(r) - {"pitch", "start", "duration", "peak", "brightness", "vibrato", "voice", "phrase", "velocity"}
        if extra:
            raise ValueError(f"unknown keys {sorted(extra)}: a note has pitch, start, duration and may have peak, brightness, vibrato (cents), voice, phrase (true = a new phrase begins)")
        n = MpeNote(int(r["pitch"]), float(r["start"]), float(r["duration"]), float(r.get("peak", r.get("velocity", 76) / 127)), float(r.get("brightness", .4)), float(r.get("vibrato", 0)), int(r.get("voice", 1)), bool(r.get("phrase", False)))
        if not (0 <= n.pitch <= 127 and n.start >= 0 and n.duration > 0 and 0 <= n.peak <= 1 and 0 <= n.brightness <= 1 and 0 <= n.vibrato <= 200):
            raise ValueError(f"out of range: {r}")
        out.append(n)
    if not out:
        raise ValueError("no notes")
    return sorted(out, key=lambda n: (n.voice, n.start))


def phrases(notes: Sequence[MpeNote], bpm: float, longest: float = 16.0) -> list[list[MpeNote]]:
    """Per voice: where notes are marked with `phrase`, only there; else at rests and where a phrase would get longer than `longest` beats."""
    beat = bpm / 60
    out: list[list[MpeNote]] = []
    for v in sorted({n.voice for n in notes}):
        line = [n for n in notes if n.voice == v]
        marked = any(n.phrase for n in line)
        cur: list[MpeNote] = []
        for n in line:
            if cur and n.start < cur[-1].end - .1 * beat:
                raise ValueError(f"voice {v} has two notes at once at beat {n.start:g}: legato needs one voice, give the other notes another `voice`")
            if not cur or (n.phrase if marked else n.start - cur[-1].end > REST * beat or n.end - cur[0].start > longest + 1e-6):
                cur = []
                out.append(cur)
            cur.append(n)
    return out


def hold(ns: Sequence[MpeNote], bpm: float, runs_on: bool, bend_range: float = 48.0) -> Held:
    """A phrase as one held note."""
    beat = bpm / 60  # beats per second
    s0, end = ns[0].start, ns[-1].end + (OVERLAP * beat if runs_on else 0)
    # the pitch in the middle: key tracking of the filter then fits best
    base = min({n.pitch for n in ns}, key=lambda q: (sum(abs(n.pitch - q) * n.duration for n in ns), q))
    far = max(abs(n.pitch - base) + n.vibrato / 100 for n in ns)
    if far > bend_range:
        raise ValueError(f"the phrase at beat {s0:g} needs a bend of {far:g} semitones, the range is {bend_range:g}: mark a note in it with phrase=true")
    glides = []
    for a, b in zip(ns, ns[1:]):
        if i := abs(b.pitch - a.pitch):
            d = min((.17 + .022 * i + (.05 if b.duration >= 3 * beat else 0)) * beat, .42 * beat, .55 * a.duration, .55 * b.duration)
            glides.append((b.start - .35 * d, b.start + .65 * d, a.pitch, b.pitch))
    keys = [(s0, .3 * ns[0].peak, .3 * ns[0].brightness)]  # no fall to zero between the notes
    for i, n in enumerate(ns):
        if i:
            keys.append((n.start, .92 * min(n.peak, ns[i - 1].peak), .95 * min(n.brightness, ns[i - 1].brightness)))
        keys.append((n.start + (.45 if n.duration > 1.5 * beat else .5) * n.duration, n.peak, n.brightness))
    keys += [(end, .45 * ns[-1].peak, .5 * ns[-1].brightness), (end + beat, .3 * ns[-1].peak, .3 * ns[-1].brightness)]
    at = [k[0] for k in keys]
    first = [n.start for n in ns]

    def lane(t: float, k: int) -> float:
        i = min(max(bisect_right(at, t) - 1, 0), len(keys) - 2)
        a, b = keys[i], keys[i + 1]
        return a[k] + (b[k] - a[k]) * _smooth((t - a[0]) / (b[0] - a[0]))

    def pitch(t: float) -> float:
        p = float(ns[0].pitch)
        for a, z, u, v in glides:
            if t >= a:
                p = u + (v - u) * _smooth((t - a) / (z - a))
        n = ns[max(bisect_right(first, t) - 1, 0)]
        if n.vibrato and n.start <= t < n.end:
            x, s = (t - n.start) / n.duration, t / beat
            p += n.vibrato / 100 * _smooth((x - .3) / .4) * _smooth((1 - x) / .15) * math.sin(2 * math.pi * 4.8 * s + .5 * math.sin(2 * math.pi * .4 * s))
        return p
    pts, t = [], s0
    while t <= end + (RELEASE - .1) * beat:
        pts.append((t, pitch(t) - base, lane(t, 1), lane(t, 2)))
        t += (FINE if any(a - .02 <= t <= z + .02 for a, z, *_ in glides) else COARSE) * beat
    return Held(base, s0, end, tuple(pts), tuple(ns), tuple((z - a) / beat for a, z, *_ in glides))


def build(notes: Sequence[MpeNote], bpm: float, legato: bool = True, longest: float = 16.0, bend_range: float = 48.0) -> list[Held]:
    ps = phrases(notes, bpm, longest) if legato else [[n] for n in notes]
    beat = bpm / 60
    out = []
    for p in ps:
        on = legato and any(q[0].voice == p[0].voice and 0 <= q[0].start - p[-1].end <= .05 * beat for q in ps if q is not p)
        out.append(hold(p, bpm, on, bend_range))
    return sorted(out, key=lambda h: (h.start, h.pitch))


def write(path: Path, held: Sequence[Held], name: str, bpm: float, meter: int = 4, bend_range: float = 48.0, velocity: int = 70) -> dict:
    """Beat 0 of the file is bar 1. Each held note takes the member channel (2-16) that has been silent longest."""
    beat = bpm / 60
    free = {c: -1e9 for c in range(2, 17)}
    ev = []
    for h in held:
        ch = min(free, key=lambda c: (free[c], c))
        if free[ch] > h.start - .02 * beat:
            raise ValueError(f"more than 15 notes at once around beat {h.start:g}")
        free[ch] = h.end + RELEASE * beat
        last: dict[str, int] = {}
        for i, (t, b, p, y) in enumerate(h.points):
            when = max(0.0, t - .02 * beat) if i == 0 else t  # pitch and pressure stand before the note begins
            for k, v in (("b", round(max(-1.0, min(1.0, b / bend_range)) * 8191)), ("p", round(min(1.0, p) * 127)), ("y", round(min(1.0, max(0.0, y)) * 127))):
                if last.get(k) != v:
                    last[k] = v
                    m = (mido.Message("pitchwheel", channel=ch - 1, pitch=v) if k == "b" else mido.Message("aftertouch", channel=ch - 1, value=v) if k == "p"
                         else mido.Message("control_change", channel=ch - 1, control=74, value=v))
                    ev.append((when, 0, m))
        ev += [(h.start, 1, mido.Message("note_on", channel=ch - 1, note=h.pitch, velocity=velocity)), (h.end, -1, mido.Message("note_off", channel=ch - 1, note=h.pitch, velocity=40))]
    head = mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)), mido.MetaMessage("time_signature", numerator=meter, denominator=4)])
    body, now = mido.MidiTrack([mido.MetaMessage("track_name", name=name)]), 0
    for t, _, m in sorted(ev, key=lambda e: (round(e[0] * TPB), e[1])):
        tick = max(now, round(t * TPB))
        body.append(m.copy(time=tick - now))
        now = tick
    f = mido.MidiFile(type=1, ticks_per_beat=TPB)
    f.tracks += [head, body]
    f.save(path)
    return {"held_notes": len(held), "events": len(ev), "channels": sorted({m.channel + 1 for _, _, m in ev})}


def read(path: Path, track: str | None = None) -> dict | None:
    """{holds: [[channel, pitch, start, end]], bend: {channel: [(beat, -1..1)]}, pressure: n, brightness: n}; None when the track is not in the file. track=None: the whole file."""
    m = mido.MidiFile(path)
    out = {"holds": [], "bend": {}, "pressure": 0, "brightness": 0}
    found = False
    for tr in m.tracks:
        if track is not None and not any(x.type == "track_name" and x.name.strip() == track for x in tr):
            continue
        found = True
        now, on = 0, {}
        for x in tr:
            now += x.time
            t = now / m.ticks_per_beat
            if x.type == "pitchwheel":
                out["bend"].setdefault(x.channel, []).append((t, x.pitch / 8191))
            elif x.type in ("aftertouch", "polytouch"):
                out["pressure"] += 1
            elif x.type == "control_change" and x.control == 74:
                out["brightness"] += 1
            elif x.type == "note_on" and x.velocity:
                on.setdefault((x.channel, x.note), []).append(t)
            elif x.type in ("note_off", "note_on") and on.get((x.channel, x.note)):
                out["holds"].append([x.channel, x.note, on[x.channel, x.note].pop(0), t])
    out["holds"].sort(key=lambda h: h[2])
    return out if found else None


def check(got: dict, held: Sequence[Held], bend_range: float = 48.0) -> dict:
    """Is every written note there at its pitch? The pitch counts as sounding: held note plus bend of its channel."""
    def sounding(t: float) -> list[float]:
        r = []
        for ch, p, a, z in got["holds"]:
            if a - 1e-3 <= t <= z + 1e-3:
                b = got["bend"].get(ch, [])
                i = bisect_right(b, (t, 9.0)) - 1
                r.append(p + (b[i][1] * bend_range if i >= 0 else 0))
        return r
    wrong = []
    for h in held:
        for n in h.written:
            t = n.start + .6 * n.duration
            s = sounding(t)
            if not s or min(abs(q - n.pitch) for q in s) > .3 + n.vibrato / 100:
                wrong.append({"beat": round(n.start, 3), "pitch": n.pitch, "sounding": [round(q, 1) for q in s]})
    want = [(h.pitch, h.start, h.end) for h in held]
    left = [(p, a, z) for _, p, a, z in got["holds"]]
    for w in want:
        hit = next((g for g in left if g[0] == w[0] and abs(g[1] - w[1]) < .03 and abs(g[2] - w[2]) < .06), None)
        if hit:
            left.remove(hit)
    same = len(got["holds"]) == len(want) and not left
    return {"exact": not wrong and same, "written_notes": sum(len(h.written) for h in held), "wrong_pitch": wrong[:20], "held_notes": [len(want), len(got["holds"])],
            "bends": sum(map(len, got["bend"].values())), "pressure": got["pressure"], "brightness": got["brightness"]}


def steps_ru(track: str, held: Sequence[Held], meter: int, bend_range: float) -> str:
    rows = "\n".join(f"| {h.start / meter + 1:.2f} | {h.end - h.start:.1f} | {len(h.written)} | {min(p[1] for p in h.points):+.1f}..{max(p[1] for p in h.points):+.1f} |" for h in held)
    return f"""# MPE-партия «{track}»: шаги в Cubase

1. Инструмент: режим MPE включён, диапазон Pitch Bend **{bend_range:g}** полутонов. У дорожки MIDI-канал **Any**.
2. Курсор на такт 1, File > Import > MIDI File, `Part.mid`, вопрос о новом проекте: **No**. Файл отсчитан от такта 1, партия сама встаёт на свои такты.
3. Партию с новой дорожки перенести на дорожку инструмента (вырезать и вставить на то же место), пустую дорожку удалить.
4. Каждая фраза играется одной длинной нотой, мелодия лежит в кривых Pitch Bend. В редакторе видны только длинные ноты: это не ошибка.
5. Атака теперь слышна только в начале фразы, поэтому её можно сделать медленной (0,3-0,5 с).
6. Проверить `mpe_check`, затем экспортировать дорожку и измерить `sound_check_attacks`.

| Такт | Долей | Нот внутри | Бенд, полутонов |
|---|---|---|---|
{rows}
"""
