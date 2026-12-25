"""0.9.0: one-voice parts as pattern events of the Melodic Pattern Sequencer: plan, step entry, proof, and the bass under other voices."""
import json
from pathlib import Path

import numpy as np
import pytest
from test_051_cubase_live import FakeCubase, rig  # noqa: F401 - fixture

from nocturne import cubase_live_worker as w, cubase_patterns as cp
from nocturne.audio import part_sound
from nocturne.compose import low_line
from nocturne.theory.core import Note

D_PHR = {"root": "D", "scale": "Phrygian"}
CH = [{"start": 0, "end": 16, "chord": "Dm"}, {"start": 16, "end": 32, "chord": "Eb"}]
PARTS = [{"start": 0, "end": 8, "letter": "A"}, {"start": 8, "end": 32, "letter": "B"}]
SC = [{"start": 0, "end": 24, **D_PHR}, {"start": 24, "end": 32, "root": "F", "scale": "Locrian"}]


def pulse(a, z, step=.5, pitch=38, dur=.4, vel=80):
    n = round((z - a) / step)
    return [Note(pitch, a + i * step, dur, vel) for i in range(n)]


# ------------------------------------------------------------------ plan
def test_a_pattern_per_chord_cut_at_parts_and_scales():
    s = cp.spans(CH, PARTS, SC)
    assert [(x["name"], x["start"], x["end"], x["root"], x["scale"]) for x in s] == [
        ("A1 Dm", 0, 8, "D", "Phrygian"), ("B1 Dm", 8, 16, "D", "Phrygian"), ("B2 Eb", 16, 24, "D", "Phrygian"), ("B3 Eb", 24, 32, "F", "Locrian")]


def test_the_coarsest_resolution_that_fits_with_gates_ties_and_rests():
    ns = [Note(38, 0, 1.5, 90), Note(38, 1.5, .4, 80), Note(41, 3, .5, 70), Note(41, 4, 1.4, 70)]
    p = cp.plan(ns, cp.spans([{"start": 0, "end": 8, "chord": "Dm"}], [], SC))["patterns"][0]
    assert (p["resolution"], p["count"], p["ties"], p["gate"], p["gate_exceptions"]) == ("1/8", 16, [[1, 3], [9, 11]], 100, {4: 80, 9: 80})
    assert cp.entry(p) == [[38, 90, 3], [38, 80, 1], None, None, [41, 70, 1], None, [41, 70, 3]] and cp.entry(p, 4, 6) == [[38, 80, 1]]
    with pytest.raises(ValueError, match="begin at step 1"):
        cp.entry(p, 2)
    assert [(n.pitch, n.start, round(n.duration, 3), n.velocity) for n in cp.sounding(p)] == [(38, 0, 1.5, 90), (38, 1.5, .4, 80), (41, 3, .5, 70), (41, 4, 1.4, 70)], "the gate shortens only the last step of a long note"
    assert cp.plan(pulse(0, 8, .25, dur=.16), cp.spans(CH[:1], [], SC))["patterns"][0]["resolution"] == "1/16"
    assert cp.plan([Note(38, 0, .05, 80)], cp.spans(CH[:1], [], SC))["patterns"][0]["resolution"] == "1/32"  # a short note needs a short step


def test_long_spans_are_halved_and_equal_patterns_named():
    song = [{"start": 0, "end": 64, "chord": "Dm"}]
    ps = cp.plan(pulse(0, 64, .25, dur=.2), cp.spans(song, [], []))["patterns"]
    assert [(p["name"], p["count"]) for p in ps] == [("P1 Dm a", 128), ("P1 Dm b", 128)] and ps[1]["same_as"] == "P1 Dm a"


