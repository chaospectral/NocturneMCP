"""1.7.0: pieces that do not repeat: form, harmony against older pieces, drafts."""
import statistics

import pytest

from nocturne.compose import variety as v
from nocturne.compose.arrangement import compose_piece
from nocturne.compose.styles import STYLES
from nocturne.config import Config
from nocturne.midi.smf import export_project, read_smf
from nocturne.service_ext import NocturneServiceExt

A = [(2, "m"), (3, ""), (0, "m"), (2, "m")]  # Dm Eb Cm Dm


def up(prog, n):
    return [((r + n) % 12, q) for r, q in prog]


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path / "n"), library_roots=[str(tmp_path / "old")]))


def old(title, *sections):
    return {"key": title, "title": title, "harmony": [list(s) for s in sections]}


def test_another_key_is_no_new_harmony():
    h = v.HarmonyHistory([old("Cold Hall", A)])
    assert h.overlap([up(A, 5)]) == 1 and h.overlap([[(2, "m"), (7, "m"), (9, "dim"), (2, "m")]]) == 0
    r = h.repeats([("Verse", [(4, "aug")] + up(A, 5))])[0]
    assert r["chords_in_a_row"] == 4 and r["of"] == 5 and r["older_piece"] == "Cold Hall" and not r["same_key"]
    assert r["here"] == ["Gm", "G#", "Fm", "Gm"] and r["there"] == ["Dm", "D#", "Cm", "Dm"]
    assert h.overlap([[(2, "m7"), (2, "m"), (3, "maj7"), (0, "m9"), (2, "m")]]) == 1  # sevenths and held chords hide nothing
    assert not h.repeats([("x", A[:2])]) and h.overlap([]) == 0


def test_the_search_turns_away_from_worn_paths():
    from nocturne.compose.harmony import harmonize
    kw = dict(style="dungeon_synth", variants=1, seed=5, length_beats=64)
    prog = lambda r: [(c["root"], c["quality"]) for c in r["variants"][0]["chords"]]  # noqa: E731
    first = prog(harmonize([], 2, "natural_minor", **kw))
    h = v.HarmonyHistory([old("one", first)])
    again = prog(harmonize([], 7, "natural_minor", history=h, **kw))
    assert h.overlap([again]) < .2 and h.overlap([first]) == 1
    fixed = harmonize([], 2, "natural_minor", history=h, fixed={i: c["symbol"].split("/")[0] for i, c in enumerate(harmonize([], 2, "natural_minor", **kw)["variants"][0]["chords"])}, **kw)
    assert prog(fixed) == first  # what the user fixed is never turned


def test_boldness_0_is_the_old_form():
    a, b = (compose_piece(style="dark_ambient", bars=32, seed=s) for s in (1, 2))
    assert [(x.function, x.end) for x in a.blocks] == [(x.function, x.end) for x in b.blocks]


@pytest.mark.parametrize("style", sorted(STYLES))
def test_every_style_stays_whole(style):
    for seed, bold, bars, meter in ((1, .2, 8, 4), (2, .5, 33, 3), (3, 1, 64, 4), (4, 1, 24, 4)):
        p = compose_piece(style=style, seed=seed, boldness=bold, bars=bars, meter=meter)
        assert p.blocks[-1].end == bars * meter and p.tracks
        for a, b in zip(p.blocks, p.blocks[1:]):
            assert a.end == b.start
        for b in p.blocks:
            assert sum(h.duration for h in b.harmony) == pytest.approx(b.end - b.start, abs=1e-3)
        for t in p.tracks:
            assert all(n.start < c.length and 0 <= n.pitch <= 127 for c in t.clips for n in c.notes)


def test_the_same_seed_is_the_same_piece():
    f = [v.features(compose_piece(style="dark_berlin_school", bars=32, seed=9, boldness=.8)) for _ in range(2)]
    assert f[0] == f[1] and v.distance(*f) == 0


