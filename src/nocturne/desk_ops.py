"""The open Cubase project as a desk: play a passage, switch tracks, find what is silent, look before an export, key commands. And two judgements: loudness for a platform, the taste of the user."""
from __future__ import annotations

import re
import time
from typing import Optional

from .registry import op

# where a value comes from: the platform itself, or measured and reported by others. Checked 2026-12-29.
PLATFORMS = {
    "spotify": {"lufs": -14.0, "peak": -1.0, "loud_peak": -2.0, "raises_quiet": True, "source": "Spotify for Artists"},
    "soundcloud": {"lufs": -14.0, "peak": -1.0, "loud_peak": -2.0, "raises_quiet": None, "source": "reported as SoundCloud's own figure"},
    "apple_music": {"lufs": -16.0, "peak": -1.0, "raises_quiet": None, "source": "reported by the trade, no public specification"},
    "tidal": {"lufs": -14.0, "peak": -1.0, "raises_quiet": None, "source": "observed, no published figure"},
    "amazon_music": {"lufs": -14.0, "peak": -1.0, "raises_quiet": None, "source": "observed, no published figure"},
    "deezer": {"lufs": -15.0, "peak": -1.0, "raises_quiet": None, "source": "observed, no published figure"},
}
SAFE_FILE = {"Save", "Save New Version"}
NEVER = re.compile(r"\b(quit|exit|close|revert|delete|remove|clear|empty|reset|record|new project|new from|import|replace|bounce|render|freeze|flatten|erase|scripts?|macro)", re.I)


