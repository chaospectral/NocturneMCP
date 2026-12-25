"""One-voice parts as pattern events of Cubase's Melodic Pattern Sequencer: the plan, the order of work in the editor, and the proof.

Measured in Cubase Pro 16.0.5 on 2026-12-24, these facts shape the code:
* no interface of Cubase makes, names, scales or places a pattern: that is mouse work in the Pattern Editor. But with Step Input and
  'Record Note On Velocity' on, notes that arrive over MIDI fill the steps with exact pitch and velocity; a rest is the command Navigate > Right;
* a step cannot sound longer than itself. A longer note is a run of tied steps: in Step Input the key is held while the cursor moves right; by hand
  steps of one pitch are joined with Edit > Tie, which keeps the velocity of the first step. Its gate shortens only the last of its steps;
* choosing a root note TRANSPOSES the steps that are there by its distance from C, choosing a scale moves foreign notes into it.
  So both belong into the empty pattern; afterwards only: root while the scale is 'No Scale', Pitch > Note down as often as the root is above C, the scale last;
* triplet resolutions (1/4T, 1/8T, 1/16T) work like the straight ones; one pattern has one resolution, so a part that changes its speed is cut there;
* root and scale are kept per pattern, at most 128 steps; with Link on another resolution keeps the length; a new pattern takes steps, resolution, root and scale from the last one;
* the editor follows the selected event and track: after a check it showed the first pattern, with Step Input off, and the next notes were entered nowhere;
* Cubase writes placed pattern events into its MIDI file like any other part: this is the proof (check).

Nothing here touches Cubase."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any, Sequence

from .compose import cubase_rules
from .scaler import midi_io
from .theory.core import Note, mode_intervals, pc as to_pc

MAX_STEPS = 128
# beats of a step. Straight note values first, then triplets; the coarsest that fits is taken: fewer steps, fewer ties
RESOLUTIONS = {**{f"1/{r}": 4 / r for r in (2, 4, 8, 16, 32)}, **{f"1/{r}T": 8 / 3 / r for r in (4, 8, 16)}}
GRID = .02  # beats a note may lie beside its step
MIN_GATE = .25  # a shorter note gets a finer resolution
EPS = 1e-6
_LABELS = {v: k for k, v in reversed(cubase_rules.CUBASE_SCALE.items())}  # Cubase's name -> mode


def scale(root: Any, name: str) -> dict:
    """Root and scale as Cubase shows them. `name` is Cubase's label or a mode of Nocturne; a mode that Cubase has no name for is refused, not guessed."""
    mode = _LABELS.get(name) or next((m for lab, m in _LABELS.items() if lab.lower() == str(name).lower()), None) or str(name).lower().replace(" ", "_")
    if mode not in cubase_rules.CUBASE_SCALE:
        raise ValueError(f"no scale '{name}' that Nocturne knows in Cubase; known: {sorted(_LABELS)}")
    r = to_pc(root)
    return {"root": cubase_rules.PC_NAMES_SHARP[r], "scale": cubase_rules.CUBASE_SCALE[mode], "pcs": sorted((r + i) % 12 for i in mode_intervals(mode))}


def spans(chords: Sequence[dict], parts: Sequence[dict], scales: Sequence[dict]) -> list[dict]:
    """One pattern per chord, cut at the parts and at a change of scale: a pattern has one root and one scale, and a part of the Arranger Track takes its patterns along.
    Everything in beats: chords {start, end, chord}, parts {start, end, letter}, scales {start, end, root, scale}."""
    if not chords:
        raise ValueError("no chords: the patterns are cut and named by them")
    cuts = {round(x[k], 6) for x in [*parts, *scales] for k in ("start", "end")}
    out, count = [], Counter()
    for c in sorted(chords, key=lambda c: c["start"]):
        xs = [c["start"], *sorted(x for x in cuts if c["start"] + EPS < x < c["end"] - EPS), c["end"]]
        for a, z in zip(xs, xs[1:]):
            part = next((p for p in parts if p["start"] - EPS <= a < p["end"] - EPS), None)
            sc = next((s for s in scales if s["start"] - EPS <= a < s["end"] - EPS), None)
            letter = part["letter"] if part else "P"
            count[letter] += 1
            out.append({"name": f"{letter}{count[letter]} {c['chord']}", "start": a, "end": z, "chord": c["chord"], **(scale(sc["root"], sc["scale"]) if sc else {"root": None, "scale": None, "pcs": []})})
    return out


def _fits(notes: Sequence[Note], start: float, length: float, step: float) -> tuple[bool, bool]:
    """(every note begins on a step and the pattern is short enough, no note is much shorter than a step)"""
    n = length / step
    on = abs(n - round(n)) < EPS and 1 <= round(n) <= MAX_STEPS and all(abs((x.start - start) / step - round((x.start - start) / step)) * step <= GRID for x in notes)
    return on, on and all(x.duration / step >= MIN_GATE for x in notes)


def _length(size: int, gate: int) -> float:
    return size - 1 + gate / 100