def test_what_cannot_become_a_pattern_is_refused():
    s = cp.spans(CH, PARTS, SC)
    for ns, why in (([Note(38, 0, 1, 80), Note(41, 0, 1, 80)], "one voice"), ([Note(38, 1 / 5, .3, 80)], "straight or triplet steps"), ([Note(38, 6, 4, 80)], "beyond the end"), ([Note(38, 40, 1, 80)], "outside the chords")):
        with pytest.raises(ValueError, match=why):
            cp.plan(ns, s)
    with pytest.raises(ValueError, match="no scale"):
        cp.scale("D", "Hijaz")
    assert cp.scale("Eb", "natural_minor")["scale"] == "Aeolian (nat. minor)" and cp.scale("D", "phrygian")["pcs"] == [0, 2, 3, 5, 7, 9, 10]


def test_notes_outside_the_scale_are_told():
    p = cp.plan([Note(38, 0, 1.2, 80), Note(38, 1, .5, 80)], cp.spans(CH[:1], [], SC))["patterns"][0]
    assert p["lengths_changed"] == [{"step": 1, "beats_wanted": 1.2, "beats_in_pattern": 1.0}], "a note ends where the next begins, and it is told"
    p = cp.plan([Note(42, 0, .5, 80), Note(38, 1, .5, 80)], cp.spans(CH[:1], [], SC))["patterns"][0]
    assert p["outside_scale"] == [42]


def test_steps_tell_the_order_that_works():
    ps = cp.plan(pulse(0, 32), cp.spans(CH, PARTS, SC))["patterns"]
    t = cp.steps_ru("Bass", ps)
    assert t.index("Root Note и Scale поставить, пока паттерн пуст") < t.index("Step Input и Record") and "| B3 Eb | 7–8 | 16 | 1/8 | F | Locrian |" in t


# ------------------------------------------------------------------ proof
def test_the_check_tells_what_went_wrong():
    ps = cp.plan(pulse(0, 32), cp.spans(CH, PARTS, SC))["patterns"]
    good = [n for p in ps for n in cp.sounding(p)]
    assert cp.check(ps, good)["exact"]
    up = [Note(n.pitch + 2, n.start, n.duration, n.velocity) if n.start < 8 else n for n in good]  # seen live: root D chosen after the notes
    r = cp.check(ps, up)
    assert not r["exact"] and "Note down 2 times" in r["patterns"][0]["hint"] and all(x["exact"] for x in r["patterns"][1:])
    one = [Note(39, n.start, n.duration, n.velocity) if n.start == 16 else n for n in good]
    assert "another scale" in cp.check(ps, one)["patterns"][2]["hint"]
    gone = cp.check(ps, [n for n in good if n.start < 24])["patterns"][3]
    assert "not placed" in gone["hint"] and gone["missing"] == 16
    assert cp.check(ps, [*good, Note(50, 40, 1, 80)])["notes_outside_the_patterns"] == 1


# ------------------------------------------------------------------ operations, with the model of Cubase
@pytest.fixture
def pat(rig, monkeypatch):  # noqa: F811
    from nocturne import cubase_live as cl
    old = cl.run_worker
    rig.editor = []

    def worker(python, job, timeout):
        if job["action"] != "steps":
            return old(python, job, timeout)
        f = rig.fake
        with monkeypatch.context() as m:
            m.setattr(f, "send", lambda x: rig.editor.append((x.type, x.note, x.velocity)), raising=False)
            m.setattr(f, "request", lambda op, **a: rig.editor.append((a["category"], a["command"])), raising=False)
            try:
                return w.Live(f, "", "", f.sleep, f.now).enter_steps(json.loads(json.dumps(job["steps"])))
            except w.LiveError as e:
                return {"ok": False, "problem": str(e)}
    monkeypatch.setattr(cl, "run_worker", worker)
    return rig


def editor(events, count):
    """The Pattern Editor in Step Input, as seen live: a key fills the step and moves on when it is let go, held over 'Right' it grows."""
    out, at, held = [None] * count, 0, None
    for e in events:
        if e[0] == "note_on":
            held = out[at] = [e[1], e[2], 1]
        elif e[0] == "note_off":
            at, held = at + 1, None
        else:
            at += 1
            if held:
                held[2] += 1
    return out


