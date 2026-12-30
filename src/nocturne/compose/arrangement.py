"""Composition / Arrangement / Transition engines producing a full MPIR Project.

The piece is planned as CompositionBlocks with an intensity/tension curve. Thematic material is
remembered and transformed (theme A returns augmented / re-moded in the reprise), instruments enter
and leave by role thresholds, registers and densities move with the curve, sections are joined by
generated transitions (harmonic paths, bass approaches, fills, filter / reverb automation) and
modulations are realised with intermediate chords, not transposition.
"""
from __future__ import annotations

import random
from copy import deepcopy
from typing import Any, Sequence

from ..ir.model import (AutomationLane, AutoPoint, ChordEv, Clip, CompositionBlock, Marker, ModulationEv, NoteEv,
                        Project, ScaleEv, TempoMap, TempoPoint, TimeSig, Track)
from ..theory.core import Chord, Note, Scale, TimedChord, notes_from, parse_chord, pc as to_pc, prefers_flats
from . import counterpoint as cpt
from .harmony import chords_to_notes, harmonize, plan_modulation, voice_progression
from .melody import augment, develop, generate_melody, invert, transpose_diatonic
from .parts import arpeggiate, generate_bass, generate_rhythm, sequence
from .styles import blend, get_style
from .variety import harmonic_slots, vary_plan

FUNCTION_INTENSITY = {"intro": .2, "atmosphere": .3, "invocation": .3, "theme_a": .5, "theme_b": .6, "sequence_a": .45,
                      "development": .65, "variation": .55, "build_up": .75, "trance": .7, "procession": .6, "chant": .4,
                      "climax": 1.0, "breakdown": .35, "interlude": .3, "reprise": .6, "outro": .18, "section_a": .5,
                      "section_b": .6, "section_c": .7, "drone_a": .3, "drone_b": .45}

ROLE_THRESHOLDS = {"drone": 0.0, "pad": .25, "bass": .35, "lead": .45, "counter": .55, "rhythm": .4, "arp": .4,
                   "sequence": .3, "choir": .6, "bells": .5}

from .colors import ROLE_PALETTE as _PAL  # one palette for every export

ROLE_COLORS = {r: _PAL[r] for r in ("drone", "pad", "bass", "lead", "counter", "rhythm", "arp", "sequence", "choir", "bells",
                                    "harmony_guide")}

STYLE_ROLES = {
    "dark_ambient": ["drone", "pad", "lead", "counter", "choir", "bells"],
    "ritual_ambient": ["drone", "pad", "lead", "counter", "choir", "rhythm"],
    "dungeon_synth": ["pad", "lead", "counter", "choir", "bass", "rhythm"],
    "dark_berlin_school": ["sequence", "bass", "pad", "lead", "counter", "arp", "rhythm"],
    "dark_synthwave": ["bass", "pad", "lead", "counter", "arp", "rhythm"],
    "dark_cinematic": ["drone", "pad", "bass", "lead", "counter", "choir", "rhythm"],
    "gothic_ambient": ["drone", "pad", "lead", "counter", "choir", "bells"],
    "ethereal_darkwave": ["pad", "bass", "lead", "counter", "arp", "rhythm"],
    "darkwave": ["bass", "pad", "lead", "counter", "rhythm"],
    "cosmic_horror_ambient": ["drone", "pad", "counter", "bells"],
    "dark_space_ambient": ["drone", "pad", "lead", "bells"],
    "experimental_electronic": ["sequence", "pad", "lead", "rhythm"],
    "drone_ambient": ["drone", "pad"],
    "medieval_dark_ambient": ["drone", "lead", "counter", "choir", "rhythm"],
}


def _n(n: Note, offset: float) -> NoteEv:
    return NoteEv(pitch=max(0, min(127, n.pitch)), start=max(0.0, round(n.start - offset, 6)), duration=max(.01, round(n.duration, 6)),
                  velocity=max(1, min(127, n.velocity)), channel=n.channel)


def _scale_vel(notes: list[Note], intensity: float, base: float = .75) -> list[Note]:
    f = base + .45 * intensity
    return [Note(n.pitch, n.start, n.duration, int(max(1, min(127, n.velocity * f))), n.channel) for n in notes]


