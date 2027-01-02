"""Sound profiles: what the finished pieces of an album have in common, kept for the next ones. Profile = artist or series, sub-profile = one album."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from .registry import op
from .verify.engine import Level


class ProfileOps:
    def _shelf(self):
        from .audio.sound_profile import Shelf
        return Shelf(Path(self.cfg.home) / "config" / "sound_profiles")

    def _measure_piece(self, mix_path: Path, folder: Optional[Path], roles: Optional[dict[str, list[str]]]) -> tuple[dict, dict]:
        """Numbers of the mix, and of every role out of the exported tracks."""
        from .audio import sound_profile as sp
        from .audio.stems import find
        jobs: dict[str, list[Path]] = {}
        if roles:
            if folder is None:
                raise ValueError("roles need stems_folder, the folder with the exported tracks")
            files = find(folder)[0]
            if missing := sorted({t for ts in roles.values() for t in ts} - set(files)):
                raise ValueError(f"no file for the tracks {missing}. There are: {sorted(files)}")
            if twice := sorted({t for ts in roles.values() for t in ts if sum(t in x for x in roles.values()) > 1}):
                raise ValueError(f"a track belongs to one role only: {twice}")
            jobs = {r: [files[t] for t in ts] for r, ts in roles.items() if ts}
        with ThreadPoolExecutor(4) as ex:
            whole = ex.submit(sp.scan, [mix_path])
            parts = {r: ex.submit(sp.scan, fs) for r, fs in jobs.items()}
            mix = sp.mix_numbers(whole.result())
            done = {r: x.result() for r, x in parts.items()}
        every = sp.together(list(done.values())) if done else None
        out = {r: v for r, x in done.items() if (v := sp.role_numbers(x, every, roles[r]))}
        return mix, out

    @op("reference", "The stored sound profiles: profile (artist, series), sub-profiles (albums), the pieces in each. A profile keeps how the finished pieces of the user sound, for the next ones.")
    def sound_profile_list(self) -> dict:
        return {"profiles": {n: [{"subprofile": d["subprofile"], "about": d.get("about", ""), "pieces": [p["title"] for p in d["pieces"]], "updated": d.get("updated")} for d in ds] for n, ds in self._shelf().names().items()}}

    @op("reference", "START A NEW PIECE OR ALBUM IN A KNOWN SOUND. What the finished pieces of a sound profile have in common: loudness, dynamics, tone, width, course, level and colour of every role, tempo, keys used so far, style blend for the composing operations, "
        "and the rules of the user (wanted, avoid, harmony, form, instruments, mix). Without subprofile over all albums of the profile. full=true adds every single piece.", high_level=True)
    def sound_profile_get(self, profile: str, subprofile: Optional[str] = None, full: bool = False) -> dict:
        from .audio.sound_profile import target
        ds = self._shelf().read(profile, subprofile)
        pieces = [p for d in ds for p in d["pieces"]]
        guide: dict[str, list] = {}
        for d in ds:
            for k, v in d.get("guide", {}).items():
                guide.setdefault(k, []).extend(x for x in v if x not in guide.get(k, []))
        out = {"profile": ds[0]["profile"], "subprofiles": [d["subprofile"] for d in ds], "about": [d["about"] for d in ds if d.get("about")], "guide": guide, "target": target(pieces) if pieces else None,
               "use": ["compose: style_blend and tempo from target, keys other than keys_used, the guide as the brief", "sounds: roles give level, width and colour (octaves_db) to look for",
                       "mix: workflow_mix_project(folder, sound_profile='" + ds[0]["profile"] + "/" + ds[0]["subprofile"] + "')", "after the verdict of the user: sound_profile_add_piece"]}
        if full:
            out["pieces"] = pieces
        return out

    @op("reference", "Measure a finished piece and keep it in a sound profile. mix_path = the final WAV; stems_folder + roles = {role: [track names]} (pad, drone, bass, sequence, lead, drums, choir, brass...) add what every role does, its level against all roles together: so name every track that is heard, a group or its inner tracks but not both. "
        "facts = {tempo: number or [numbers], keys: [..], form, style_blend: {style: weight}, notes}. The same title again needs replace=true. Stores numbers only, no audio. 1-2 minutes with stems.")
    def sound_profile_add_piece(self, profile: str, subprofile: str, title: str, mix_path: str, stems_folder: Optional[str] = None, roles: Optional[dict[str, list[str]]] = None, facts: Optional[dict] = None, replace: bool = False) -> dict:
        f = self.cfg.check_path(mix_path, must_exist=True)
        folder = self._stem_dir(stems_folder) if stems_folder else None
        return self._keep_piece(profile, subprofile, title, f, folder, roles, facts, replace)

    def _keep_piece(self, profile: str, subprofile: str, title: str, f: Path, folder: Optional[Path], roles: Optional[dict], facts: Optional[dict], replace: bool) -> dict:
        from .audio.sound_profile import target
        shelf = self._shelf()
        if any(p["title"] == title for p in shelf.open(profile, subprofile)["pieces"]) and not replace:
            raise ValueError(f"'{title}' is already in {profile}/{subprofile}: replace=true measures it anew")
        from .compose.styles import get_style
        for s in (facts or {}).get("style_blend") or {}:
            get_style(s)
        mix, parts = self._measure_piece(f, folder, roles)
        piece = {"title": title, "file": f.name, "measured": time.strftime("%Y-%m-%d"), "facts": facts or {}, "mix": mix, "roles": parts}
        d = shelf.open(profile, subprofile)  # read after the long measurement: what was written meanwhile stays
        names = [p["title"] for p in d["pieces"]]
        if title in names:
            d["pieces"][names.index(title)] = piece
        else:
            d["pieces"].append(piece)
        where = shelf.write(d)
        return {"level": Level.AUDIO_VERIFIED.value, "stored": str(where), "piece": piece, "silent_roles": sorted(set(roles or {}) - set(parts)), "target": target(d["pieces"])}

    @op("reference", "Write down the rules of a sound profile in the words of the user: guide = {wanted | avoid | harmony | form | instruments | mix: [sentences]}, about = one line. Adds to what is there; replace=true exchanges the named lists.")
    def sound_profile_guide(self, profile: str, subprofile: str, guide: Optional[dict[str, list[str]]] = None, about: Optional[str] = None, replace: bool = False) -> dict:
        from .audio.sound_profile import GUIDE
        if wrong := sorted(set(guide or {}) - set(GUIDE)):
            raise ValueError(f"unknown {wrong}; possible: {list(GUIDE)}")
        shelf = self._shelf()
        d = shelf.open(profile, subprofile)
        for k, v in (guide or {}).items():
            old = [] if replace else d["guide"].get(k, [])
            d["guide"][k] = old + [x for x in v if x not in old]
        if about is not None:
            d["about"] = about
        return {"stored": str(shelf.write(d)), "about": d["about"], "guide": d["guide"]}

    def _against(self, sound_profile: str, mix: dict, parts: Optional[dict] = None) -> dict:
        from .audio.sound_profile import compare, target
        name, _, sub = sound_profile.partition("/")
        ds = self._shelf().read(name, sub or None)
        return {"profile": sound_profile, **compare(mix, target([p for d in ds for p in d["pieces"]]), parts)}

    @op("reference", "Does a mix sound like the album? Compares a WAV with a sound profile: loudness, dynamics, tone in seven regions, width; what lies outside the range of the finished pieces and the smallest step back. stems_folder + roles as in sound_profile_add_piece also compare the level of the roles. "
        "Nothing is stored.", high_level=True)
    def sound_profile_compare(self, profile: str, mix_path: str, subprofile: Optional[str] = None, stems_folder: Optional[str] = None, roles: Optional[dict[str, list[str]]] = None) -> dict:
        f = self.cfg.check_path(mix_path, must_exist=True)
        self._shelf().read(profile, subprofile)
        mix, parts = self._measure_piece(f, self._stem_dir(stems_folder) if stems_folder else None, roles)
        return {"level": Level.AUDIO_VERIFIED.value, **self._against(profile + (f"/{subprofile}" if subprofile else ""), mix, parts), "mix": mix}