def _pattern(span: dict, notes: list[Note]) -> dict:
    a, length = span["start"], span["end"] - span["start"]
    fit = {r: _fits(notes, a, length, s) for r, s in RESOLUTIONS.items()}
    res = next((r for r in RESOLUTIONS if fit[r][1]), None) or next((r for r in ("1/32", "1/16", "1/8", "1/4", "1/2", "1/16T", "1/8T", "1/4T") if fit[r][0]), None)
    if res is None:
        raise ValueError(f"'{span['name']}': the notes do not lie on straight or triplet steps of one length (down to 1/32 or 1/16T) with {MAX_STEPS} steps or fewer; quantise the part, or cut it where the speed changes (chords)")
    step = RESOLUTIONS[res]
    n = round(length / step)
    steps: list[dict | None] = [None] * n
    changed = []
    for i, x in enumerate(notes):
        k = round((x.start - a) / step)
        room = (round((notes[i + 1].start - a) / step) if i + 1 < len(notes) else n) - k
        if room < 1:
            raise ValueError(f"'{span['name']}': two notes on step {k + 1}. A monophonic pattern holds one voice")
        d = x.duration / step
        size = min(room, max(1, math.ceil(d - .02)))
        gate = min(100, max(1, round((d - size + 1) * 100)))
        real = _length(size, gate) * step
        if abs(real - x.duration) > .03:
            changed.append({"step": k + 1, "beats_wanted": round(x.duration, 3), "beats_in_pattern": round(real, 3)})
        steps[k] = {"pitch": x.pitch, "velocity": x.velocity, "gate": gate, "steps": size}
    played = [s for s in steps if s]
    usual = Counter(s["gate"] for s in played).most_common(1)[0][0] if played else 100
    outside = sorted({s["pitch"] for s in played if span["pcs"] and s["pitch"] % 12 not in span["pcs"]})
    return {**{k: span[k] for k in ("name", "start", "end", "chord", "root", "scale")}, "resolution": res, "step_beats": step, "count": n, "steps": steps, "gate": usual,
            "gate_exceptions": {i + 1: s["gate"] for i, s in enumerate(steps) if s and s["gate"] != usual}, "ties": [[i + 1, i + s["steps"]] for i, s in enumerate(steps) if s and s["steps"] > 1],
            "outside_scale": outside, "lengths_changed": changed}


def plan(notes: Sequence[Note], where: Sequence[dict]) -> dict:
    """The part as patterns. A span longer than 128 steps is halved; a span without notes gets no pattern; equal patterns are named, so that one can be placed twice."""
    ns = sorted(notes, key=lambda n: (n.start, n.pitch))
    out: list[dict] = []
    lost = [n for n in ns if not any(s["start"] - GRID <= n.start < s["end"] - GRID for s in where)]
    if lost:
        raise ValueError(f"{len(lost)} notes lie outside the chords given, the first at beat {lost[0].start:g}")
    todo = [dict(s) for s in where]
    while todo:
        s = todo.pop(0)
        mine = [n for n in ns if s["start"] - GRID <= n.start < s["end"] - GRID]
        if not mine:
            continue
        over = next((n for n in mine if n.end > s["end"] + .05), None)
        if over:
            raise ValueError(f"the note at beat {over.start:g} sounds beyond the end of pattern '{s['name']}': cut the part at the chords and parts first")
        try:
            out.append(_pattern(s, mine))
        except ValueError:
            half = (s["start"] + s["end"]) / 2
            if abs(half - round(half)) > EPS or s["end"] - s["start"] <= 4 or any(n.start < half - GRID and n.end > half + .05 for n in mine):
                raise
            todo[:0] = [{**s, "name": s["name"] + " a", "end": half}, {**s, "name": s["name"] + " b", "start": half}]
    seen: dict[str, str] = {}
    for p in out:
        key = repr((p["root"], p["scale"], p["resolution"], p["steps"]))
        if key in seen:
            p["same_as"] = seen[key]
        seen.setdefault(key, p["name"])
    return {"patterns": out, "notes": len(ns)}


def sounding(p: dict) -> list[Note]:
    """What the placed pattern plays."""
    return [Note(s["pitch"], p["start"] + i * p["step_beats"], _length(s["steps"], s["gate"]) * p["step_beats"], s["velocity"]) for i, s in enumerate(p["steps"]) if s]


def entry(p: dict, first: int = 1, last: int | None = None) -> list[list[int] | None]:
    """What Step Input gets from step `first` on: [pitch, velocity, steps] for a note, null for a rest of one step. Rests behind the last note are left out: the steps are empty already."""
    if within := next((x for x in p["ties"] if x[0] < first <= x[1]), None):
        raise ValueError(f"step {first} lies within the long note of steps {within[0]}-{within[1]}: begin at step {within[0]}")
    out: list[list[int] | None] = []
    i, end = first - 1, last or p["count"]
    while i < end:
        s = p["steps"][i]
        out.append([s["pitch"], s["velocity"], s["steps"]] if s else None)
        i += s["steps"] if s else 1
    while out and out[-1] is None:
        out.pop()
    return out