def plan_sections(style: str, bars_total: int | None = None, sections: Sequence[dict] | None = None, meter: int = 4) -> list[dict]:
    st = get_style(style)
    if sections:
        return [dict(s) for s in sections]
    names = st.sections
    bars_total = bars_total or 64
    per = max(2, bars_total // len(names))
    out = []
    used = 0
    for i, fn in enumerate(names):
        b = per if i < len(names) - 1 else max(2, bars_total - used)
        out.append({"name": fn.replace("_", " ").title(), "function": fn, "bars": b})
        used += b
    return out


def compose_piece(*, title: str = "Nocturne Piece", style: str | dict = "dark_ambient", params: dict | None = None,
                  root: str | int = "D", mode: str | None = None, tempo: float | None = None, meter: int = 4,
                  sections: Sequence[dict] | None = None, bars: int | None = None, roles: Sequence[str] | None = None,
                  seed: int = 1, melody: Sequence | None = None, timbres: dict[str, dict] | None = None,
                  transitions: bool = True, concept: str = "", boldness: float = 0.0, history=None, mode_free: bool | None = None) -> Project:
    """Compose a complete multi-section piece into an MPIR Project (no DAW needed).
    boldness 0: the plain form of the style; up to 1: other sections, lengths, entries, centres, harmonic rhythm, bass and drone. history: see compose/variety.py.
    mode_free: sections may leave the mode; by default only if no mode is given."""
    st = blend(style if isinstance(style, dict) else {style: 1.0}, params or {})
    base_style = list(style)[0] if isinstance(style, dict) else style
    rng = random.Random(seed)
    vary = random.Random(seed * 7919 + 17) if boldness > 0 else None  # its own dice: boldness 0 stays what it was
    root_pc = to_pc(root)
    mode_given = mode is not None if mode_free is None else not mode_free
    mode = mode or max(st.modes, key=st.modes.get)
    lo, hi = st.tempo
    tempo = tempo or round((lo + hi) / 2 + (vary.uniform(-.45, .45) * (hi - lo) * boldness if vary else 0))
    timbres = timbres or {}
    kit = timbres.get('rhythm',{}).get('ezdrummer')
    plan = plan_sections(base_style, bars, sections, meter)
    roles_given = roles is not None
    roles = list(roles or STYLE_ROLES.get(base_style, ["pad", "lead", "counter", "bass"]))
    if vary:
        spare = [r for r in roles if r not in ("pad", "drone", "lead", "sequence")]
        if not roles_given and not timbres and len(roles) > 4 and spare and vary.random() < .6 * boldness:
            roles.remove(vary.choice(spare))
        plan = vary_plan(plan, given=bool(sections), st=st, base_style=base_style, bars=bars or 64, roles=roles, root=root_pc, mode=mode, mode_given=mode_given, rng=vary, boldness=boldness,
                         intensity_of=FUNCTION_INTENSITY, thresholds=ROLE_THRESHOLDS)
    prj = Project(title=title, style=style if isinstance(style, dict) else {style: 1.0}, style_params=params or {}, concept=concept,
                  tempo_map=TempoMap(points=[TempoPoint(beat=0, bpm=tempo)], time_sigs=[TimeSig(bar=1, num=meter, den=4)]))
    tracks: dict[str, Track] = {}
    for i, r in enumerate(roles + ["harmony_guide"]):
        tracks[r] = Track(name=r.replace("_", " ").title(), role=r, color=ROLE_COLORS.get(r), order=i,
                          midi_channel=9 if r == "rhythm" else 0)
    if kit and 'rhythm' in tracks:
        tracks['rhythm'].name='EZdrummer 3 - '+kit['kit']
        tracks['rhythm'].midi_channel=kit['channel']-1
    theme_a: list[Note] | None = notes_from(melody) if melody else None
    theme_b: list[Note] | None = None
    t = 0.0
    prev_block: CompositionBlock | None = None
    prev_scale: Scale | None = None
    for si, sec in enumerate(plan):
        fn = sec.get("function", "theme_a")
        sbars = int(sec.get("bars", 8))
        L = sbars * meter
        intensity = float(sec.get("intensity", FUNCTION_INTENSITY.get(fn, .5)))
        sroot = to_pc(sec.get("root", root_pc))
        smode = sec.get("mode", mode)
        scale = Scale(sroot, smode)
        blk = CompositionBlock(name=sec.get("name", fn), function=fn, start=t, end=t + L, tempo=tempo, meter=(meter, 4),
                               tonal_center=sroot, mode=smode, intensity=intensity, tension=min(1.0, intensity * .8 + st.dissonance * .3),
                               dissonance=st.dissonance, spectral_density=min(1.0, .2 + .7 * intensity))
        active = [r for r in roles if intensity >= ROLE_THRESHOLDS.get(r, .5) or r in sec.get("instruments", [])]
        if sec.get("instruments"):
            active = [r for r in roles if r in sec["instruments"]]
        if "pad" in roles and "pad" not in active and "drone" not in active:
            active.append("pad")
        lead_reg = st.register["lead"]
        if fn == "climax":
            lead_reg = (lead_reg[0] + 5, lead_reg[1] + 5)
        # ---------------------------------------------------------------- melody material
        mel: list[Note] = []
        if "lead" in active:
            if fn in ("theme_a", "sequence_a", "section_a", "chant") or (theme_a is None and fn not in ("intro", "outro")):
                if theme_a is None:
                    theme_a = [Note.from_any(n) for n in generate_melody(scale, bars=min(sbars, 8), meter=meter, style=st, seed=seed,
                                                                           register=lead_reg, timbre=timbres.get("lead"))["notes"]]
                mel = _fit(theme_a, L, scale)
            elif fn in ("theme_b", "section_b"):
                if theme_b is None:
                    contrast = deepcopy(st)
                    contrast.note_values = {k * 2 if k <= 2 else k: v for k, v in st.note_values.items()}
                    theme_b = [Note.from_any(n) for n in generate_melody(scale, bars=min(sbars, 8), meter=meter, style=contrast, seed=seed + 101,
                                                                           register=(lead_reg[0] - 2, lead_reg[1] - 2))["notes"]]
                mel = _fit(theme_b, L, scale)
            elif fn in ("development", "variation", "trance", "procession", "section_c"):
                src = theme_a or []
                frag = [n for n in src if n.start < meter * 2]
                op = rng.choice(["sequence", "inversion", "interval_expand", "rhythm_dotted"])
                dev = develop(frag, scale, op, steps=-1, repeats=3, factor=1.4) if frag else []
                mel = _fit(dev, L, scale)
                blk.notes += f"development by {op} of theme A head; "
            elif fn == "climax":
                src = theme_b or theme_a or []
                mel = _fit(transpose_diatonic(src, scale, 2), L, scale)
            elif fn == "reprise":
                src = theme_a or []
                mel = _fit(augment(src, 1.5) if st.rhythmic_density > .6 else invert(src, scale), L, scale)
                blk.notes += "reprise: theme A transformed; "
            mel = [n for n in mel if n.start < L - 1e-6]
            # re-mode existing material into this block's scale (keep contour by scale degree)
            mel = [Note(scale.snap(n.pitch), n.start, n.duration, n.velocity) for n in mel]
        # ---------------------------------------------------------------- harmony
        slots = harmonic_slots(L, meter, st, vary) if vary and vary.random() < .3 + .7 * boldness else None
        h = harmonize(mel, sroot, smode, meter=meter, style=st, variants=1, seed=seed + si, length_beats=L, surprise=.7 * boldness, history=history, slots=slots)
        chords = [TimedChord(Chord(c["root"], c["quality"], c["bass"]), c["start"], c["duration"]) for c in h["variants"][0]["chords"]]
        voice_progression(chords, scale, *st.register["pad"][:2], voices=4, allow_parallels=st.allow_parallel_fifths)
        # modulation from previous block: replace last bar(s) of previous section harmony with path
        if prev_scale is not None and (prev_scale.root, prev_scale.mode) != (scale.root, scale.mode) and transitions:
            mod = plan_modulation(prev_scale.root, prev_scale.mode, scale.root, scale.mode, meter=meter, bars=2, style=base_style)
            strat = mod["strategies"][0] if mod["strategies"] else None
            if strat:
                path_start = t - 2 * meter
                pchords = [TimedChord(parse_chord(c["symbol"]), path_start + c["start"], c["duration"]) for c in strat["chords"]]
                voice_progression(pchords, scale, *st.register["pad"][:2])
                _replace_harmony_window(tracks, prj, path_start, t, pchords, scale)
                prj.modulations.append(ModulationEv(start=path_start, end=t, from_scale=prev_scale.name(), to_scale=scale.name(),
                                                    strategy=strat["strategy"], chords=[c["symbol"] for c in strat["chords"]]))
        flats = prefers_flats(scale.root, scale.mode)
        for c in chords:
            d = c.as_dict(scale)
            ev = ChordEv(start=t + c.start, duration=c.duration, symbol=c.chord.symbol(flats), root_pc=c.chord.root, quality=c.chord.quality,
                         bass_pc=c.chord.bass, roman=d.get("roman"), function=d.get("function"), voicing=c.voicing)
            blk.harmony.append(ev)
            prj.harmony.append(ev)
        prj.scales.append(ScaleEv(start=t, end=t + L, root_pc=scale.root, mode=scale.mode, name=scale.name()))
        # ---------------------------------------------------------------- parts
        parts: dict[str, list[Note]] = {}
        if "lead" in active and mel:
            parts["lead"] = _scale_vel(mel, intensity)
        if "drone" in active:
            dr = scale.degree_pitch(0, 38)
            parts["drone"] = [Note(dr, 0, L, int(50 + 30 * intensity)), Note(dr + 7 if scale.snap(dr+7)==dr+7 else dr+12, 0, L, int(40 + 25 * intensity))]
            if intensity > .8:
                parts["drone"].append(Note(dr - 12, 0, L, 60))
            if sec.get("drone_kind", "fifth") != "fifth":
                parts["drone"] = _drone(sec["drone_kind"], dr, scale, chords, L, meter, intensity)
        if "pad" in active:
            overlap = min(1.0, float(timbres.get("pad", {}).get("release_s", 0) or 0) * tempo / 60 * .1)
            patch=timbres.get("pad",{})
            sparse=(patch.get("spectral_density") or 0)>.6
            mono=(patch.get("polyphony") or {}).get("chord_vs_single_lufs",10)<2
            pad=[]
            for c in chords:
                voices=c.voicing
                if voices and mono: voices=voices[-1:]
                elif len(voices)>2 and sparse: voices=[voices[0],voices[-1]]
                pad.append(TimedChord(c.chord,c.start,max(c.duration*.65,c.duration-overlap),voices))
            parts["pad"] = _scale_vel(chords_to_notes(pad, 60, overlap=0), intensity * .8)
        if "choir" in active:
            ch = [TimedChord(c.chord, c.start, c.duration, [p + 12 for p in c.voicing[1:]]) for c in chords]
            parts["choir"] = _scale_vel(chords_to_notes(ch, 52), intensity * .7)
        if "bass" in active:
            kind = {"dark_berlin_school": "berlin_sequence", "dark_synthwave": "synthwave", "darkwave": "synthwave",
                    "dungeon_synth": "root", "dark_cinematic": "root_fifth"}.get(base_style, "pedal")
            kind = sec.get("bass_kind", kind)
            if intensity < .4 and kind not in ("pedal", "root"):
                kind = "root"
            parts["bass"] = _scale_vel(generate_bass(chords, scale, kind=kind, meter=meter, seed=seed + si, timbre=timbres.get("bass"),
                                                     tempo_bpm=tempo, approach_next_section=1.0 if si < len(plan) - 1 else None), intensity)
        if "counter" in active and mel and len(mel) > 2:
            role = "atmospheric_slow" if st.rhythmic_density < .6 else "active"
            if fn in ("development",) and st.harmonic_language in ("modal", "functional"):
                role = "imitation"
            cp = cpt.generate_counterpoint(mel, scale, chords=chords, meter=meter, style=base_style, role=role, variants=1, seed=seed + si,
                                           melody_timbre=timbres.get("lead"), counter_timbre=timbres.get("counter"), tempo_bpm=tempo)
            parts["counter"] = _scale_vel([Note.from_any(n) for n in cp["variants"][0]["notes"]], intensity * .9)
            blk.notes += f"counterpoint role={role}; metrics={cp['variants'][0]['metrics']['motion']}; "
        if "arp" in active:
            parts["arp"] = _scale_vel(arpeggiate(chords, rate=.25 if tempo < 110 else .5, direction="updown", octaves=2, seed=seed + si,
                                                 register=st.register["arp"]), intensity)
        if "sequence" in active:
            prof=timbres.get("sequence",{})
            attack=(prof.get("attack_s") or 0)*tempo/60
            rate=next((q for q in (.25,.5,1,2,4) if q>=attack*1.5),4)
            gate=max(.38,min(.96,max(attack/rate*1.2,.7-min(.32,(prof.get("release_s") or 0)*.1))))
            res = sequence(scale, steps=int(sec.get("steps", 16 if si % 2 == 0 else 12)), rate=rate, gate=gate, bars=sbars, meter=meter, seed=seed + si, octave_base=48,
                           probability=.85 + .15 * intensity, mutation=.3, accents=[1, 0, 0, 1, 0, 0, 1, 0], octave_jump_prob=.1 * intensity)
            parts["sequence"] = [Note.from_any(n) for n in res["notes"]]
        if "bells" in active and theme_a:
            head = [n for n in theme_a if n.start < meter][:3]
            bl = []
            for k in range(0, sbars, 4):
                for n in head:
                    bl.append(Note(scale.snap(n.pitch + 12), k * meter + n.start, max(n.duration, 2.0), 50))
            parts["bells"] = [n for n in bl if n.start < L]
        if 'rhythm' in active and kit:
            from ..ezdrummer import STYLES,groove
            kind=sec.get('ezd_kind',STYLES.get(base_style,'sparse'))
            if kind!='off':
                density=float(sec.get('ezd_density',intensity))
                if timbres['rhythm'].get('release_s',0) and timbres['rhythm']['release_s']>3:
                    density=min(.4,density)
                hits=groove(kit['notes'],sbars,kind,density,seed+si,transitions and si<len(plan)-1,kit['channel'],meter)
                if density>0 and not hits:raise ValueError('Kit has no usable hits for '+kind)
                parts['rhythm']=[Note.from_any(n) for n in hits]
                blk.rhythm=dict(kind=kind,ezdrummer=kit,drum_map_assumed_general_midi=False)
        elif "rhythm" in active:
            kind = st.rhythm if st.rhythm != "none" else "sparse"
            r = generate_rhythm(bars=sbars, meter=meter, kind=kind, seed=seed + si, density=intensity,
                                fill_last_bar=transitions and si < len(plan) - 1, humanize=.4, timbre=timbres.get("rhythm"), tempo_bpm=tempo)
            parts["rhythm"] = [Note.from_any(n) for n in r["notes"]]
            blk.rhythm = {"kind": kind, "drum_map_assumed_general_midi": r["drum_map_assumed_general_midi"]}
        # harmony guide (one note per chord: root + chord tones, for Cubase/Scaler)
        parts["harmony_guide"] = chords_to_notes(chords, 70)
        # write clips
        for role, notes in parts.items():
            trk = tracks[role]
            clip = Clip(name=f"{blk.name} {role}", start=t, length=L, notes=[_n(n, 0) for n in notes if n.start < L - 1e-6],
                        source="generated", block_id=blk.id,
                        generator={"engine": role, "seed": seed + si, "style": st.name, "scale": scale.name()})
            if kit and role=='rhythm':
                clip.generator.update(engine='ezdrummer',kit=kit,kind=blk.rhythm['kind'])
            if clip.notes:
                trk.clips.append(clip)
                blk.instrumentation.append(trk.id)
        if "lead" in parts:
            blk.melody_track_ids = [tracks["lead"].id]
        if "counter" in parts:
            blk.counterpoint_track_ids = [tracks["counter"].id]
        if "bass" in parts:
            blk.bass_track_ids = [tracks["bass"].id]
        prj.blocks.append(blk)
        prj.markers.append(Marker(beat=t, end_beat=t + L, name=blk.name))
        if prev_block is not None:
            prev_block.links.append({"to": blk.id, "type": "transition"})
            blk.links.append({"from": prev_block.id, "type": "transition"})
        prev_block, prev_scale = blk, scale
        t += L
    # ---------------------------------------------------------------- automation (dramaturgy)
    _dramaturgy_automation(prj, tracks, st, meter)
    prj.tracks = [tr for tr in tracks.values() if tr.clips or tr.automation]
    prj.record("compose_piece", f"composed {len(prj.blocks)} sections, {len(prj.tracks)} tracks", [b.id for b in prj.blocks],
               reason=f"style={st.name} seed={seed}" + (f" boldness={boldness}" if boldness else ""))
    return prj


def _drone(kind: str, root: int, scale: Scale, chords: list[TimedChord], L: float, meter: int, intensity: float) -> list[Note]:
    v = int(48 + 28 * intensity)
    if kind == "octave":
        return [Note(root, 0, L, v), Note(root + 12, 0, L, v - 12)]
    if kind == "restrike":  # breathes every four bars, root and fifth in turn
        step, up = 4 * meter, root + 7 if scale.contains(root + 7) else root + 12
        return [Note(root if k % 2 == 0 else up, k * step, min(step, L - k * step), v) for k in range(int(-(-L // step)))]
    if kind == "follow":  # goes with the roots of the harmony
        out: list[Note] = []
        for c in chords:
            p = root - 5 + (c.chord.root - (root - 5)) % 12
            if out and out[-1].pitch == p and abs(out[-1].end - c.start) < 1e-6:
                out[-1] = Note(p, out[-1].start, out[-1].duration + c.duration, v)
            else:
                out.append(Note(p, c.start, c.duration, v))
        return out
    late = min(L / 2, max(meter, round(L / 4 / meter) * meter))  # the section begins without ground
    return [Note(root, late, L - late, v), Note(root + 12, late, L - late, v - 14)]


def _fit(notes: Sequence[Note], L: float, scale: Scale) -> list[Note]:
    """Repeat/trim material to section length (loops with diatonic variation on repeats)."""
    ns = notes_from(notes)
    if not ns:
        return []
    s0 = ns[0].start
    ns = [Note(n.pitch, n.start - s0, n.duration, n.velocity) for n in ns]
    span = max(n.end for n in ns)
    span = max(span, 1.0)
    import math
    span = math.ceil(span / 4 - 1e-9) * 4
    out = []
    k = 0
    while k * span < L - 1e-6:
        src = ns if k % 2 == 0 else transpose_diatonic(ns, scale, -1 if k % 4 == 1 else 1)
        for n in src:
            st_ = n.start + k * span
            if st_ < L - 1e-6:
                out.append(Note(n.pitch, st_, min(n.duration, L - st_), n.velocity))
        k += 1
    return out


def _replace_harmony_window(tracks, prj: Project, a: float, b: float, chords: list[TimedChord], scale: Scale):
    """Overwrite pad / harmony-guide notes inside [a,b) with the modulation path (previous block)."""
    for role in ("pad", "harmony_guide", "choir"):
        tr = tracks.get(role)
        if not tr or not tr.clips:
            continue
        clip = tr.clips[-1]
        if not clip.start - 1e-6 <= a < clip.start + clip.length - 1e-6:
            continue  # this voice is silent in the section that modulates: its last clip lies further back
        rel_a, rel_b = a - clip.start, b - clip.start
        kept = []
        for n in clip.notes:
            if n.start >= rel_a - 1e-6:
                continue
            if n.start + n.duration > rel_a:
                n = NoteEv(**{**n.model_dump(), "duration": max(.01, rel_a - n.start)})
            kept.append(n)
        for c in chords:
            for p in (c.voicing if role != "choir" else [x + 12 for x in c.voicing[1:]]):
                kept.append(NoteEv(pitch=p, start=round(c.start - clip.start, 6), duration=c.duration, velocity=58))
        clip.notes = sorted(kept, key=lambda n: (n.start, n.pitch))
        clip.generator["modulation_path"] = True
    flats = prefers_flats(scale.root, scale.mode)
    prj.harmony = [h for h in prj.harmony if not (a - 1e-6 <= h.start < b - 1e-6)]
    for c in chords:
        prj.harmony.append(ChordEv(start=c.start, duration=c.duration, symbol=c.chord.symbol(flats), root_pc=c.chord.root,
                                   quality=c.chord.quality, bass_pc=c.chord.bass, voicing=c.voicing, function="modulation"))
    prj.harmony.sort(key=lambda h: h.start)


def _dramaturgy_automation(prj: Project, tracks: dict[str, Track], st, meter: int):
    """Volume arcs per block for every active role, and semantic filter/space lanes for later binding."""
    for role, tr in tracks.items():
        if role == "harmony_guide":
            continue
        pts: list[AutoPoint] = []
        for blk in prj.blocks:
            if tr.id not in blk.instrumentation:
                continue
            base = .55 + .35 * blk.intensity
            fade = min(2 * meter, (blk.end - blk.start) / 4)
            pts += [AutoPoint(beat=blk.start, value=round(base * .85, 3), shape="slow"),
                    AutoPoint(beat=blk.start + fade, value=round(base, 3), shape="linear"),
                    AutoPoint(beat=blk.end - fade, value=round(base, 3), shape="slow"),
                    AutoPoint(beat=blk.end, value=round(base * .9, 3))]
        if pts:
            tr.automation.append(AutomationLane(target="volume", units="fader_normalized", points=pts, purpose="section dynamics"))
    for role in ("pad", "sequence", "arp", "drone"):
        tr = tracks.get(role)
        if not tr or not tr.clips:
            continue
        pts = []
        for blk in prj.blocks:
            if tr.id not in blk.instrumentation:
                continue
            open_ = .25 + .6 * blk.intensity
            pts += [AutoPoint(beat=blk.start, value=round(open_ * .8, 3), shape="slow"),
                    AutoPoint(beat=(blk.start + blk.end) / 2, value=round(open_, 3), shape="slow"),
                    AutoPoint(beat=blk.end, value=round(open_ * .9, 3))]
        tr.automation.append(AutomationLane(target="plugin_param", param_name="filter_cutoff", points=pts,
                                            purpose="semantic lane: bind to a real cutoff/macro parameter after plugin scan"))


# ----------------------------------------------------------------------------- transitions
def analyze_transition(prj: Project, a_key: str, b_key: str) -> dict:
    a, b = prj.block(a_key), prj.block(b_key)
    sa = Scale(a.tonal_center or 0, a.mode or "natural_minor")
    sb = Scale(b.tonal_center or 0, b.mode or "natural_minor")
    common = sorted(set(sa.pcs) & set(sb.pcs))
    last_ch = a.harmony[-1].symbol if a.harmony else None
    first_ch = b.harmony[0].symbol if b.harmony else None
    ins_a, ins_b = set(a.instrumentation), set(b.instrumentation)
    names = {t.id: t.role for t in prj.tracks}
    return {"from": a.name, "to": b.name, "from_scale": sa.name(), "to_scale": sb.name(), "same_centre": sa.root == sb.root,
            "common_pitch_classes": common, "last_chord": last_ch, "first_chord": first_ch,
            "intensity_change": round(b.intensity - a.intensity, 2), "density_change": round(b.spectral_density - a.spectral_density, 2),
            "tempo": [a.tempo, b.tempo], "meter": [a.meter, b.meter],
            "entering": sorted(names.get(i, i) for i in ins_b - ins_a), "leaving": sorted(names.get(i, i) for i in ins_a - ins_b),
            "continuing": sorted(names.get(i, i) for i in ins_a & ins_b)}


def suggest_transitions(prj: Project, a_key: str, b_key: str, style: str | None = None) -> dict:
    an = analyze_transition(prj, a_key, b_key)
    a, b = prj.block(a_key), prj.block(b_key)
    stname = style or (list(prj.style)[0] if prj.style else "dark_ambient")
    meter = a.meter[0]
    rising = an["intensity_change"] > .15
    falling = an["intensity_change"] < -.15
    opts = []
    mod = None
    if not an["same_centre"] or a.mode != b.mode:
        mod = plan_modulation(a.tonal_center, a.mode, b.tonal_center, b.mode, meter=meter, bars=2, style=stname)
    def add(kind, logic, bars, contrast, harmonic, parts, automation, effect):
        opts.append({"kind": kind, "logic": logic, "duration_bars": bars, "contrast": contrast, "harmonic_changes": harmonic,
                     "midi_parts": parts, "automation": automation, "emotional_effect": effect})
    if an["common_pitch_classes"]:
        pedal = an["common_pitch_classes"][0] if (b.tonal_center not in an["common_pitch_classes"]) else b.tonal_center
        add("pedal_tone", f"hold pitch class {pedal} common to both sections under the harmonic change", 2, .25,
            "harmony changes over a held common tone", ["drone/pad pedal note across boundary"], ["pad volume dip -3 dB at boundary"],
            "continuity, suspended breath")
    if mod:
        for s in mod["strategies"][:3]:
            add(s["strategy"], s["logic"], 2, s["contrast"], [c["symbol"] for c in s["chords"]], ["pad/harmony path", "bass approach"],
                ["filter cutoff dip and reopen"], "guided change of colour" if s["contrast"] < .5 else "dramatic shift")
    add("reverb_tail", "outgoing instruments are cut while their reverb/delay tails carry into the next section", 1, .5,
        "none (space carries the boundary)", ["outgoing parts end 1 bar early"], ["reverb send +6 dB over last bar", "volume cut at boundary"],
        "dissolving, spacious")
    add("filter_sweep", ("open" if rising else "close") + " the pad/sequence filter across the boundary", 2, .45, "none",
        [], [f"filter cutoff {'rise' if rising else 'fall'} over 2 bars"], "energy " + ("build" if rising else "release"))
    if rising:
        add("rhythmic_density", "increase rhythmic density and add a fill into the downbeat", 1, .6, "none",
            ["drum fill", "bass 8ths"], ["hi-pass on pads rising then reset"], "anticipation")
    if falling:
        add("timbral_morph", "cross-fade the outgoing texture into the incoming one with overlapping envelopes", 2, .3, "none",
            ["overlap last/first chord"], ["equal-power cross-fade of track volumes"], "melting, introspective")
    add("emerging_motif", "first motif cell of the next section appears quietly (bells/counter) in the last bars", 2, .35, "none",
        ["motif fragment in counter/bells"], ["counter volume swell"], "foreshadowing")
    add("reverse_texture", "reverse swell of the next section's first chord leading into the downbeat", 1, .55, "none",
        ["reverse swell note (bounce it and use Process > Reverse in Cubase)"], ["volume swell"], "suction into the next section")
    return {"analysis": an, "options": opts}


def generate_transition(prj: Project, a_key: str, b_key: str, kind: str, bars: int = 2) -> dict:
    """Realise a transition option as editable clips + automation inside the IR."""
    a, b = prj.block(a_key), prj.block(b_key)
    meter = a.meter[0]
    boundary = a.end
    start = boundary - bars * meter
    created = []
    sb = Scale(b.tonal_center or 0, b.mode or "natural_minor")
    pad = next((t for t in prj.tracks if t.role in ("pad", "drone")), None)
    if kind in ("pedal_tone",):
        common = sorted(set(Scale(a.tonal_center or 0, a.mode or "natural_minor").pcs) & set(sb.pcs))
        pcv = b.tonal_center if b.tonal_center in common else (common[0] if common else sb.root)
        p = sb.degree_pitch(sb.pcs.index(pcv) if pcv in sb.pcs else 0, 38)
        tr = pad or _ensure_track(prj, "drone")
        clip = Clip(name=f"transition pedal {a.name}->{b.name}", start=start, length=bars * meter * 2,
                    notes=[NoteEv(pitch=p, start=0, duration=bars * meter * 2, velocity=56)], generator={"engine": "transition", "kind": kind})
        tr.clips.append(clip)
        created.append(clip.id)
    elif kind in ("pivot_chord", "common_tone_pedal", "modal_degree_substitution", "chromatic_voice_leading", "chromatic_mediant"):
        mod = plan_modulation(a.tonal_center, a.mode, b.tonal_center, b.mode, meter=meter, bars=bars)
        strat = next((s for s in mod["strategies"] if s["strategy"] == kind), None)
        if not strat:
            raise ValueError(f"strategy {kind} not available between these sections")
        tr = pad or _ensure_track(prj, "pad")
        notes = [NoteEv(pitch=p, start=c["start"], duration=c["duration"], velocity=58) for c in strat["chords"] for p in c["voicing"]]
        clip = Clip(name=f"modulation {kind}", start=start, length=bars * meter, notes=notes, generator={"engine": "modulation", "kind": kind})
        tr.clips.append(clip)
        created.append(clip.id)
        prj.modulations.append(ModulationEv(start=start, end=boundary, from_scale=mod["from"], to_scale=mod["to"], strategy=kind,
                                            chords=[c["symbol"] for c in strat["chords"]]))
    elif kind in ("filter_sweep", "reverb_tail", "timbral_morph", "rhythmic_density", "emerging_motif", "reverse_texture"):
        tr = pad or (prj.tracks[0] if prj.tracks else _ensure_track(prj, "pad"))
        rising = b.intensity > a.intensity
        if kind == "filter_sweep":
            pts = [AutoPoint(beat=start, value=.35 if rising else .85, shape="slow"), AutoPoint(beat=boundary, value=.9 if rising else .3)]
            lane = AutomationLane(target="plugin_param", param_name="filter_cutoff", points=pts, purpose=f"transition {a.name}->{b.name}")
        elif kind == "reverb_tail":
            pts = [AutoPoint(beat=start, value=.5), AutoPoint(beat=boundary - .01, value=.85), AutoPoint(beat=boundary + meter, value=.5)]
            lane = AutomationLane(target="plugin_param", param_name="reverb_mix", points=pts, purpose=f"tail carry {a.name}->{b.name}")
        else:
            pts = [AutoPoint(beat=start, value=.8, shape="slow"), AutoPoint(beat=boundary, value=.55 if kind == "timbral_morph" else .9)]
            lane = AutomationLane(target="volume", units="fader_normalized", points=pts, purpose=f"{kind} {a.name}->{b.name}")
        tr.automation.append(lane)
        created.append(lane.id)
        if kind == "emerging_motif":
            lead = next((t for t in prj.tracks if t.role == "lead"), None)
            src = []
            if lead:
                for c in lead.clips:
                    if c.block_id == b.id:
                        src = [n for n in c.notes if n.start < meter][:4]
                        break
            if src:
                bt = next((t for t in prj.tracks if t.role in ("bells", "counter")), None) or _ensure_track(prj, "bells")
                clip = Clip(name="emerging motif", start=start + meter, length=meter,
                            notes=[NoteEv(pitch=min(127, n.pitch + 12), start=n.start, duration=n.duration, velocity=40) for n in src],
                            generator={"engine": "transition", "kind": kind})
                bt.clips.append(clip)
                created.append(clip.id)
        if kind == "rhythmic_density":
            rt = next((t for t in prj.tracks if t.role == "rhythm"), None) or _ensure_track(prj, "rhythm")
            from .parts import GM_DRUMS, generate_fill
            kit=next((bl.rhythm.get('ezdrummer') for bl in prj.blocks if bl.rhythm and bl.rhythm.get('ezdrummer')),None)
            if kit:
                from ..ezdrummer import groove
                hits=groove(kit['notes'],2,'ritual',.8,7,True,kit['channel'],meter)
                fill=[Note.from_any(dict(h,start=h['start']-meter)) for h in hits if h['start']>=2*meter-1]
                if not fill:raise ValueError('No mapped drums for transition')
                if any(boundary-meter<=c.start+n.start<boundary for c in rt.clips for n in c.notes):
                    raise ValueError('Existing rhythm in transition bar. Edit the section fill instead.')
            else:
                fill = generate_fill(0, meter, GM_DRUMS, random.Random(7), "cinematic")
            clip = Clip(name="transition fill", start=boundary - meter, length=meter, notes=[_n(n, 0) for n in fill],
                        generator={"engine": "transition", "kind": kind})
            rt.clips.append(clip)
            created.append(clip.id)
    else:
        raise KeyError(f"unknown transition kind {kind}")
    prj.record("transition_generate", f"{kind} between {a.name} and {b.name}", created)
    return {"created": created, "kind": kind, "start_beat": start, "boundary_beat": boundary}


def _ensure_track(prj: Project, role: str) -> Track:
    for t in prj.tracks:
        if t.role == role:
            return t
    t = Track(name=role.title(), role=role, color=ROLE_COLORS.get(role), order=len(prj.tracks))
    prj.tracks.append(t)
    return t


def arrangement_analysis(prj: Project) -> dict:
    """Dramaturgy report: intensity curve, entries/exits, climax placement, contrast, repetition."""
    out = []
    for i, b in enumerate(prj.blocks):
        roles = sorted({t.role for t in prj.tracks if t.id in b.instrumentation})
        n_notes = sum(len(c.notes) for t in prj.tracks for c in t.clips if c.block_id == b.id)
        dens = n_notes / max(1, (b.end - b.start))
        out.append({"block": b.name, "function": b.function, "bars": (b.end - b.start) / b.meter[0], "intensity": b.intensity,
                    "roles": roles, "note_density_per_beat": round(dens, 2), "scale": f"{b.tonal_center}:{b.mode}"})
    suggestions = []
    if out:
        peak = max(range(len(out)), key=lambda i: out[i]["intensity"])
        pos = peak / max(1, len(out) - 1)
        if not .5 <= pos <= .85:
            suggestions.append(f"climax at {pos:.0%} of the form; most dark forms place it between 55% and 80%")
        for x, y in zip(out, out[1:]):
            if x["roles"] == y["roles"] and abs(x["intensity"] - y["intensity"]) < .05:
                suggestions.append(f"'{x['block']}' and '{y['block']}' have identical texture and intensity: add contrast")
    hashes = {}
    for t in prj.tracks:
        for c in t.clips:
            hashes.setdefault((t.id, c.content_hash()), []).append(c.name)
    dup = [v for v in hashes.values() if len(v) > 1]
    if dup:
        suggestions.append(f"{len(dup)} identical clips repeated verbatim; consider variation")
    return {"sections": out, "modulations": [m.model_dump() for m in prj.modulations], "suggestions": suggestions}
