"""Pieces that do not repeat: a memory of older harmony, several unlike drafts at once, and a check of what an older piece has too."""
from __future__ import annotations

import json
import random
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Optional

from .compose import variety
from .ir.model import Project
from .registry import op
from .service import NoteList

SCHEMA = """
CREATE TABLE IF NOT EXISTS composition_features(key TEXT PRIMARY KEY, title TEXT, source TEXT, stamp TEXT, data TEXT, ignored INTEGER DEFAULT 0, created REAL);
"""
SONGS = {".mid", ".midi", ".dawproject"}
MOST_FILES = 3000


def _bold(x: float) -> float:
    if not 0 <= x <= 1:
        raise ValueError("boldness is 0..1")
    return x


class VarietyOps:
    # ---- memory of older pieces
    def _old_db(self) -> sqlite3.Connection:
        if not getattr(self, "_old_ready", False):
            self.memory.db.executescript(SCHEMA)
            self._old_ready = True
        return self.memory.db

    def _remember_features(self, key: str, title: str, source: str, stamp: str, data: dict) -> None:
        self._old_db().execute("INSERT INTO composition_features(key,title,source,stamp,data,created) VALUES(?,?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET title=excluded.title, stamp=excluded.stamp, "
                               "data=excluded.data, source=excluded.source", (key, title, source, stamp, json.dumps(data, ensure_ascii=False), time.time()))

    def _refresh_features(self) -> None:
        """Every stored project of this Nocturne; only changed ones are read again."""
        db = self._old_db()
        have = {k: s for k, s, d in db.execute("SELECT key, stamp, data FROM composition_features WHERE source='nocturne'") if '"home"' in d or d == '{"harmony": []}'}
        with db:
            for pid, title, updated in db.execute("SELECT id,title,updated FROM projects").fetchall():
                if have.get(pid) != str(updated):
                    try:
                        data = variety.features(Project.from_json(db.execute("SELECT ir_json FROM projects WHERE id=?", (pid,)).fetchone()[0]))
                    except Exception:  # noqa: BLE001 - one unreadable old project does not stop the others
                        data = {"harmony": []}
                    self._remember_features(pid, title, "nocturne", str(updated), data)

    def _old_pieces(self, without: Optional[str] = None) -> list[dict]:
        self._refresh_features()
        return [{"key": k, "title": t, "source": s, **json.loads(d)} for k, t, s, d in self._old_db().execute("SELECT key,title,source,data FROM composition_features WHERE ignored=0 ORDER BY created")
                if k != without and json.loads(d).get("harmony")]

    def _history(self, use: bool = True, without: Optional[str] = None) -> Optional[variety.HarmonyHistory]:
        old = self._old_pieces(without) if use else []
        return variety.HarmonyHistory(old) if old else None

    def _homes(self) -> list:
        """Key and mode of earlier pieces, the latest first."""
        rows = [json.loads(d).get("home") for (d,) in self._old_db().execute("SELECT f.data FROM composition_features f LEFT JOIN projects p ON p.id=f.key WHERE f.ignored=0 ORDER BY COALESCE(p.updated, 0) DESC, f.created DESC")]
        return [h for h in rows if h]

    def _with_home(self, kw: dict, seed: int, boldness: float, recent: list) -> dict:
        """Key and mode for one throw, where the user left them open."""
        from .compose.styles import blend, get_style
        from .theory.core import pc as to_pc
        if kw["root"] is not None and kw["mode"] is not None:
            return kw
        root = None if kw["root"] is None else to_pc(kw["root"])
        if boldness == 0:
            return {**kw, "root": 2 if root is None else root}
        if kw.get("melody"):  # the melody has its key
            top = self.harmony_detect_scale(kw["melody"])[0]
            return {**kw, "root": top["root"] if root is None else root, "mode": kw["mode"] or top["mode"]}
        st = blend(kw["style"]) if isinstance(kw["style"], dict) else get_style(kw["style"])
        r, m = variety.choose_home(st.modes, boldness, random.Random(seed * 104729 + 5), recent, root, kw["mode"])
        return {**kw, "root": r, "mode": m, "mode_free": kw["mode"] is None}

    @staticmethod
    def _judge(p: Project, history: Optional[variety.HarmonyHistory]) -> tuple[float, dict, dict]:
        """(how much it repeats 0..1, features, report)"""
        f = variety.features(p)
        if not history:
            return 0.0, f, {"compared_with": 0}
        near, share = variety.nearest(f, history.old), history.overlap(f["harmony"])
        rep = {"compared_with": len(history.old), "worn_turns": share, "repeats": history.repeats([(b.name, [(h.root_pc, h.quality) for h in b.harmony]) for b in p.blocks if b.harmony], limit=4)}
        if near:
            rep["nearest_piece"] = {"title": near[1], "distance": near[0]}
        return .7 * share + .3 * (1 - near[0] if near else 0), f, rep

    @op("harmony", "Take the harmony of older pieces into the memory that new compositions stay away from: MIDI and DAWproject files, folders with them, or the memory.sqlite of another Nocturne or of its predecessor. Own Nocturne "
        "projects are known anyway. Files are only read. Needs whole songs or their chord tracks: a single voice has no chords and is listed as skipped. A .cpr cannot be read.")
    def harmony_learn(self, paths: list[str]) -> dict:
        from . import cubase_refine as cr
        files: list[Path] = []
        for x in paths:
            p = self.cfg.check_path(x, must_exist=True)
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in SONGS and f.is_file()) if p.is_dir() else [p]
        if len(files) > MOST_FILES:
            raise ValueError(f"{len(files)} files: take a smaller folder (at most {MOST_FILES})")
        learned, skipped, same = [], [], 0
        db = self._old_db()
        have = dict(db.execute("SELECT key, stamp FROM composition_features").fetchall())
        with db:
            for f in files:
                if f.suffix.lower() in (".sqlite", ".db"):
                    try:
                        with closing(sqlite3.connect(f.resolve().as_uri() + "?mode=ro", uri=True)) as other:
                            for pid, title, updated, ir in other.execute("SELECT id,title,updated,ir_json FROM projects"):
                                if have.get(pid) == str(updated) or db.execute("SELECT 1 FROM projects WHERE id=?", (pid,)).fetchone():
                                    same += 1
                                    continue
                                try:
                                    data = variety.features(Project.from_json(ir))
                                except Exception as e:  # noqa: BLE001
                                    skipped.append({"piece": title, "why": str(e)[:100]})
                                    continue
                                if data["harmony"]:
                                    self._remember_features(pid, title, str(f), str(updated), data)
                                    learned.append({"piece": title, "chords": sum(len(s) for s in data["harmony"])})
                                else:
                                    skipped.append({"piece": title, "why": "no chords"})
                    except sqlite3.Error as e:
                        skipped.append({"piece": f.name, "why": f"no memory of Nocturne: {e}"})
                    continue
                st = f.stat()
                key, stamp = f"file:{f.resolve()}", f"{st.st_size}:{st.st_mtime_ns}"
                if have.get(key) == stamp:
                    same += 1
                    continue
                try:
                    data = variety.features(cr.build_project(cr.read_source(f), f.stem, "dark_ambient")[0])
                except Exception as e:  # noqa: BLE001 - a damaged file does not stop the folder
                    skipped.append({"piece": f.name, "why": str(e)[:100]})
                    continue
                if sum(len(variety.merged(s)) for s in data["harmony"]) < 2:
                    skipped.append({"piece": f.name, "why": "no chords found"})
                    continue
                self._remember_features(key, f.stem, str(f), stamp, data)
                learned.append({"piece": f.stem, "chords": sum(len(s) for s in data["harmony"])})
        return {"learned": len(learned), "known_already": same, "pieces": learned[:40], "skipped": len(skipped), "skipped_examples": skipped[:20],
                "note": "chords of MIDI files are estimated once per bar from what sounds, unless there is a track of chords"}

    @op("harmony", "Older pieces that new harmony is compared with. ignore = titles that shall not count (sketches, versions of the song at work), use_again = titles that count again.")
    def harmony_history(self, ignore: Optional[list[str]] = None, use_again: Optional[list[str]] = None) -> dict:
        self._refresh_features()
        db = self._old_db()
        for names, flag in ((ignore, 1), (use_again, 0)):
            for n in names or []:
                with db:
                    if not db.execute("UPDATE composition_features SET ignored=? WHERE title=?", (flag, n)).rowcount:
                        raise ValueError(f"no piece '{n}' in the memory")
        rows = [(t, s, i, json.loads(d)["harmony"]) for t, s, i, d in db.execute("SELECT title,source,ignored,data FROM composition_features ORDER BY created")]
        return {"pieces": [{"title": t, "from": s, "chords": sum(len(x) for x in h), **({"ignored": True} if i else {})} for t, s, i, h in rows if h], "without_chords": sum(not h for *_, h in rows)}

    @op("harmony", "Does this harmony repeat an older piece? Per section the longest chain of chords that an older piece has too, in whatever key, with its title. chords = symbols in order; default: the current project.", high_level=True)
    def harmony_check_repetition(self, chords: Optional[list[str]] = None) -> dict:
        from .theory.core import parse_chord
        if chords:
            c = [parse_chord(x) for x in chords]
            sections, without = [("given chords", [(x.root, x.quality) for x in c])], None
        else:
            p = self._p()
            sections, without = [(b.name, [(h.root_pc, h.quality) for h in b.harmony]) for b in p.blocks if b.harmony], p.id
            sections = sections or ([("whole piece", [(h.root_pc, h.quality) for h in p.harmony])] if p.harmony else [])
        if not sections:
            raise ValueError("no chords: give them, or open a project with harmony")
        h = self._history(without=without)
        if not h:
            return {"compared_with": 0, "note": "no older piece is known: harmony_learn takes in MIDI files and other memories"}
        return {"compared_with": len(h.old), "worn_turns": h.overlap([s for _, s in sections]), "repeats": h.repeats(sections),
                "note": "worn_turns: share of the turns of three chords that occur in an older piece. m and m7 count as one colour; a short chain can be common language"}

    # ---- composing
    def _compose_fresh(self, kw: dict, seed: Optional[int], boldness: float, history) -> tuple[Project, int, dict]:
        """With a seed exactly that piece. Without: a few throws, the one that repeats least."""
        from .compose.arrangement import compose_piece
        best, recent = None, self._homes() if history else []
        for _ in range(1 if seed is not None or not history else 4):
            s = seed if seed is not None else variety.fresh_seed()
            p = compose_piece(**self._with_home(kw, s, boldness, recent), seed=s, boldness=boldness, history=history)
            bad, _, rep = self._judge(p, history)
            if best is None or bad < best[0]:
                best = (bad, p, s, rep)
            if rep.get("worn_turns", 0) <= .1 and bad < .3:
                break
        return best[1], best[2], best[3]

    @staticmethod
    def _describe(p: Project) -> dict:
        from .theory.core import note_name
        role = {t.id: t.role for t in p.tracks}
        first = p.blocks[0]
        return {"key": f"{note_name(first.tonal_center or 0, False, False)} {first.mode}", "tempo": p.tempo_map.points[0].bpm, "form": " | ".join(f"{b.name} {round((b.end - b.start) / b.meter[0])}" for b in p.blocks),
                "sections": [{"name": b.name, "bars": round((b.end - b.start) / b.meter[0]), "scale": f"{note_name(b.tonal_center or 0, False, False)} {b.mode}", "intensity": b.intensity,
                              "plays": sorted({role[i] for i in b.instrumentation if i in role} - {"harmony_guide"}), "chords": [h.symbol for h in b.harmony]} for b in p.blocks]}

    @op("composition", "Several drafts that are unlike each other and unlike older pieces: many are composed, those farthest apart in harmony, form, melody and scoring are kept. boldness 0..1 = how far from the usual form of the style. Each "
        "comes with form, scales, chords and a MIDI file to listen to; nothing becomes a project until composition_choose. Leave out root, mode, tempo, roles and sections where the user has no wish: they are varied then, away from the keys of the latest pieces.", high_level=True)
    def composition_explore(self, title: str = "Nocturne Piece", style: str = "dark_ambient", root: Optional[str] = None, mode: Optional[str] = None, tempo: Optional[float] = None, meter: int = 4, bars: Optional[int] = None,
                            sections: Optional[list[dict]] = None, roles: Optional[list[str]] = None, melody: Optional[NoteList] = None, concept: str = "", boldness: float = .7, count: int = 4, pool: int = 14,
                            avoid_old_harmony: bool = True, reviewed_pairs: Optional[list[list[str]]] = None) -> dict:
        from .compose.arrangement import compose_piece
        from .midi.smf import export_project
        _bold(boldness)
        if not 1 <= count <= 8:
            raise ValueError("count is 1..8")
        pool = max(count, min(pool, 40))
        kw, records = self._compose_inputs(title=title, style=style, style_blend=None, style_params=None, root=root, mode=mode, tempo=tempo, meter=meter, sections=sections, bars=bars, roles=roles, melody=melody, concept=concept,
                                           use_timbre_profiles=True, reviewed_pairs=reviewed_pairs)
        history = self._history(avoid_old_harmony)
        made, bad_ones, homes = [], self._disliked(), self._homes() if history else []
        for _ in range(pool):
            s = variety.fresh_seed()
            p = compose_piece(**self._with_home(kw, s, boldness, homes), seed=s, boldness=boldness, history=history)
            worn, f, rep = self._judge(p, history)
            if bad_ones:  # like a piece that the user rejected
                worn += .4 * (1 - min(variety.distance(f, b) for b in bad_ones))
            made.append((p, s, worn, f, rep))
            if f["home"]:
                homes.insert(0, f["home"])  # the next throw goes elsewhere
        take = variety.pick_different([(m[2], m[3]) for m in made], count)
        folder = self.cfg.ws / "exports" / "Drafts" / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', title).strip('_') or 'Piece'}_{time.strftime('%Y%m%d_%H%M%S')}"
        i, base = 1, folder
        while folder.exists():
            i += 1
            folder = base.with_name(f"{base.name}_{i}")
        out = []
        for k, i in enumerate(take, 1):
            p, s, _, f, rep = made[i]
            midi = folder / f"Draft_{k}.mid"
            export_project(p, midi)
            vid = self.memory.add_variant("drafts", folder.name, f"draft {k}", {"ir": json.loads(p.to_json()), "seed": s, "boldness": boldness, "records": records, "timbres": kw["timbres"], "style": style})
            out.append({"draft": k, "variant_id": vid, "seed": s, "midi": str(midi), **self._describe(p), "against_older_pieces": rep,
                        "distance_to_the_others": min((variety.distance(f, made[j][3]) for j in take if j != i), default=None)})
        return {"drafts": out, "composed": len(made), "next": "let the user listen and choose, then composition_choose(variant_id)"}

    @op("composition", "Make a draft of composition_explore the current project.")
    def composition_choose(self, variant_id: int) -> dict:
        d = self.memory.get_variant(variant_id)
        if not isinstance(d, dict) or "ir" not in d or "boldness" not in d:
            raise ValueError(f"{variant_id} is no draft of composition_explore")
        p = Project.model_validate(d["ir"])
        self._compose_keep(p, d["timbres"], d["records"], d["style"], None, d["seed"], d["boldness"])
        return {"project_id": p.id, "seed": d["seed"], "summary": self._summary(p)}