def _moved(want: Sequence[Note], got: Sequence[Note]) -> list[list]:
    """[beat, planned pitch, pitch in Cubase] where another pitch sounds at the right time."""
    at = {round(g.start * 32): g.pitch for g in got}
    return [[round(n.start, 3), n.pitch, at[round(n.start * 32)]] for n in want if at.get(round(n.start * 32), n.pitch) != n.pitch]


def check(patterns: Sequence[dict], got: Sequence[Note]) -> dict:
    """Every pattern against what Cubase plays at its place, and what else is on the track."""
    out, seen = [], []
    for p in patterns:
        here = [g for g in got if p["start"] - GRID <= g.start < p["end"] - GRID]
        seen += here
        want = sounding(p)
        c = midi_io.compare(want, here)
        row = {"name": p["name"], **c}
        if moved := _moved(want, here):
            row["pitch_moved"] = moved[:8]
            by = {g - w for _, w, g in moved}
            up = to_pc(p["root"]) if p["root"] else 0
            if len(moved) == len(want) and by == {up} and up:
                row["hint"] = f"the root note {p['root']} was chosen after the notes and carried them {up} semitones up: set 'No Scale', use Pitch > Note down {up} times, choose the scale again"
            elif len(moved) < len(want):
                row["hint"] = "single notes were moved into another scale: compare root and scale of this pattern with the plan"
        elif not here and want:
            row["hint"] = "nothing sounds here: the pattern is not placed on the track, or the track is muted"
        out.append(row)
    stray = [g for g in got if not any(g is s for s in seen)]
    return {"exact": all(r["exact"] for r in out) and not stray, "patterns": out, "planned": sum(r["planned"] for r in out), "read": len(got), "notes_outside_the_patterns": len(stray)}


def _bar(beat: float, meter: int) -> str:
    return f"{beat / meter + 1:g}"


def steps_ru(track: str, patterns: Sequence[dict], meter: int = 4) -> str:
    """The way that was tried in Cubase 16 on 2026-12-24."""
    L = [f"# {track}: паттерны для Melodic Pattern Sequencer", "", "## Один раз",
         f"- Дорожка с инструментом «{track}», в инспекторе Event Type: **Pattern Event**. Открыть Pattern Editor, режим **Melodic**, **Mono**.",
         "- Тембр: длинные ноты должны держаться (Sustain усилителя и фильтра), громкость должна зависеть от силы нажатия. Проверить высоту: у басовых пресетов общая октава часто 32' или 16', написанной ноте соответствует 8'. Экспорт дорожки в аудио → `cubase_pattern_sound`.", "", "## Для каждого паттерна, в этом порядке",
         "1. «+» (новый паттерн), число шагов и Resolution по таблице. При включённом Link смена Resolution сохраняет длину.",
         "2. **Root Note и Scale поставить, пока паттерн пуст.** Выбор Root Note сдвигает уже введённые ноты на расстояние от C (D: +2, F: +5).",
         "3. Включить Step Input и Record Note On Velocity, ввести ноты: `cubase_pattern_enter` или MIDI-клавиатура. Длинная нота: держать клавишу и шагать стрелкой вправо. Потом выключить Step Input.",
         "4. Посмотреть на имя паттерна: после `cubase_pattern_check` или щелчка по событию редактор может показывать другой, а Step Input быть выключен. Сравнить с таблицей: последний занятый шаг, длинные ноты. Связать шаги можно и вручную: выделить их (Step Selection Tool), Edit → **Tie**.", "5. Gate: провести мышью одну линию, затем исключения. У длинной ноты Gate укорачивает только последний шаг.",
         "6. Переименовать паттерн и перетащить его значок на дорожку (Snap: Bar). Перед выбором следующего паттерна снять выделение с события, иначе у него сменится паттерн.", "",
         "Лад уже после нот: Scale «No Scale» → Root Note → Pitch, Note down столько раз, на сколько полутонов Root выше C → Scale.", "",
         "| Паттерн | Такты | Шаги | Resolution | Root | Scale | Gate | Длинные ноты (шаги) |", "|---|---|---|---|---|---|---|---|"]
    for p in patterns:
        a, z = _bar(p["start"], meter), _bar(p["end"] - meter, meter)
        ties = " ".join(f"{x}–{y}" for x, y in p["ties"])
        L.append(f"| {p['name']}{' (как ' + p['same_as'] + ')' if 'same_as' in p else ''} | {a if p['end'] - p['start'] <= meter else a + '–' + z} | {p['count']} | {p['resolution']} | {p['root'] or '—'} | {p['scale'] or '—'} | "
                 f"{p['gate']} %{'; ' + ', '.join(f'шаг {k}: {v} %' for k, v in p['gate_exceptions'].items()) if p['gate_exceptions'] else ''} | {ties or '—'} |")
    return "\n".join([*L, "", "Проверка: `cubase_pattern_check`. Cubase пишет свой MIDI-файл, каждый паттерн сравнивается нота за нотой.", ""])