class DeskOps:
    # ---- playing
    def _bars_of(self, section: Optional[str], from_bar: Optional[int], to_bar: Optional[int]) -> tuple[Optional[int], Optional[int]]:
        if section is None:
            return from_bar, to_bar
        if from_bar is not None or to_bar is not None:
            raise ValueError("give a section or bars, not both")
        p = self._p()
        b = p.block(section)
        a, z = p.tempo_map.beat_to_bar(b.start), p.tempo_map.beat_to_bar(b.end)
        return a[0], z[0] + (z[1] > 1e-6)

    @staticmethod
    def _check_bars(a: Optional[int], z: Optional[int]) -> None:
        if (a is not None and a < 1) or (z is not None and z <= (a or 1)):
            raise ValueError("bars count from 1, and to_bar lies behind from_bar (it is the first bar that is not played)")

    @op("cubase", "Play in the open Cubase project, so that the user can listen: from from_bar, or a section of the Nocturne project by name. With loop=true the range up to to_bar repeats (the locators are set). Not while Cubase records.",
        mutates_cubase=True)
    def cubase_play(self, from_bar: Optional[int] = None, to_bar: Optional[int] = None, section: Optional[str] = None, loop: bool = False) -> dict:
        a, z = self._bars_of(section, from_bar, to_bar)
        self._check_bars(a, z)
        if loop and (a is None or z is None):
            raise ValueError("a loop needs from_bar and to_bar, or a section")
        return self._live({"action": "play", "from_bar": a, "to_bar": z if loop else None}, 40)

    @op("cubase", "Stop playback in the open Cubase project. A recording is not touched.", mutates_cubase=True)
    def cubase_stop(self) -> dict:
        return self._live({"action": "halt"}, 40)

    @op("cubase", "Which tracks really sound? Plays a passage of the open project and watches the meters of all tracks: silent ones that are not muted are named. With project_path (the .cpr that is open) Cubase also writes its "
        "MIDI file, and a track that is silent although it has notes here is told apart from one without a part. Finds a wrong MIDI channel, a missing sample library, a closed filter. Takes as long as the passage, once per 32 tracks; at most 64 bars.", mutates_cubase=True)
    def cubase_check_sounding(self, from_bar: Optional[int] = None, to_bar: Optional[int] = None, section: Optional[str] = None, project_path: Optional[str] = None) -> dict:
        a, z = self._bars_of(section, from_bar, to_bar)
        if a is None or z is None:
            raise ValueError("give from_bar and to_bar, or a section")
        self._check_bars(a, z)
        if z - a > 64:
            raise ValueError("at most 64 bars at once")
        job = {"action": "meters", "from_bar": a, "to_bar": z}
        if project_path:
            f = self.cfg.check_path(project_path, must_exist=True)
            if f.suffix.lower() != ".cpr":
                raise ValueError("project_path must be the .cpr file of the project that is open in Cubase")
            job.update(folder=str(f.parent), stem=f.stem)
        r = self._live(job, 120 + (z - a) * 40)
        r["note"] = "levels are positions of a meter, not dB" + ("" if project_path else "; a track without notes in this passage is silent by right: with project_path that is told apart")
        return r

    # ---- switches
    @op("mixing", "Mute, solo and record state of tracks in the open Cubase project: changes = [{track, mute?, solo?, rec?}], read back. Without confirm only the plan.", mutates_cubase=True)
    def cubase_set_switches(self, changes: list[dict], confirm: bool = False) -> dict:
        for c in changes:
            if not c.get("track") or not set(c) <= {"track", "mute", "solo", "rec"} or len(c) < 2 or not all(isinstance(c[k], bool) for k in set(c) - {"track"}):
                raise ValueError("each change needs a track and mute, solo or rec as true or false")
        if not changes:
            raise ValueError("no changes")
        if not confirm:
            now = {t["name"]: t for t in self._live({"action": "desk_state"}, 60)["tracks"]}
            return {"status": "PLAN_ONLY", "plan": [{**c, "now": {k: now[c["track"]][k] for k in c if k != "track"} if c["track"] in now else "no such track"} for c in changes], "next": "after the user's yes call again with confirm=true"}
        return self._live({"action": "switches", "changes": changes}, 40 + 5 * len(changes))

    @op("cubase", "Before an export from Cubase: forgotten solo, mutes, armed tracks, cycle, running transport, names that occur twice (stems would get mixed up). mixer=true also looks at every track: empty instrument slot, fader above 0 dB or closed. "
        "Reads only.", needs_cubase=True)
    def cubase_check_before_export(self, mixer: bool = False) -> dict:
        st = self._live({"action": "desk_state"}, 60)
        tr, stop, look = st["tracks"], [], []
        for key, text, to in (("solo", "solo is on: everything else is missing in the export", stop), ("rec", "armed for recording", look), ("mute", "muted: not in the export", look)):
            if names := [t["name"] for t in tr if t[key]]:
                to.append({"what": text, "tracks": names})
        if st.get("recording"):
            stop.append({"what": "Cubase is recording"})
        elif st.get("playing"):
            look.append({"what": "Cubase is playing"})
        if st.get("cycle"):
            look.append({"what": "cycle is on: the locators are the range of the loop, set them for the export"})
        names = [t["name"] for t in tr]
        if twice := sorted({n for n in names if names.count(n) > 1}):
            look.append({"what": "several tracks have this name", "tracks": twice})
        unseen: list[str] = []
        if mixer:
            for t in self.plugin_slots()["tracks"]:
                if "slots" not in t:
                    unseen.append(t["track"])
                    continue
                if t.get("mute"):
                    continue
                if any(s["slot"] == 0 and not s["plugin"] for s in t["slots"]):
                    look.append({"what": "no instrument in the slot", "tracks": [t["track"]]})
                v = t.get("volume_db")
                if t.get("volume", 1) is not None and t.get("volume", 1) < .01:
                    look.append({"what": "the fader is closed", "tracks": [t["track"]]})
                elif v is not None and v > 0:
                    look.append({"what": f"the fader stands at +{v} dB", "tracks": [t["track"]]})
        return {"ready": not stop, "stop": stop, "look_at": look, "tracks": len(tr),
                **({"mixer_not_looked_at": unseen} if unseen else {}),
                **({"mixer_incomplete": "instruments and faders were looked at for the first 32 tracks only"} if mixer and len(tr) > 32 else {}),
                "not_visible": "locators against the length of the song, tails of reverbs, export settings"}

    # ---- key commands
    @op("cubase", "Search the key commands of Cubase that the bridge can send: words out of category and name (English, as in Edit > Key Commands). allowed=false: Nocturne does not send it.", needs_cubase=True)
    def cubase_find_commands(self, query: str, limit: int = 30) -> dict:
        words = query.casefold().split()
        if not words:
            raise ValueError("give a word to search for")
        every = [tuple(x) for x in self._live({"action": "commands"}, 40)["commands"]]
        hits = [c for c in every if all(w in f"{c[0]} {c[1]}".casefold() for w in words)]
        hits.sort(key=lambda c: (len(c[1]), c))
        return {"found": len(hits), "commands": [{"category": a, "command": b, "allowed": self._allowed(a, b)} for a, b in hits[:max(1, min(limit, 200))]], "all_known_to_the_bridge": len(every)}

    @staticmethod
    def _allowed(category: str, command: str) -> bool:
        return command in SAFE_FILE if category == "File" else not NEVER.search(f"{category} {command}")

    @op("cubase", "Send one key command to the open Cubase project, by exact category and name from cubase_find_commands, for example Edit / Undo or File / Save New Version. It acts on what is selected in Cubase and may open a window. Commands that "
        "delete, close, record, import or render are refused. Without confirm only the plan. Cubase does not say what a command did: look, or read the project again.", mutates_cubase=True)
    def cubase_send_command(self, category: str, command: str, times: int = 1, confirm: bool = False) -> dict:
        if not self._allowed(category, command):
            raise ValueError(f"'{category} / {command}' is not sent by Nocturne: do it by hand in Cubase")
        if not 1 <= times <= 20:
            raise ValueError("times is 1..20")
        if not confirm:
            return {"status": "PLAN_ONLY", "plan": f"{category} / {command} x {times}", "next": "after the user's yes call again with confirm=true"}
        r = self._live({"action": "command", "category": category, "command": command, "times": times}, 40)
        return {"status": "SENT_NOT_PROVED", **{k: r[k] for k in ("sent", "times")}}

    # ---- loudness of a platform
    @op("mastering", "What a streaming platform will do with this master: by how many dB it is turned, whether the true peak leaves room for lossy coding, what to change. platform = spotify, apple_music, tidal, amazon_music, deezer, soundcloud or all. "
        "Every figure says whether it comes from the platform or was only observed. Loudness is a playback level, not a goal: quiet, dynamic music may stay quiet.")
    def mastering_check_platform(self, path: str, platform: str = "all") -> dict:
        names = list(PLATFORMS) if platform == "all" else [platform]
        if not set(names) <= set(PLATFORMS):
            raise ValueError(f"unknown platform. Known: {sorted(PLATFORMS)}")
        a = self.mastering_analyze(path)
        lufs, peak = a["integrated_lufs"], a["true_peak_dbtp"]
        if lufs is None or peak is None or lufs < -70:
            raise ValueError("the file is silent or too short to measure")
        out = {}
        for n in names:
            t = PLATFORMS[n]
            gain, hints = round(t["lufs"] - lufs, 1), []
            top = t.get("loud_peak", t["peak"]) if gain < 0 else t["peak"]
            if peak > top + .05:
                hints.append(f"true peak {peak:.1f} dBTP: at most {top:g}, or lossy coding may clip. Lower the ceiling of the limiter by {peak - top:.1f} dB")
            if gain < -.5:
                hints.append(f"turned down by {-gain:.1f} dB: the loudness above {t['lufs']:g} LUFS is not heard, only the lost dynamics")
            played = lufs + gain
            if gain > .5:
                if t["raises_quiet"]:
                    lift = max(0.0, min(gain, -1.0 - peak))
                    played = lufs + lift
                    hints.append(f"turned up by {lift:.1f} dB" + ("" if lift >= gain - .05 else f", not by {gain:.1f}: the peaks leave no more room"))
                else:
                    played = None
                    hints.append(f"{gain:.1f} dB below the reference: whether quiet music is turned up is not known here")
            out[n] = {"reference_lufs": t["lufs"], "played_at_lufs": None if played is None else round(played, 1), "hints": hints or ["fits"], "figure_from": t["source"]}
        return {"integrated_lufs": round(lufs, 2), "true_peak_dbtp": round(peak, 2), "loudness_range_lu": a["lra_lu"], "platforms": out, "figures_checked": "2026-12-29"}

    # ---- taste
    @op("composition", "Keep what the user thinks of a piece or draft: rating 1..5 and why, in his words. The current project, or variant_id of a draft. composition_explore then stays away from what is like the disliked ones; it does not copy the liked ones. "
        "Only after the user has listened and said it.")
    def composition_rate(self, rating: int, why: str = "", variant_id: Optional[int] = None) -> dict:
        from .compose import variety
        from .ir.model import Project
        from .memory.store import SECRET_PAT
        if not 1 <= rating <= 5:
            raise ValueError("rating is 1..5")
        if SECRET_PAT.search(why):
            raise ValueError("refused: this looks like a password or key")
        if variant_id is None:
            p, key, bold = self._p(), self._p().id, None
            st = self.memory.recall(p.id, "style", "style")
            bold = st[-1]["value"].get("boldness") if st else None
        else:
            d = self.memory.get_variant(variant_id)
            if not isinstance(d, dict) or "ir" not in d or "boldness" not in d:
                raise ValueError(f"{variant_id} is no draft of composition_explore")
            p, bold = Project.model_validate(d["ir"]), d["boldness"]
            key = p.id
        facts = {"tempo": p.tempo_map.points[0].bpm, "style": next(iter(p.style), None), "modes": sorted({b.mode for b in p.blocks if b.mode}), "sections": len(p.blocks), "boldness": bold}
        self.memory.remember("taste", "decision", key, {"title": p.title, "rating": rating, "why": why, "facts": facts, "features": variety.features(p), "at": time.time()})
        return {"kept": p.title, "rating": rating, "judged_so_far": len(self.memory.recall("taste", "decision"))}

    @op("composition", "What the user liked and disliked so far: judged pieces with his reasons, and what the liked and the disliked have in common. A few judgements are no taste: the count is given.")
    def composition_taste(self) -> dict:
        rows = [r["value"] for r in self.memory.recall("taste", "decision")]

        def side(xs: list[dict]) -> dict:
            if not xs:
                return {"pieces": 0}
            f = [x["facts"] for x in xs]
            modes: dict[str, int] = {}
            for x in f:
                for m in x["modes"]:
                    modes[m] = modes.get(m, 0) + 1
            bold = [x["boldness"] for x in f if x["boldness"] is not None]
            return {"pieces": len(xs), "tempo": [min(x["tempo"] for x in f), max(x["tempo"] for x in f)], "modes": dict(sorted(modes.items(), key=lambda x: -x[1])), "boldness": round(sum(bold) / len(bold), 2) if bold else None,
                    "judgements": [{"title": x["title"], "rating": x["rating"], "why": x["why"]} for x in xs[-20:]]}
        return {"liked": side([r for r in rows if r["rating"] >= 4]), "disliked": side([r for r in rows if r["rating"] <= 2]), "between": sum(r["rating"] == 3 for r in rows),
                **({"note": "too few judgements for a rule"} if len(rows) < 8 else {})}

    def _disliked(self) -> list[dict]:
        return [r["value"]["features"] for r in self.memory.recall("taste", "decision") if r["value"]["rating"] <= 2]
