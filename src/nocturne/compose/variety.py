"""Variety: other forms, other harmonic rhythm, and harmony that does not repeat older pieces.

Harmony is compared without its key: a progression moved to another centre is the same progression. The unit is the cell, three chords in a row
as (colour, step, colour, step, colour); m7 and m are one colour, a held or repeated chord counts once.
"""
from __future__ import annotations

import math
import random
from difflib import SequenceMatcher
from typing import Iterable, Sequence

from ..theory.core import CHORD_TEMPLATES, note_name

Prog = Sequence[tuple[int, str]]  # (root pitch class, quality)


def fresh_seed() -> int:
    return random.SystemRandom().randrange(1, 1_000_000)


# ------------------------------------------------------------------------------------------------ harmony without its key
def _colour(q: str) -> str:
    t = set(CHORD_TEMPLATES.get(q, (0, 7)))
    if {0, 1, 2} <= t:
        return "cluster"
    if 3 in t:
        return "min" if 7 in t else "dim"
    if 4 in t:
        return "maj" if 7 in t else "aug"
    return "open"


COLOUR = {q: _colour(q) for q in CHORD_TEMPLATES}


def colour(q: str) -> str:
    return COLOUR.get(q, "open")


def merged(chords: Prog) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    for r, q in chords:
        if not out or (out[-1][0], colour(out[-1][1])) != (r % 12, colour(q)):
            out.append((r % 12, q))
    return out


def cell(*c: tuple[int, str]) -> tuple:
    """Two or three neighbouring chords, without the key."""
    out: list = [colour(c[0][1])]
    for a, b in zip(c, c[1:]):
        out += [(b[0] - a[0]) % 12, colour(b[1])]
    return tuple(out)


def cells(chords: Prog, n: int = 3) -> set[tuple]:
    m = merged(chords)
    return {cell(*m[i:i + n]) for i in range(len(m) - n + 1)}


def _section_cells(sections: Iterable[Prog]) -> set[tuple]:
    """Threes; a section of two chords counts with its pair."""
    out: set[tuple] = set()
    for s in sections:
        out |= cells(s, 3) or cells(s, 2)
    return out


def symbols(chords: Prog) -> list[str]:
    return [note_name(r, False, False) + q for r, q in chords]


class HarmonyHistory:
    """What older pieces used. old: [{key, title, harmony: [[(root, quality), ...] per section], ...}]"""

    def __init__(self, old: Sequence[dict]):
        self.old = list(old)
        self.count: dict[tuple, int] = {}
        for o in self.old:
            for c in set().union(*[cells(s, k) for s in o["harmony"] for k in (2, 3)] or [set()]):
                self.count[c] = self.count.get(c, 0) + 1

    def weight(self, c: tuple) -> float:
        return {0: 0.0, 1: .6, 2: .8}.get(self.count.get(c, 0), 1.0)

    def penalty(self, path: Prog, new: tuple[int, str]) -> float:
        """For the search: how worn the turn is that this chord would complete. path: the merged chords before it."""
        if not path or (path[-1][0], colour(path[-1][1])) == (new[0], colour(new[1])):
            return 0.0
        p = .15 * self.weight(cell(path[-1], new))
        return p + (.9 * self.weight(cell(path[-2], path[-1], new)) if len(path) > 1 else 0.0)

    def overlap(self, sections: Sequence[Prog]) -> float:
        """0 = no turn of three chords occurs in an older piece, 1 = all of them do."""
        own = _section_cells(sections)
        return round(sum(c in self.count for c in own) / len(own), 3) if own else 0.0

    def repeats(self, sections: Sequence[tuple[str, Prog]], shortest: int = 3, limit: int = 12) -> list[dict]:
        """Longest chain of chords per section that an older piece has too, in whatever key."""
        out = []
        for name, prog in sections:
            m, best = merged(prog), None
            for o in self.old:
                for os_ in o["harmony"]:
                    k, i, j = _common(m, merged(os_))
                    if k >= shortest and (best is None or k > best[0]):
                        best = (k, i, j, o, merged(os_))
            if best:
                k, i, j, o, other = best
                out.append({"section": name, "chords_in_a_row": k, "of": len(m), "here": symbols(m[i:i + k]), "older_piece": o["title"], "there": symbols(other[j:j + k]), "same_key": m[i][0] == other[j][0]})
        return sorted(out, key=lambda x: -x["chords_in_a_row"])[:limit]


