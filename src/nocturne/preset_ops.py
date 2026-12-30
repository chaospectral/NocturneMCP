"""The preset catalogue as operations: take in what is on disk, search by measured sound, keep the judgement of the user."""
from __future__ import annotations

import shutil
import time
from collections import Counter
from pathlib import Path
from typing import Optional, Union

from .compose.sound_design import TimbreSpec, evaluate
from .memory.store import SECRET_PAT
from .plugins import intelligence as pi, preset_backup as pb
from .plugins.catalogue import PresetCatalogue, plugin_key
from .registry import op

BY_HAND = "Nocturne cannot load a preset: choose it by name in the window of the plug-in, a .vstpreset file in the header of the plug-in window in Cubase"
RANGES = {"attack_s", "release_s", "sustain_db_rel_peak", "spectral_centroid_hz", "band_low_hz", "band_high_hz", "noise_flatness", "spectral_density", "pitch_stability_cents_std", "stereo_side_to_mid_db"}
FLAGS = {"pitched", "short_notes_speak"}


def register_fit(profile: dict, low: int, high: int) -> Optional[float]:
    """1 = as loud in this range as anywhere in the test, 0 = 24 dB below. None: no test note near the range."""
    loud = {int(k): v for k, v in (profile.get("loudness_by_register_lufs") or {}).items() if v is not None}
    near = [v for p, v in loud.items() if low - 6 <= p <= high + 6]
    if not near:
        return None
    return round(min(1.0, max(0.0, 1 - (max(loud.values()) - max(near) - 6) / 18)), 3)