CHORDS = [{"bar": 1, "bars": 4, "chord": "Dm"}, {"bar": 5, "bars": 4, "chord": "Gm"}]
SCALES = [{"from_bar": 1, "to_bar": 8, **D_PHR}]


def test_plan_enter_and_check(pat):
    fake = pat.fake
    bass = [{"pitch": n[0], "start": n[1], "duration": n[2], "velocity": n[3]} for n in w.parse_tracks(_mid(fake))["Bass"]["notes"]]
    r = pat.cubase_pattern_plan("Bass", notes=bass, chords=CHORDS, scales=SCALES)
    assert r["status"] == "PLAN_ONLY" and [p["name"] for p in r["patterns"]] == ["P1 Dm", "P2 Gm"] and not r["problems"], r
    assert Path(r["files"]["steps"]).exists() and Path(r["files"]["midi"]).exists()
    e = pat.cubase_pattern_enter(r["plan_id"], 1)
    assert e["status"] == "PLAN_ONLY" and not pat.editor and e["set_first"]["root"] == "D"
    e = pat.cubase_pattern_enter(r["plan_id"], 1, confirm=True)
    p = json.loads(Path(r["files"]["plan"]).read_text(encoding="utf-8"))["patterns"][0]
    assert e["status"] == "MANUAL_ACTION_REQUIRED" and e["sent"]["notes"] == sum(bool(s) for s in p["steps"])
    assert editor(pat.editor, p["count"]) == [s and [s["pitch"], s["velocity"], s["steps"]] for s in p["steps"]] and p["ties"], "long notes are held"
    c = pat.cubase_pattern_check(r["plan_id"], pat.cpr)
    assert c["status"] == "VERIFIED_IN_CUBASE" and c["read"] == len(bass), c
    c = pat.cubase_pattern_check(r["plan_id"], pat.cpr, track="Nobody")
    assert c["status"] == "FAILED" and "another name" in c["why"]


def _mid(fake):
    f = fake.folder / "src_check.mid"
    fake.write(f)
    return f.read_bytes()


def test_nothing_is_entered_while_cubase_plays(pat):
    r = pat.cubase_pattern_plan("Bass", notes=[{"pitch": 38, "start": 0, "duration": 1, "velocity": 80}], chords=CHORDS, scales=SCALES)
    pat.fake.vals["transport.play"] = 1.0
    with pytest.raises(RuntimeError, match="stop it first"):
        pat.cubase_pattern_enter(r["plan_id"], 1, confirm=True)
    assert not pat.editor
    with pytest.raises(ValueError, match="1..1"):
        pat.cubase_pattern_enter(r["plan_id"], 2)


def test_the_last_track_can_be_selected_beside_deleted_ones(rig):  # noqa: F811
    """Seen live: after 'Remove Track' the bridge still lists the track, selecting it as the neighbour never comes true."""
    f = rig.fake
    real = f.set
    f.tracks.append({"name": "Sequence", "parts": []})
    n = len(f.tracks)
    f.bank_channels = lambda: [{"name": t["name"]} for t in f.tracks] + [{"name": "Removed"}]

    def ghost(k, v):
        if k == f"ch{n}.selected":
            f.vals[k] = v  # only the mirror of the bridge believes it
            return
        real(k, v)
    f.set = ghost
    live = w.Live(f, "", "", f.sleep, f.now)
    assert live.select("Sequence") == n - 1


# ------------------------------------------------------------------ the bass
def song(*rows):
    return [{"start": (b - 1) * 4, "end": (b - 1 + n) * 4, "chord": c, "root": r, "tones": t, "part": p} for b, n, c, r, t, p in rows]


DM, EB, GM = (2, 5, 9), (3, 7, 10), (7, 10, 2)


def test_bass_avoids_the_root_that_rubs_against_a_drone():
    voices = {"Drone": [Note(38, 0, 48, 60)]}
    ns, why = low_line.bass(song((1, 4, "Dm", 2, DM, "A"), (5, 4, "Eb", 3, EB, "A"), (9, 4, "Gm", 7, GM, "A")), voices, {"A": "pulse"})
    assert [x["anchor"] % 12 for x in why] == [2, 7, 7] and "Drone" in why[1]["why"] and why[0]["why"] == "root"
    assert not any(low_line.rubs(n.pitch, n.start, n.end, voices) for n in ns) and all(24 <= n.pitch <= 38 for n in ns)
    assert all(a.end <= b.start + 1e-6 for a, b in zip(ns, ns[1:]))