def test_what_the_user_gave_stays():
    sec = [{"name": "In", "function": "intro", "bars": 6, "intensity": .3, "mode": "locrian"}, {"name": "Out", "function": "outro", "bars": 5, "instruments": ["pad"]}]
    p = compose_piece(sections=sec, seed=3, boldness=1, roles=["pad", "drone"], tempo=61)
    assert [(b.name, (b.end - b.start) / 4) for b in p.blocks] == [("In", 6), ("Out", 5)]
    assert p.blocks[0].mode == "locrian" and p.blocks[0].intensity == .3 and p.tempo_map.points[0].bpm == 61
    assert [t.role for t in p.tracks if any(c.block_id == p.blocks[1].id for c in t.clips)] == ["pad", "harmony_guide"]
    p = compose_piece(style="dark_ambient", mode="dorian", seed=3, boldness=1, bars=64)
    assert {b.mode for b in p.blocks} == {"dorian"}  # a mode asked for is kept, only centres move


def test_a_modulation_is_not_written_into_a_far_section():
    for seed in range(12):
        p = compose_piece(style="gothic_ambient", seed=seed, boldness=1, bars=64)
        assert all(n.start + n.duration <= c.length + 1e-3 for t in p.tracks if t.role in ("pad", "choir") for c in t.clips for n in c.notes)


@pytest.mark.real_dice
def test_pieces_in_a_row_do_not_repeat(svc):
    f, worn = [], []
    for i in range(12):
        r = svc.composition_generate(title=f"P{i}", style="dungeon_synth", bars=32)
        f.append(v.features(svc.project))
        worn.append(svc.harmony_check_repetition().get("worn_turns", 0))
        assert r["seed"] and r["against_older_pieces"]["compared_with"] == i
    assert len({repr(x["form"]) for x in f}) >= 10 and len({repr(x["harmony"]) for x in f}) == 12
    assert statistics.mean(worn) < .25
    assert statistics.mean(v.distance(a, b) for i, a in enumerate(f) for b in f[:i]) > .6


def home(p):
    return p.blocks[0].tonal_center % 12, p.blocks[0].mode


@pytest.mark.real_dice
def test_key_and_mode_are_thrown_too(svc):
    got = []
    for i in range(12):
        svc.composition_generate(title=f"K{i}", bars=16)
        got.append(home(svc.project))
    assert len({r for r, _ in got}) >= 6 and len({m for _, m in got}) >= 3
    assert sum(a == b for a, b in zip(got, got[1:])) <= 1
    d = svc.composition_explore(bars=16, count=4, pool=14)["drafts"]
    assert len({x["key"].split()[0] for x in d}) >= 3 and len({x["key"].split()[1] for x in d}) >= 3


def test_a_key_that_was_asked_for_stays(svc):
    for kw in (dict(root="F#", mode="dorian"), dict(root="F#"), dict(mode="dorian")):
        for d in svc.composition_explore(bars=16, count=2, pool=3, **kw)["drafts"]:
            assert all(d["key"].split()[i] == v for i, v in ((0, kw.get("root")), (1, kw.get("mode"))) if v)
    svc.composition_generate(bars=16, boldness=0)
    assert home(svc.project) == (2, "phrygian")
    tune = [{"pitch": p, "start": i, "duration": 1} for i, p in enumerate([57, 60, 64, 62, 60, 59, 57, 57, 64, 65, 64, 62, 60, 59, 57, 57])]
    svc.composition_generate(bars=16, melody=tune)
    top = svc.harmony_detect_scale(tune)[0]
    assert home(svc.project)[1] == top["mode"]


def test_a_seed_given_is_kept(svc):
    a = svc.composition_generate(seed=5, bars=16, avoid_old_harmony=False)
    fa = v.features(svc.project)
    b = svc.composition_generate(seed=5, bars=16, avoid_old_harmony=False)
    assert a["seed"] == b["seed"] == 5 and fa == v.features(svc.project)
    svc.composition_generate(seed=5, bars=16)
    assert v.features(svc.project)["harmony"] != fa["harmony"]  # the older piece is in the way now
    with pytest.raises(ValueError):
        svc.composition_generate(boldness=2)