def _common(a: Prog, b: Prog) -> tuple[int, int, int]:
    """Longest common chain: length in chords, place in a, place in b."""
    best = (0, 0, 0)
    prev: list[int] = [0] * (len(b) + 1)
    for i in range(len(a)):
        cur = [0] * (len(b) + 1)
        for j in range(len(b)):
            if colour(a[i][1]) == colour(b[j][1]):
                goes_on = i and j and (a[i][0] - a[i - 1][0] - b[j][0] + b[j - 1][0]) % 12 == 0
                cur[j + 1] = prev[j] + 1 if goes_on and prev[j] else 1
                if cur[j + 1] > best[0]:
                    best = (cur[j + 1], i - cur[j + 1] + 1, j - cur[j + 1] + 1)
        prev = cur
    return best


# ------------------------------------------------------------------------------------------------ features of a whole piece
def features(prj) -> dict:
    """What makes two pieces alike. Harmony of a modulation path comes from a formula and is left out."""
    blocks = [b for b in prj.blocks if b.harmony]
    har = [[(h.root_pc, h.quality) for h in b.harmony if h.function != "modulation"] for b in blocks]
    if not har and prj.harmony:
        har = [[(h.root_pc, h.quality) for h in prj.harmony if h.function != "modulation"]]
    mel: set[tuple] = set()
    for t in prj.tracks:
        if t.role == "lead":
            for c in t.clips:
                ps = [n.pitch for n in sorted(c.notes, key=lambda n: (n.start, n.pitch))]
                iv = [b - a for a, b in zip(ps, ps[1:])]
                mel |= {tuple(iv[i:i + 4]) for i in range(len(iv) - 3)}
    first = prj.blocks[0] if prj.blocks else None
    home = first.tonal_center if first and first.tonal_center is not None else 0
    role = {t.id: t.role for t in prj.tracks}
    return {"home": [home, first.mode or ""] if first else None, "harmony": har, "melody": sorted(mel)[:400],
            "form": [[b.function, round((b.end - b.start) / max(1, b.meter[0]))] for b in prj.blocks],
            "scales": sorted({(((b.tonal_center or 0) - home) % 12, b.mode or "") for b in prj.blocks}),
            "scoring": [sorted({role.get(i, "") for i in b.instrumentation} - {"harmony_guide", ""}) for b in prj.blocks]}


def _far(a: set, b: set) -> float:
    return 1 - len(a & b) / len(a | b) if a | b else 0.0


def distance(a: dict, b: dict) -> float:
    """0 = alike, 1 = nothing in common. Harmony weighs most."""
    form = 1 - SequenceMatcher(None, [tuple(x) for x in a["form"]], [tuple(x) for x in b["form"]], autojunk=False).ratio()
    score = 1 - SequenceMatcher(None, [tuple(x) for x in a["scoring"]], [tuple(x) for x in b["scoring"]], autojunk=False).ratio()
    return round(.5 * _far(_section_cells(a["harmony"]), _section_cells(b["harmony"])) + .2 * form + .15 * _far({tuple(x) for x in a["melody"]}, {tuple(x) for x in b["melody"]})
                 + .08 * score + .07 * _far({tuple(x) for x in a["scales"]}, {tuple(x) for x in b["scales"]}), 3)


