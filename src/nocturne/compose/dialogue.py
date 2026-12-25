"""One melody as a talk between two instruments: turns, legato inside a turn, crossfades where the voices change.

From the work on a song (2026-12-25). Three things made the talk sound sung and not cut: the notes of a turn overlap a little (a mono instrument then glides instead of striking),
the first note of a turn carries its strongest velocity (a legato synthesizer keeps the level of the note that was struck), and the voice that enters begins earlier than written, while the other
one still fades. A slow attack alone left a hole at the joint."""
from __future__ import annotations

from typing import Sequence

from ..theory.core import Note

VOICES = ("question", "answer")
TOUCH = .05     # beats between two notes that count as end to end
OVERLAP = .12   # beats a note runs into the next one of its turn
SHORT = 1e-3


def turns_of(notes: Sequence[Note], given: Sequence[dict] | None = None, rest: float = 1.0, longest: float = 16.0) -> list[dict]:
    """[{start, voice, notes}]. given = [{start (beat), voice?}]; without it a turn ends at a rest, or after `longest` beats behind its longest note, and the voices take turns."""
    ns = sorted(notes, key=lambda n: n.start)
    if not ns:
        raise ValueError("the melody has no notes")
    bad = next((b for a, b in zip(ns, ns[1:]) if b.start - a.start < TOUCH or a.end > b.start + .5), None)  # a short overlap is played legato
    if bad:
        raise ValueError(f"two notes at once at beat {bad.start:g}: a dialogue needs a melody of one voice")
    if given:
        rows = sorted(given, key=lambda t: t["start"])
        for i, t in enumerate(rows):
            if t.get("voice", VOICES[0]) not in VOICES:
                raise ValueError(f"voice must be question or answer, not '{t['voice']}'")
            if not any(abs(n.start - t["start"]) < TOUCH for n in ns):
                raise ValueError(f"no note begins at beat {t['start']:g}: a turn starts with a note")
            if i and t["start"] - rows[i - 1]["start"] < SHORT:
                raise ValueError(f"two turns begin at beat {t['start']:g}")
        if ns[0].start < rows[0]["start"] - TOUCH:
            raise ValueError(f"the melody begins at beat {ns[0].start:g}, before the first turn")
        starts = [(t["start"], t.get("voice") or VOICES[i % 2]) for i, t in enumerate(rows)]
        out = [{"start": s, "voice": v, "notes": [n for n in ns if s - TOUCH <= n.start < (starts[i + 1][0] - TOUCH if i + 1 < len(starts) else float("inf"))]} for i, (s, v) in enumerate(starts)]
        return out
    groups: list[list[Note]] = [[]]
    for n in ns:
        if groups[-1] and n.start - groups[-1][-1].end >= rest - SHORT:
            groups.append([])
        groups[-1].append(n)
    cut: list[list[Note]] = []
    while groups:
        g = groups.pop(0)
        if g[-1].end - g[0].start > longest + SHORT and len(g) > 1:
            k = max(range(len(g) - 1), key=lambda i: (g[i].end - g[0].start <= longest, g[i].duration, i))  # behind the longest note that still fits
            groups[:0] = [g[:k + 1], g[k + 1:]]
        else:
            cut.append(g)
    return [{"start": g[0].start, "voice": VOICES[i % 2], "notes": g} for i, g in enumerate(cut)]


def compose(turns: Sequence[dict], crossfade: float = .5, soften: Sequence[str] = ("answer",), octaves: dict[str, int] | None = None) -> dict:
    """The two parts, with what was done at every joint. crossfade = beats that the voices in `soften` enter earlier than written; the end of the note stays."""
    parts: dict[str, list[Note]] = {v: [] for v in VOICES}
    joints, ends = [], dict.fromkeys(VOICES, 0.0)
    for i, t in enumerate(turns):
        v, ns = t["voice"], t["notes"]
        up = 12 * (octaves or {}).get(v, 0)
        line = []
        for a, b in zip(ns, [*ns[1:], None]):
            end = a.end if b is None else b.start + OVERLAP if abs(a.end - b.start) < TOUCH and a.pitch != b.pitch else min(a.end, b.start) if a.pitch == b.pitch else a.end
            line.append(Note(a.pitch + up, a.start, end - a.start, a.velocity))
        lead = 0.0
        if v in soften and (i or crossfade <= line[0].start):
            lead = max(0.0, min(crossfade, line[0].start - ends[v]))
        first = line[0]
        line[0] = Note(first.pitch, first.start - lead, first.duration + lead, max(n.velocity for n in line))
        if not all(0 <= n.pitch <= 127 for n in line):
            raise ValueError(f"the octave of the {v} leaves the range of MIDI")
        before = max((e for w, e in ends.items() if w != v), default=0.0)
        joints.append({"beat": first.start, "voice": v, "notes": len(line), "enters_earlier": round(lead, 3), "gap_to_other_voice": round(first.start - before, 3) if i else None})
        parts[v] += line
        ends[v] = line[-1].end
    return {"parts": parts, "joints": joints}


def rubs(parts: dict[str, Sequence[Note]], against: dict[str, Sequence[Note]], least: float = .5) -> list[dict]:
    """Minor seconds (and their octaves up to a minor ninth) with other voices that last longer than `least` beats."""
    out = []
    for v, ns in parts.items():
        for n in ns:
            for name, other in against.items():
                for m in other:
                    both = min(n.end, m.end) - max(n.start, m.start)
                    if both > least and abs(n.pitch - m.pitch) in (1, 13):
                        out.append({"voice": v, "beat": round(max(n.start, m.start), 3), "pitches": [n.pitch, m.pitch], "with": name, "beats": round(both, 2)})
    return out


def steps_ru(names: dict[str, str], joints: Sequence[dict], crossfade: float, meter: int) -> str:
    q, a = names["question"], names["answer"]
    L = [f"# Диалог: «{q}» и «{a}»", "", "## Перенос в Cubase", f"1. Сохраните проект под новым именем. Создайте две инструментальные дорожки: «{q}» и «{a}». Старую мелодию не удаляйте, а заглушите.",
         "2. File → Import → MIDI File: `Part.mid`, или запись через `midi_write_track` и `cubase_live_apply`.",
         "3. Если у дорожки в инспекторе (MIDI Modifiers) стоит Transpose, экспорт MIDI из Cubase его уже содержит, а импортируемые ноты он сдвинет ещё раз. Поставьте 0 или учтите сдвиг.", "", "## Тембры",
         "- Оба инструмента: один голос (Mono), легато без повторного запуска огибающей (Single Trigger). Тогда ноты реплики связаны.",
         f"- «{a}»: атака громкости и фильтра медленная, около 0,3–0,6 с. Первая нота реплики начинается на {crossfade:g} доли раньше, поэтому к сильной доле голос уже набирает громкость.",
         f"- «{q}»: затухание (Release) длиннее, чтобы он ещё звучал, когда вступает «{a}». Без этого на стыке будет дыра.", "- Два осциллятора в унисон с сильной основной частотой гасят друг друга: разведите их на октаву.", "", "## Проверка",
         "Экспортируйте обе дорожки в аудио (Multiple) и вызовите `sound_check_entries`: насколько резко вступает каждая реплика и нет ли провала на стыке.", "", "| Такт | Голос | Нот | Раньше на, доли |", "|---|---|---|---|"]
    L += [f"| {j['beat'] / meter + 1:g} | {names[j['voice']]} | {j['notes']} | {j['enters_earlier']:g} |" for j in joints]
    return "\n".join([*L, ""])