def test_drafts_and_the_choice(svc):
    r = svc.composition_explore("Мрак", style="dark_berlin_school", bars=32, count=3, pool=6)
    assert r["composed"] == 6 and [d["draft"] for d in r["drafts"]] == [1, 2, 3] and not svc.project_list()
    assert all(d["distance_to_the_others"] > .4 and read_smf(d["midi"])["tracks"] for d in r["drafts"])
    d = r["drafts"][1]
    c = svc.composition_choose(d["variant_id"])
    assert c["seed"] == d["seed"] and len(svc.project_list()) == 1
    assert [b.name for b in svc.project.blocks] == [s["name"] for s in d["sections"]]
    assert svc.harmony_history()["pieces"][0]["title"] == "Мрак"  # only the chosen one counts from now on
    with pytest.raises(ValueError):
        svc.composition_choose(svc.project_snapshot("x")["variant_id"])


def test_old_songs_are_learned(svc, tmp_path):
    from nocturne.ir.model import Clip, NoteEv, Project, Track
    shape = {"m": (0, 3, 7), "": (0, 4, 7)}
    song = Project(title="Mist", tracks=[Track(name="Pad", role="pad", clips=[Clip(length=16, notes=[NoteEv(pitch=48 + r + i, start=4 * k, duration=4) for k, (r, q) in enumerate(A) for i in shape[q]])])])
    line = Project(title="Line", tracks=[Track(name="Lead", role="lead", clips=[Clip(length=16, notes=[NoteEv(pitch=60, start=0, duration=16)])])])
    lib = tmp_path / "old"
    export_project(song, lib / "a" / "Mist.mid")
    export_project(line, lib / "Line.mid")
    (lib / "broken.mid").write_bytes(b"x")
    other = NocturneServiceExt(Config(home=str(lib / "rmim")))
    other.composition_generate(title="Rising", bars=16)
    r = svc.harmony_learn([str(lib)])
    assert r["learned"] == 1 and r["skipped"] == 2
    assert svc.harmony_learn([str(lib)])["known_already"] == 1
    r = svc.harmony_learn([str(lib / "rmim" / "workspace" / "memory.sqlite")])
    assert [x["piece"] for x in r["pieces"]] == ["Rising"]
    r = svc.harmony_check_repetition(["Em", "F", "Dm", "Em"])
    assert r["worn_turns"] == 1 and r["repeats"][0]["older_piece"] == "Mist"
    svc.harmony_history(ignore=["Mist"])
    assert svc.harmony_check_repetition(["Em", "F", "Dm", "Em"])["compared_with"] == 1
    svc.harmony_history(use_again=["Mist"])
    assert svc.harmony_check_repetition(["Em", "F", "Dm", "Em"])["compared_with"] == 2
    with pytest.raises(ValueError):
        svc.harmony_history(ignore=["?"])
    with pytest.raises(PermissionError):
        svc.harmony_learn([str(tmp_path / "elsewhere")])


def test_the_own_project_is_not_its_own_repetition(svc):
    svc.composition_generate(title="One", bars=16)
    assert svc.harmony_check_repetition()["compared_with"] == 0
    b = svc.project.blocks[1].name
    assert svc.composition_develop_block(b)["seed"] != svc.composition_develop_block(b)["seed"]


def test_parts_differ_from_call_to_call(svc):
    chords = lambda: [c["symbol"] for c in svc.harmony_generate_progression("D", "phrygian", count=1, bars=16)["variants"][0]["chords"]]  # noqa: E731
    assert len({tuple(chords()) for _ in range(6)}) >= 4
    assert svc.melody_generate("D", "phrygian")["notes"] != svc.melody_generate("D", "phrygian")["notes"]
    assert svc.sequence_generate("D", "phrygian")["seed"] != svc.sequence_generate("D", "phrygian")["seed"]


def test_lengths():
    for total in (8, 9, 33, 64, 200):
        x = v.lengths(total, [1, 2, .5, 1])
        assert sum(x) == total and min(x) >= 1
    with pytest.raises(ValueError):
        v.lengths(2, [1, 1, 1])