def choose_home(modes: dict[str, float], boldness: float, rng: random.Random, recent: Sequence[Sequence] = (), root: int | None = None, mode: str | None = None) -> tuple[int, str]:
    """Key and mode where the user gave none. recent: [root, mode] of earlier pieces, the latest first; what was used lately comes seldom. modes: weights of the style, flatter with more boldness."""
    worn_root: dict[int, float] = {}
    worn_mode: dict[str, float] = {}
    for age, (r, m) in enumerate(recent):
        w = 1 / (1 + .5 * age)
        worn_root[r % 12], worn_mode[m] = worn_root.get(r % 12, 0) + w, worn_mode.get(m, 0) + w
    if root is None:
        root = rng.choices(range(12), [1 / (1 + 4 * worn_root.get(r, 0)) for r in range(12)])[0]
    if mode is None:
        names = list(modes)
        mode = rng.choices(names, [modes[m] ** (1 - .8 * boldness) / (1 + 2 * worn_mode.get(m, 0)) for m in names])[0]
    return root, mode


def nearest(f: dict, old: Sequence[dict]) -> tuple[float, str] | None:
    return min(((distance(f, o), o["title"]) for o in old if o.get("form")), default=None)


def pick_different(items: Sequence[tuple[float, dict]], count: int) -> list[int]:
    """items: (how much it repeats, features). The freshest first, then always the one farthest from those taken."""
    if not items:
        return []
    left = list(range(len(items)))
    taken = [min(left, key=lambda i: items[i][0])]
    left.remove(taken[0])
    while left and len(taken) < count:
        homes = [items[t][1].get("home") or [None, None] for t in taken]

        def worth(i: int) -> float:
            h = items[i][1].get("home") or [None, None]
            return min(distance(items[i][1], items[t][1]) for t in taken) - .6 * items[i][0] - .3 * any(h[0] == x[0] for x in homes) - .3 * any(h[1] == x[1] for x in homes)
        i = max(left, key=worth)
        taken.append(i)
        left.remove(i)
    return taken


# ------------------------------------------------------------------------------------------------ form
FILLERS = ["interlude", "variation", "breakdown", "theme_b", "development", "atmosphere"]
RHYTHMS = [[1], [3, 1], [1, 3], [2, 1, 1], [1, 1, 2], [2, 3, 3], [3, 3, 2], [1, 2, 1, 4]]  # lengths of chords, in units
DRONES = ["fifth", "octave", "restrike", "follow", "late"]
BASSES = {"dark_berlin_school": ["berlin_sequence", "ostinato", "arpeggiated", "root_fifth", "pedal"], "dark_synthwave": ["synthwave", "ostinato", "root_fifth", "arpeggiated"],
          "darkwave": ["synthwave", "ostinato", "root_fifth", "modal_walk"], "dungeon_synth": ["root", "root_fifth", "modal_walk", "pedal"], "dark_cinematic": ["root_fifth", "root", "ostinato", "pedal"]}


def lengths(total: int, weights: Sequence[float]) -> list[int]:
    """Bars per section: whole fours (twos in a short piece), exactly the total."""
    n = len(weights)
    unit = 4 if total >= 4 * n * 1.5 else 2 if total >= 2 * n else 1
    units = total // unit
    if units < n:
        raise ValueError(f"{total} bars are too few for {n} sections")
    out, w = [1] * n, sum(weights)
    want = [units * x / w for x in weights]
    for _ in range(units - n):
        i = max(range(n), key=lambda i: want[i] - out[i])
        out[i] += 1
    out = [x * unit for x in out]
    out[-1] += total - sum(out)
    return out


def harmonic_slots(length: float, meter: int, st, rng: random.Random) -> list[tuple[float, float]]:
    lo, hi = st.harmonic_rhythm_bars
    unit = rng.choice([u for u in (.5, 1, 2, 4, 8) if lo / 2 <= u <= max(lo, hi / 2)] or [lo]) * meter
    pattern = rng.choice(RHYTHMS)
    while unit > meter / 2 and length / (unit * sum(pattern) / len(pattern)) < 3:  # less than three chords is no progression
        unit /= 2
    out, t, i = [], 0.0, 0
    while t < length - 1e-6:
        d = min(unit * pattern[i % len(pattern)], length - t)
        out.append((round(t, 6), round(d, 6)))
        t, i = t + d, i + 1
    if len(out) > 1 and out[-1][1] < meter / 2:  # no crumb at the end
        a, d = out.pop()
        out[-1] = (out[-1][0], round(a + d - out[-1][0], 6))
    return out