class PresetOps:
    def _catalogue(self) -> PresetCatalogue:
        if getattr(self, "_presets", None) is None:
            self._presets = PresetCatalogue(self.memory.db)
        return self._presets

    def _preset_resolve(self, preset_id: Optional[int], plugin: Optional[str], preset: Optional[str]) -> Optional[dict]:
        """The row meant by an id or by plug-in and name; None if the name is new. Two sounds of one name are never guessed."""
        c = self._catalogue()
        if preset_id is not None:
            r = c.get(preset_id)
            if (plugin and plugin_key(plugin) != r["plugin_key"]) or (preset and preset.strip().casefold() != r["name"].casefold()):
                raise ValueError(f"id {preset_id} is '{r['name']}' of {r['plugin']}, not the names given")
            return r
        if not (plugin and plugin_key(plugin) and preset and preset.strip()):
            raise ValueError("name the sound: its id from the catalogue, or plug-in and preset together")
        hits = c.find(plugin, preset)
        hits = [h for h in hits if not h["missing"]] or hits
        if len(hits) > 1:
            raise ValueError(f"'{preset}' exists more than once, give the id: {[{'id': h['id'], 'bank': h['bank'], 'path': h['path']} for h in hits]}")
        return hits[0] if hits else None

    @op("preset", "Take every .vstpreset file on disk into the preset catalogue, which all projects share: name, plug-in, bank, tags of the file. Looks in the VST3 preset folders (OneDrive too), in the preset folders of the config "
        "and in folders. Files are only read; ratings and measurements stay when it runs again. Factory sounds inside the browser of a plug-in or in .vstsound are not visible.")
    def preset_index(self, folders: Optional[list[str]] = None) -> dict:
        roots = [(r, True) for r in pi.preset_roots()]
        for f in folders or []:
            p = self.cfg.check_path(f, must_exist=True)
            if not p.is_dir():
                raise ValueError(f"not a folder: {p}")
            roots.append((p, False))
        roots += [(Path(f), False) for f in self.cfg.preset_dirs]
        c = self._catalogue()
        saved = self._preset_auto_backup()
        r = c.index(roots)
        return {**r, "backup_before": saved, "searched": [str(x) for x, _ in roots if x.is_dir()], "catalogue": c.counts()}

    @op("preset", "Find sounds for a task in the preset catalogue. kind = a timbre kind of sound_design_create_plan; targets = own ranges of measured values, e.g. {\"attack_s\": [2, 10], \"spectral_centroid_hz\": [80, 700], "
        "\"pitched\": true}; text = words that all have to appear in name, plug-in, bank, tags or note; note_range = [lowest, highest] MIDI note of the part; not_used_in = projects whose sounds shall not come back. 'measured' is ranked by "
        "exported audio, 'by_name_only' is a guess from words: measure before praising. Sounds marked avoid are left out.", high_level=True)
    def preset_search(self, kind: Optional[str] = None, text: str = "", plugin: Optional[str] = None, targets: Optional[dict[str, Union[bool, list[float]]]] = None,
                      note_range: Optional[list[int]] = None, not_used_in: Optional[list[str]] = None, min_rating: Optional[int] = None, limit: int = 8) -> dict:
        targets = dict(targets or {})
        for k, v in targets.items():
            if k not in RANGES | FLAGS:
                raise ValueError(f"unknown value '{k}'. Known: {sorted(RANGES | FLAGS)}")
            if k in FLAGS and not isinstance(v, bool):
                raise ValueError(f"{k} is true or false")
            if k in RANGES:
                if isinstance(v, bool) or len(v) != 2 or v[0] > v[1]:
                    raise ValueError(f"{k} needs [from, to]")
                targets[k] = tuple(v)
        if note_range is not None and (len(note_range) != 2 or not 0 <= note_range[0] <= note_range[1] <= 127):
            raise ValueError("note_range needs [lowest, highest] MIDI note")
        limit = max(1, min(limit, 100))
        try:
            spec = TimbreSpec.from_kind(kind, overrides=targets) if kind else TimbreSpec("", "", targets=targets)
        except KeyError as e:
            raise ValueError(e.args[0]) from None
        c = self._catalogue()
        rows, profiles, uses, words = c.all(plugin), c.profiles(), c.uses(), text.casefold().split()
        if not rows:
            return {"measured": [], "by_name_only": [], "note": f"nothing in the catalogue{f' for {plugin}' if plugin else ''}: preset_index takes in the files, sound_test_measure and preset_rate take in sounds by name"}
        shut = {p.strip().casefold() for p in not_used_in or []}
        out = {"avoided_by_user": 0, "used_in_these_projects": 0, "file_missing": 0}
        measured, guessed = [], []
        for r in rows:
            hay = " ".join([r["name"], r["bank"], r["note"], *r["tags"], *r["user_tags"]]).casefold()  # without the plug-in: Padshop is no pad
            if not all(w in f"{hay} {r['plugin'].casefold()}" for w in words) or (min_rating and (r["rating"] or 0) < min_rating):
                continue
            used = uses.get(r["id"], [])
            why = "avoided_by_user" if r["avoid"] else "used_in_these_projects" if shut & {u.casefold() for u in used} else "file_missing" if r["missing"] else None
            if why:
                out[why] += 1
                continue
            row = {k: r[k] for k in ("id", "plugin", "name", "bank", "path", "rating", "note") if r[k] not in (None, "")}
            row.update({k: v for k, v in (("tags", r["tags"] + r["user_tags"]), ("used_in", used)) if v})
            m, liked = profiles.get(r["id"]), .03 * ((r["rating"] or 3) - 3)
            if m and not m["stale"]:
                p = m["profile"]
                ev = evaluate(p, spec)
                score = ev["score"] if spec.targets else 1.0
                fit = register_fit(p, *note_range) if note_range else None
                if note_range:
                    row["register_fit"] = fit if fit is not None else "no test note near this range"
                score *= 1 if fit is None else fit
                row.update(score=round(score, 3), misses=[f"{k}: {d['value']} instead of {list(d['target']) if isinstance(d['target'], tuple) else d['target']}" for k, d in ev["detail"].items() if d["score"] < .7],
                           attack_s=p.get("attack_s"), release_s=p.get("release_s"), spectral_centroid_hz=p.get("spectral_centroid_hz"), result=m["result"])
                measured.append((score + liked, row))
            else:
                hits = pi.score_preset_name(hay, spec.keywords, spec.avoid)
                if spec.keywords and hits <= 0:
                    continue
                if m:
                    row["measurement"] = "out of date: the file was saved again after it"
                guessed.append((hits + liked, row))
        for x in (measured, guessed):
            x.sort(key=lambda t: (-t[0], t[1]["name"].casefold(), t[1]["id"]))
        res = {"wanted": {"kind": kind, "targets": spec.targets, "note_range": note_range}, "measured": [r for _, r in measured[:limit]], "by_name_only": [r for _, r in guessed[:limit]],
               "found": {"measured": len(measured), "by_name_only": len(guessed)}, "left_out": {k: v for k, v in out.items() if v}, "load": BY_HAND}
        unheard = sorted(shut - {u.casefold() for us in uses.values() for u in us})
        if unheard:
            res["warning"] = f"no sound is recorded for {unheard}: nothing could be left out for them. preset_use records it"
        if not measured and guessed:
            res["next"] = "nothing here is measured: sound_test_midi, export, sound_test_measure with the name or id of the preset"
        return res

    @op("preset", "Keep the judgement of the user on a sound in the catalogue: rating 1..5, avoid, a note, own tags (they replace the former own tags), used_in = name of a project it sounds in (preset_use also keeps track and role). The sound: its id, or plugin and preset "
        "by name; a new name is taken in, so only names that the user gave or that were read in the plug-in.")
    def preset_rate(self, preset_id: Optional[int] = None, plugin: Optional[str] = None, preset: Optional[str] = None, rating: Optional[int] = None, avoid: Optional[bool] = None,
                    note: Optional[str] = None, tags: Optional[list[str]] = None, used_in: Optional[str] = None) -> dict:
        if rating is not None and not 1 <= rating <= 5:
            raise ValueError("rating is 1..5")
        if all(x is None for x in (rating, avoid, note, tags, used_in)):
            raise ValueError("nothing to keep: give rating, avoid, note, tags or used_in")
        if used_in is not None and not used_in.strip():
            raise ValueError("give the name of the project")
        if SECRET_PAT.search(" ".join([note or "", *(tags or [])])):
            raise ValueError("refused: this looks like a password or key")
        c = self._catalogue()
        row = self._preset_resolve(preset_id, plugin, preset)
        new = row is None
        row = row or c.add(plugin, preset)
        values = {"rating": rating, "avoid": None if avoid is None else int(avoid), "note": note, "user_tags": None if tags is None else [t.strip() for t in tags if t.strip()]}
        row = c.update(row["id"], **{k: v for k, v in values.items() if v is not None})
        if used_in is not None:
            c.place(row["id"], used_in)
        return {"new_in_catalogue": new, **{k: row[k] for k in ("id", "plugin", "name", "bank", "rating", "avoid", "note", "user_tags")}, "used_in": c.uses().get(row["id"], [])}

    # ================================================================== use in projects
    def _project_name(self, project: Optional[str]) -> str:
        if project and project.strip():
            return project.strip()
        if self.project is None:
            raise ValueError("no current project: give the name of the project")
        return self.project.title

    @op("preset", "Record that a preset now sounds in a project: on a track (slot 0 = instrument, 1.. = inserts), or in a role if there is no track yet. The preset that was there before goes into the history. project: default the current "
        "one. The sound: its id, or plugin and preset by name. check_cubase=true also keeps the plug-in settings of the track in the open Cubase project, so that preset_usage can notice changes. Call it whenever the user has loaded or "
        "changed a sound; Nocturne cannot see the name of a preset in Cubase.")
    def preset_use(self, preset_id: Optional[int] = None, plugin: Optional[str] = None, preset: Optional[str] = None, track: Optional[str] = None, role: Optional[str] = None, project: Optional[str] = None,
                   slot: int = 0, note: Optional[str] = None, check_cubase: bool = False) -> dict:
        name = self._project_name(project)
        if slot < 0:
            raise ValueError("slot 0 is the instrument, 1.. are the inserts")
        if check_cubase and not (track and track.strip()):
            raise ValueError("check_cubase needs the track")
        if note and SECRET_PAT.search(note):
            raise ValueError("refused: this looks like a password or key")
        c = self._catalogue()
        row = self._preset_resolve(preset_id, plugin, preset)
        patch = self._patch(track.strip(), slot) if check_cubase else None
        new = row is None
        row = row or c.add(plugin, preset)
        r = c.place(row["id"], name, track or "", role or "", slot, note, patch)
        others = [p for p in c.uses()[row["id"]] if p.casefold() != name.casefold()]
        out = {"project": name, "id": row["id"], "plugin": row["plugin"], "preset": row["name"], **{k: r["placement"][k] for k in ("track", "role", "slot")}, "new_in_catalogue": new,
               "replaced": [f"{p['plugin']}: {p['preset']}" for p in r["replaced"]], "settings_kept": bool(patch), "also_used_in": others}
        if row["avoid"]:
            out["warning"] = "the user marked this sound as one to avoid"
        return out

    @op("preset", "A preset no longer sounds in a project: close its record (it stays in the history), by track and slot, by role, or by id for all its places. mistake=true deletes a record that was wrong from the beginning.")
    def preset_release(self, track: Optional[str] = None, role: Optional[str] = None, preset_id: Optional[int] = None, project: Optional[str] = None, slot: Optional[int] = None, mistake: bool = False) -> dict:
        if not (track or role or preset_id is not None):
            raise ValueError("say which one: track, role or id of the preset")
        name, c = self._project_name(project), self._catalogue()
        hits = [p for p in c.placements(name) if p["until"] is None and (not track or p["track"].casefold() == track.strip().casefold()) and (not role or p["role"].casefold() == role.strip().casefold())
                and (preset_id is None or p["preset_id"] == preset_id) and (slot is None or p["slot"] == slot)]
        if not hits:
            raise ValueError(f"no such record for '{name}': preset_usage shows them")
        c.release([p["id"] for p in hits], mistake)
        return {"project": name, "deleted" if mistake else "closed": [{k: p[k] for k in ("plugin", "preset", "track", "role", "slot")} for p in hits]}

    @op("preset", "Which presets sound in which project. With project (or the current one): every track with its preset, what was there before, and sounds shared with other projects. all_projects=true: the projects, the most used "
        "presets, and those used in several projects. The id of a preset: every place of one preset. check_cubase=true compares with the open Cubase project: tracks without a record, another plug-in, changed settings.")
    def preset_usage(self, project: Optional[str] = None, preset_id: Optional[int] = None, all_projects: bool = False, check_cubase: bool = False) -> dict:
        c = self._catalogue()
        day = lambda t: time.strftime("%Y-%m-%d", time.localtime(t)) if t else None  # noqa: E731
        show = lambda p, *more: {**{k: p[k] for k in ("preset_id", "plugin", "preset", *more, "track", "role", "slot", "note") if p[k] not in (None, "")}, "since": day(p["since"]), **({"until": day(p["until"])} if p["until"] else {})}  # noqa: E731
        if preset_id is not None:
            row = c.get(preset_id)
            rows = c.placements(preset_id=preset_id)
            return {"id": row["id"], "plugin": row["plugin"], "preset": row["name"], "now": [show(p, "project") for p in rows if not p["until"]], "before": [show(p, "project") for p in rows if p["until"]]}
        if all_projects or (project is None and self.project is None):
            rows = [p for p in c.placements() if not p["until"]]
            projects, where = {}, {}
            for p in rows:
                projects.setdefault(p["project"].casefold(), [p["project"], set()])[1].add(p["preset_id"])
                where.setdefault(p["preset_id"], (f"{p['plugin']}: {p['preset']}", {}))[1].setdefault(p["project"].casefold(), p["project"])
            most = sorted(where.items(), key=lambda x: (-len(x[1][1]), x[1][0]))
            return {"projects": [{"project": n, "presets": len(s)} for n, s in projects.values()], "in_several_projects": [{"id": i, "preset": n, "projects": list(w.values())} for i, (n, w) in most if len(w) > 1],
                    "by_plugin": dict(Counter(n.split(": ")[0] for n, _ in where.values()).most_common())}
        name = self._project_name(project)
        rows, uses = c.placements(name), c.uses()
        now = [p for p in rows if not p["until"]]
        out: dict = {"project": name, "now": [{**show(p), **({"also_used_in": o} if (o := [x for x in uses[p["preset_id"]] if x.casefold() != name.casefold()]) else {})} for p in now], "before": [show(p) for p in rows if p["until"]]}
        if not rows:
            out["note"] = "nothing is recorded for this project: preset_use records a preset with its track"
        if check_cubase:
            out["cubase"] = self._usage_against_cubase(now)
        return out

    def _usage_against_cubase(self, now: list[dict]) -> dict:
        live = {t["track"].casefold(): t for t in self.plugin_slots()["tracks"]}
        res: dict = {"tracks_without_a_record": [], "track_not_found": [], "other_plugin": [], "settings_changed": [], "settings_as_recorded": [], "not_compared": []}
        for p in now:
            if not p["track"]:
                res["not_compared"].append(f"{p['preset']}: no track recorded")
                continue
            t = live.get(p["track"].casefold())
            if t is None:
                res["track_not_found"].append(p["track"])
                continue
            if "slots" not in t:
                res["not_compared"].append(f"{p['track']}: {t.get('problem')}")
                continue
            there = next((s["plugin"] for s in t["slots"] if s["slot"] == p["slot"]), None)
            a, b = plugin_key(there or ""), plugin_key(p["plugin"])
            if not a or not (a in b or b in a):  # for some instruments Cubase shows the name of the track: then the name says nothing
                if a and a == plugin_key(p["track"]):
                    res["not_compared"].append(f"{p['track']}: Cubase shows the name of the track, not of the plug-in")
                else:
                    res["other_plugin"].append({"track": p["track"], "slot": p["slot"], "recorded": p["plugin"], "in_cubase": there})
                    continue
            if not p["patch"]:
                res["not_compared"].append(f"{p['track']}: settings were not kept, preset_use with check_cubase=true does it")
                continue
            try:
                res["settings_as_recorded" if self._patch(t["track"], p["slot"]) == p["patch"] else "settings_changed"].append(p["track"])
            except Exception as e:  # noqa: BLE001 - one unreadable plug-in does not hide the others
                res["not_compared"].append(f"{p['track']}: {e}")
        known = {(p["track"].casefold(), p["slot"]) for p in now}
        res["tracks_without_a_record"] = [{"track": t["track"], "plugin": s["plugin"]} for k, t in live.items() for s in t.get("slots", []) if s["slot"] == 0 and s["plugin"] and (k, 0) not in known]
        return {**{k: v for k, v in res.items() if v}, "note": "compared with the project that is open in Cubase now; changed settings can be a tweak of the same preset or another preset"}

    # ================================================================== backup
    @property
    def _preset_backups(self) -> Path:
        return self.cfg.ws / "backups" / "presets"

    def _preset_second_copy(self, f: Path) -> dict:
        if not self.cfg.preset_backup_dir:
            return {}
        d = Path(self.cfg.preset_backup_dir)
        try:
            d.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, d / f.name)
            pb.check(d / f.name)
            return {"second_copy": str(d / f.name)}
        except (OSError, ValueError) as e:
            return {"second_copy_failed": str(e)}

    def _preset_auto_backup(self) -> Optional[dict]:
        try:
            f = pb.automatic(self._catalogue().db, self._preset_backups)
        except OSError as e:
            return {"failed": str(e)}
        return {"file": f.name, **self._preset_second_copy(f)} if f else None

    @op("preset", "Back up the preset catalogue (sounds, ratings, measurements, use in projects) into one file that is read back and compared. Preset files and Cubase projects are not in it. A second copy goes to the backup folder named in the config.")
    def preset_backup(self, label: str = "") -> dict:
        db = self._catalogue().db
        if label.strip().casefold() == "auto":
            raise ValueError("take another label: automatic backups are named so and removed after a while")
        f = pb.write(db, self._preset_backups, label)
        return {"file": f.name, "path": str(f), "verified": True, **pb.counts(db), **self._preset_second_copy(f),
                **({} if self.cfg.preset_backup_dir else {"note": "this copy lies on the disk of the workspace: preset_backup_dir in the config adds one elsewhere"})}

    @op("preset", "Backups of the preset catalogue, newest first, each one checked, with what is in it.")
    def preset_backup_list(self) -> dict:
        hide = lambda rows: [{k: v for k, v in b.items() if k not in ("at", "fingerprint")} for b in rows]  # noqa: E731
        out = {"folder": str(self._preset_backups), "backups": hide(pb.listing(self._preset_backups))}
        if self.cfg.preset_backup_dir:
            out["second_folder"] = {"folder": self.cfg.preset_backup_dir, "backups": hide(pb.listing(Path(self.cfg.preset_backup_dir)))}
        return out

    @op("preset", "Bring the preset catalogue back from a backup: file = a name from preset_backup_list, or a path. It replaces the present catalogue; projects and preset files are not touched. Without confirm only what would be lost and what "
        "comes back. The present state is backed up first.")
    def preset_restore(self, file: str, confirm: bool = False) -> dict:
        f = None
        if Path(file).name == file:
            f = next((d / file for d in (self._preset_backups, Path(self.cfg.preset_backup_dir or self._preset_backups)) if (d / file).is_file()), None)
            if f is None:
                raise ValueError(f"no backup '{file}': preset_backup_list shows them")
        f = f or self.cfg.check_path(file, must_exist=True)
        c = self._catalogue()
        held = pb.check(f)
        diff = pb.difference(c.db, f)
        info = {"file": f.name, "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(held["created"])), "changes": diff}
        if not confirm:
            return {"status": "PLAN_ONLY", **info, "next": "after the user's yes call again with confirm=true"}
        before = pb.write(c.db, self._preset_backups, "before_restore")
        pb.restore(c.db, f)
        return {"status": "RESTORED", **info, "state_before": before.name, "catalogue": c.counts(), "next": "preset_index brings the files on disk up to date"}