def test_no_muddy_third_with_a_low_sequence():
    voices = {"Sequence": [Note(34, i * .25, .2, 60) for i in range(64)]}
    assert low_line.anchor(GM, 7, 0, 16, voices, 24, 38) % 12 != 7


@pytest.mark.parametrize("groove", sorted(low_line.GROOVES))
def test_every_groove_becomes_clean_patterns(groove):
    rows = song((1, 4, "Dm", 2, DM, "A"), (5, 4, "Gm", 7, GM, "A"))
    ns, _ = low_line.bass(rows, {}, {"A": groove})
    r = cp.plan(ns, cp.spans(rows, [], [{"start": 0, "end": 32, **D_PHR}]))
    assert not any(p["lengths_changed"] or p["outside_scale"] for p in r["patterns"]) and all(p["resolution"] in ("1/2", "1/4", "1/8") for p in r["patterns"])
    back = [n for p in r["patterns"] for n in cp.sounding(p)]
    assert [(n.pitch, n.start) for n in back] == [(n.pitch, n.start) for n in ns]


def test_silent_parts_and_unknown_names():
    rows = song((1, 4, "Dm", 2, DM, "A"), (5, 4, "Gm", 7, GM, "B"))
    assert min(n.start for n in low_line.bass(rows, {}, {"B": "hold"})[0]) == 16
    ns, why = low_line.bass(rows, {}, {"A": "drive", "B": "drive", "5-8": "hold"})
    assert [x["groove"] for x in why] == ["drive", "hold"] and [n.velocity for n in ns if n.start >= 16] == [84, 78, 76, 70], "bars win over parts, the end fades"
    with pytest.raises(ValueError, match="no such part"):
        low_line.bass(rows, {}, {"Z": "hold"})
    with pytest.raises(ValueError, match="no such groove"):
        low_line.bass(rows, {}, {"A": "polka"})


def test_bass_operation_reads_an_export_and_the_sequence(pat):
    d = pat.cfg.ws / "scaler" / "exports" / "X"
    d.mkdir(parents=True)
    note = lambda p, a, z: {"pitch": p, "start": a, "duration": z - a, "velocity": 80}  # noqa: E731
    d.joinpath("export.json").write_text(json.dumps({"bpm": 60, "meter": 4, "tracks": {"Main Track": {"cubase_track": "Chords", "content": [note(39, 0, 32)]}, "Drone": {"cubase_track": "Drone ch2", "content": [note(38, 0, 32)]}},
                                                     "parts": [{"letter": "A", "name": "Theme", "event_name": "A Theme", "start_beat": 0, "end_beat": 32}], "chords": [{"bar": 1.0, "bars": 4.0, "chord": "Dm", "notes": [38, 57, 65]}, {"bar": 5.0, "bars": 4.0, "chord": "Eb", "notes": [39, 55, 70]}],
                                                     "scales": [{"start": 0, "end": 32, "cubase_root": "D", "cubase_scale": "Phrygian"}]}), encoding="utf-8")
    seq = pat.cubase_pattern_plan("Sequence", notes=[note(38, i / 4, i / 4 + .2) for i in range(64)] + [note(34, 16 + i / 4, 16.2 + i / 4) for i in range(64)], export_id="X")
    r = pat.cubase_pattern_bass("X", {"A": "drive"}, under=[seq["plan_id"]])
    assert r["status"] == "PLAN_ONLY" and not r["rubs"] and not r["problems"] and set(r["checked_against"]) == {"Drone ch2", "Sequence"}, r
    assert [x["anchor"] for x in r["anchors"]] == [26, 34] and [p["name"] for p in r["patterns"]] == ["A1 Dm", "A2 Eb"]