def vary_plan(plan: list[dict], *, given: bool, st, base_style: str, bars: int, roles: Sequence[str], root: int, mode: str, mode_given: bool, rng: random.Random, boldness: float,
              intensity_of: dict[str, float], thresholds: dict[str, float]) -> list[dict]:
    """Another form out of the same style. What the user gave stays: sections, their bars, modes, intensity and instruments are only filled in where they are missing."""
    b = max(0.0, min(1.0, boldness))
    plan = [dict(s) for s in plan]
    if not given:
        names = [s["function"] for s in plan]
        most = max(2, bars // 4)
        for _ in range(1 + round(3 * b)):
            mid = range(1, len(names) - 1)
            what = rng.choice(["swap", "add", "drop", "none"] if b < .3 else ["swap", "add", "drop", "climax"])
            if what == "swap" and len(mid) > 1:
                i = rng.choice(mid[:-1])
                names[i], names[i + 1] = names[i + 1], names[i]
            elif what == "add" and len(names) < most:
                i = rng.choice(range(1, len(names)))
                new = rng.choice([f for f in FILLERS if f != names[i - 1] and f != names[min(i, len(names) - 1)]])
                names.insert(i, new)
            elif what == "drop" and len(mid) > 2:
                names.pop(rng.choice(mid))
            elif what == "climax" and "climax" in names and len(mid) > 1:
                names.remove("climax")
                names.insert(rng.choice(range(1, len(names))), "climax")
        if len(names) > 3 and rng.random() < .3 * b and names[0] == "intro":
            names.pop(0)  # it simply begins
        if len(names) > 3 and rng.random() < .2 * b and names[-1] == "outro":
            names.pop()  # and it breaks off
        while len(names) > most:
            names.pop(rng.choice(range(1, len(names) - 1)) if len(names) > 2 else 0)
        weights = [math.exp(rng.gauss(0, .7 * b)) * (.7 if n in ("intro", "outro") else 1) for n in names]
        plan, seen = [], {}
        for n, k in zip(names, lengths(bars, weights)):
            seen[n] = seen.get(n, 0) + 1
            plan.append({"name": n.replace("_", " ").title() + (f" {seen[n]}" if seen[n] > 1 else ""), "function": n, "bars": k})
        for i, s in enumerate(plan):
            x = intensity_of.get(s["function"], .5) + rng.gauss(0, .2 * b)
            s["intensity"] = round(max(.8 if s["function"] == "climax" else .1, min(1.0, x)), 2)
            on = [r for r in roles if s["intensity"] >= thresholds.get(r, .5)]
            if s["function"] != "climax" and rng.random() < .8 * b:
                loose = [r for r in on if r not in ("pad", "drone")]
                absent = [r for r in roles if r not in on]
                if loose and (len(on) > 2 and rng.random() < .6 or not absent):
                    on.remove(rng.choice(loose))
                elif absent:
                    on.append(rng.choice(absent))
            if on and any(r in on for r in ("pad", "drone", "bass", "sequence", "arp")):
                s["instruments"] = on
            if 0 < i < len(plan) - 1 and rng.random() < .45 * b:
                others = [m for m in st.modes if m != mode]
                if others and not mode_given and rng.random() < .6:
                    s["mode"] = rng.choices(others, [st.modes[m] for m in others])[0]
                else:
                    s["root"] = (root + rng.choice([5, 7, 3, 8, 1, 10, 6] if b > .6 else [5, 7, 3, 8])) % 12
    kinds = BASSES.get(base_style, ["pedal", "root", "root_fifth", "modal_walk"])
    main = kinds[0] if rng.random() > b else rng.choice(kinds)
    drone = DRONES[0] if rng.random() > b + .2 else rng.choice(DRONES)
    for s in plan:
        s.setdefault("bass_kind", main if rng.random() > .4 * b else rng.choice(kinds))
        s.setdefault("drone_kind", drone if rng.random() > .4 * b else rng.choice(DRONES))
        s.setdefault("steps", rng.choice([16, 16, 12] if b < .3 else [16, 12, 14, 10, 9, 7, 11]))
    return plan