# ------------------------------------------------------------------ the sound
SR = 24000


def synth(notes, octave=0, partials=30, odd=False, fall=0.0, bpm=60, beats=16):
    """A sawtooth or square played an octave or more beside the written notes, as a preset with another main octave does."""
    y = np.zeros(round(beats * 60 / bpm * SR))
    for n in notes:
        a, k = round(n.start * 60 / bpm * SR), round(n.duration * 60 / bpm * SR)
        t = np.arange(k) / SR
        f = 440 * 2 ** ((n.pitch - 69) / 12 + octave)
        y[a:a + k] += .1 * np.exp(-fall * t) * sum(np.sin(2 * np.pi * m * f * t) / m for m in range(1, partials + 1, 2 if odd else 1) if m * f < SR / 2)
    return y


@pytest.mark.parametrize("octave", (-2, -1, 0, 1))
@pytest.mark.parametrize("odd", (False, True))
@pytest.mark.parametrize("low,step", ((38, .5), (45, .5), (50, .25), (55, .25)))
def test_the_octave_that_really_sounds(octave, odd, low, step):
    """Seen live: two presets at 32' played a proved part two octaves too low."""
    ns = pulse(0, 8, step, low, step * .84) + pulse(8, 16, step, low + 5, step * .84)
    r = part_sound.measure(synth(ns, octave, odd=odd), SR, ns, 60)
    assert r["octave_offset"] == octave and bool([p for p in r["problems"] if "written notes" in p]) == (octave != 0), r


def test_rumble_and_fading_notes_are_told():
    ns = [Note(26, 0, 4, 80), Note(26, 4, 4, 80), Note(31, 8, 8, 80)]
    dull = part_sound.measure(synth(ns, partials=3, fall=.8), SR, ns, 60)
    assert any("boomy" in p for p in dull["problems"]) and any("sustain" in p for p in dull["problems"]) and dull["octave_offset"] == 0
    assert not part_sound.measure(synth(ns, partials=60) + .5 * synth([Note(n.pitch + 36, n.start, n.duration, 80) for n in ns]), SR, ns, 60)["problems"]
    with pytest.raises(ValueError, match="from_bar"):
        part_sound.measure(synth(ns), SR, ns, 60, 64)
    with pytest.raises(ValueError, match="silent"):
        part_sound.measure(np.zeros(SR * 16), SR, ns, 60)


def test_sound_operation_and_a_part_lifted_off_the_drone(pat):
    import soundfile as sf
    d = pat.cfg.ws / "scaler" / "exports" / "Y"
    d.mkdir(parents=True)
    d.joinpath("export.json").write_text(json.dumps({"bpm": 60, "meter": 4, "tracks": {"Drone": {"cubase_track": "Drone ch2", "content": [{"pitch": 38, "start": 0, "duration": 16, "velocity": 80}]}}, "parts": [],
                                                     "chords": [{"bar": 1.0, "bars": 4.0, "chord": "Dm"}], "scales": [{"start": 0, "end": 16, "cubase_root": "D", "cubase_scale": "Phrygian"}]}), encoding="utf-8")
    ns = [{"pitch": 38, "start": i / 2, "duration": .4, "velocity": 80} for i in range(32)]
    low = pat.cubase_pattern_plan("Sequence", notes=ns, export_id="Y")
    assert any("Drone ch2" in p and "octave=1" in p for p in low["problems"]), low
    up = pat.cubase_pattern_plan("Sequence", notes=ns, export_id="Y", octave=1)
    plan = json.loads(Path(up["files"]["plan"]).read_text(encoding="utf-8"))["patterns"][0]
    assert not up["problems"] and {s["pitch"] for s in plan["steps"] if s} == {50}
    f = pat.cfg.ws / "seq.wav"
    sf.write(f, synth(cp.sounding(plan), -2), SR)
    r = pat.cubase_pattern_sound(up["plan_id"], str(f))
    assert r["status"] == "MEASURED" and r["octave_offset"] == -2 and "2 octaves below" in r["problems"][0]
