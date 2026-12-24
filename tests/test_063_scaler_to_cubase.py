"""From Scaler to Cubase: MIDI channels of the tracks, held chords, parts, chord names and scales, and the proof by Cubase's own MIDI file."""
import json
from pathlib import Path

import pytest
from scaler_fake import FakePlayer, FakeScaler
from test_061_scaler_live import CH, CPT, MEL, _voices, mcp, quick, rig  # noqa: F401 - fixtures

from nocturne import cubase_live
from nocturne.scaler import adapter as ad
from nocturne.scaler import midi_io, to_cubase
from nocturne.scaler.adapter import ScalerAdapter, SyncLost
from nocturne.theory.core import Note, TimedChord, parse_chord


# ------------------------------------------------------------------ channels
def test_channels_are_read_planned_set_and_read_again(mcp):
    _voices(mcp, "Drone", "Lead Melody", "Counterpoint I")
    f = mcp.fake
    r = mcp("midi_channels")
    assert r["status"] == "PLAN_ONLY" and set(r["now"].values()) == {1} and len(r["shared_channels"]["1"]) == 4
    ask = {"Main Track": 1, "Drone": 2, "Lead Melody": 3, "Counterpoint I": 4}
    p = mcp("midi_channels", channels=ask)
    assert p["status"] == "PLAN_ONLY" and p["would_set"] == {"SIE Drone": 2, "SIE Lead Melody": 3, "SIE Counterpoint I": 4} and "channel" not in f.tracks[1]
    r = mcp("midi_channels", channels=ask, confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and not r["shared_channels"], r
    assert [t.get("channel", 1) for t in f.tracks] == [1, 2, 3, 4] and not f.menu_items


@pytest.mark.parametrize("scrolled", [0, 180, 290])
def test_channels_of_a_scrolled_list_reach_their_own_tracks(quick, scrolled):  # noqa: F811
    """The fault of 2026-12-24: the first two tracks got each other's channel, and it was reported as right."""
    f = FakeScaler(process="Cubase 16")
    f.tracks += [{"name": n, "notes": [], "armed": False} for n in ("Drone", "Melody", "CP I", "CP II")]
    f.scrolled = scrolled
    a = ScalerAdapter(f, FakePlayer(f), quick.sleep)
    a.attach()
    for i in range(5):
        assert a.midi_channel(i, i + 1) == i + 1
    assert [(t["name"], t["channel"]) for t in f.tracks[1:]] == [("Drone", 2), ("Melody", 3), ("CP I", 4), ("CP II", 5)]
    assert not f.dead and not f.menu_items, "an Escape without a menu closes the plug-in window"


def test_a_channel_that_does_not_change_is_a_failure(mcp):
    _voices(mcp, "Drone")
    mcp.fake.channels_locked = True
    r = mcp("midi_channels", channels={"Drone": 2}, confirm=True)
    assert r["status"] == "FAILED" and "stayed on MIDI channel 1" in r["problems"]["SIE Drone"]
    with pytest.raises(ValueError, match="1..16"):
        mcp("midi_channels", channels={"Drone": 17})
    with pytest.raises(KeyError, match="no track"):
        mcp("midi_channels", channels={"Bagpipe": 2})


def test_escape_is_never_sent_without_a_menu(quick):  # noqa: F811
    f = FakeScaler(process="Cubase 16")
    a = ScalerAdapter(f, FakePlayer(f), quick.sleep)
    a.attach()
    a._close_menu()
    assert not f.dead and not [c for c in f.calls if c[0] == "menu_close"]
    with a.front():
        assert a.daw_sync() is False
    assert not f.dead
    f.menu_items, f.menu_target = ["stuck"], "x"
    f._menu_close = lambda: {}
    with pytest.raises(SyncLost):
        a._close_menu()


# ------------------------------------------------------------------ notes
def _strikes(voicings, slot=4.0):
    return [Note(p, i * slot, slot - .001, 110) for i, v in enumerate(voicings) for p in v]


def test_repeated_chords_are_tied_and_moving_voices_overlap():
    a, b = (38, 57, 65, 77), (46, 58, 65, 77)
    t = to_cubase.tie(_strikes([a, a, b, b]))
    assert [(n.pitch, n.start, round(n.duration, 2)) for n in t] == [(38, 0, 8.25), (57, 0, 8.25), (65, 0, 16), (77, 0, 16), (46, 8, 8), (58, 8, 8)]


def test_at_a_part_everything_begins_anew():
    a, b = (38, 57, 65, 77), (46, 58, 65, 77)
    t = to_cubase.tie(_strikes([a, a, b, b]), cuts=[8])
    assert sorted({n.start for n in t}) == [0, 8] and len(t) == 8 and all(n.end <= 8 for n in t if n.start == 0), "no note reaches into the next part"
    # at any moment exactly the chord sounds
    for x, v in ((3, a), (7.9, a), (8.1, b), (15, b)):
        assert tuple(sorted(n.pitch for n in t if n.start <= x < n.end)) == v


def test_a_held_note_is_divided_at_a_part_and_scraps_are_dropped():
    r = to_cubase.cut([Note(41, 228, 28, 62), Note(60, 236, 4.02, 70)], [240])
    assert [(n.pitch, n.start, round(n.duration, 2)) for n in r] == [(41, 228, 12), (60, 236, 4), (41, 240, 16)]


# ------------------------------------------------------------------ parts, names, scales
def test_parts_must_cover_every_bar_once():
    ok = [{"name": "Theme", "from_bar": 9, "to_bar": 16}, {"name": "Intro", "from_bar": 1, "to_bar": 8}]
    assert [p["name"] for p in to_cubase.check_parts(ok, 16)] == ["Intro", "Theme"]
    for bad in (ok[:1], [ok[1]], [ok[1], {"name": "Theme", "from_bar": 8, "to_bar": 16}], [{"name": " ", "from_bar": 1, "to_bar": 16}], [ok[1], {"name": "X", "from_bar": 9, "to_bar": 8}]):
        with pytest.raises(ValueError):
            to_cubase.check_parts(bad, 16)


def test_suggested_parts_follow_the_voices_and_the_centre():
    tr = {"SIE Drone": [Note(38, 0, 256)], "SIE Lead Melody": [Note(77, 32, 4)], "SIE Counterpoint I": [Note(57, 52, 4)], "SIE Counterpoint II": [Note(50, 64, 4)]}
    centres = [{"from_bar": 1, "to_bar": 56, "root": "D", "mode": "phrygian"}, {"from_bar": 57, "to_bar": 64, "root": "F", "mode": "locrian"}]
    p = to_cubase.suggest_parts([], tr, 64, centres)
    assert [(x["from_bar"], x["name"]) for x in p][:3] == [(1, "Intro"), (9, "Theme"), (17, "Development")] and p[-1]["to_bar"] == 64
    assert to_cubase.check_parts(p, 64) == p and max(x["to_bar"] - x["from_bar"] + 1 for x in p) <= 24
    one = to_cubase.suggest_parts([], {}, 8, None)
    assert to_cubase.check_parts(one, 8) == one


def _chords(*rows):
    return [TimedChord(parse_chord(s), a, d, v) for s, a, d, v in rows]


def test_names_come_from_the_plan_only_when_it_is_what_scaler_holds():
    plan = _chords(("Dm", 0, 16, (38, 57, 65, 77)), ("Dm", 16, 16, (38, 57, 65, 77)), ("Gsus2", 32, 16, (43, 55, 67, 79)))
    live = [TimedChord(midi_io.name_chord(v), a, d, v) for a, d, v in ((0, 32, (38, 57, 65, 77)), (32, 16, (43, 55, 67, 79)))]
    assert [c.chord.symbol(True) for c in to_cubase.names_from_plan(live, plan)] == ["Dm", "Dm", "Gsus2"]
    other = [live[0], TimedChord(live[1].chord, 32, 16, (43, 55, 67, 82))]
    assert to_cubase.names_from_plan(other, plan) is None and to_cubase.names_from_plan(live[:1], plan) is None and to_cubase.names_from_plan([], plan) is None


def test_the_guide_has_every_chord_tone_and_a_new_centre_waits_for_its_chord():
    ch = _chords(("Dm", 0, 16, (38, 57, 65, 77)), ("Gsus2", 16, 16, (43, 55, 67, 79)), ("Gb", 32, 16, (42, 58, 66, 78)))
    parts = [{"name": "Intro", "from_bar": 1, "to_bar": 6}, {"name": "Coda", "from_bar": 7, "to_bar": 12}]
    centres = [{"from_bar": 1, "to_bar": 7, "root": "D", "mode": "phrygian"}, {"from_bar": 8, "to_bar": 12, "root": "F", "mode": "locrian"}]
    r = to_cubase.build(ch, _strikes([c.voicing for c in ch], 16), {"Drone": [Note(38, 0, 48, 60)]}, parts, centres, 60, "T")
    assert [(c["bar"], c["chord"], c["part"]) for c in r["chords"]] == [(1, "Dm", "Intro"), (5, "Gsus2", "Intro"), (7, "Gsus2", "Coda"), (9, "Gb", "Coda")]
    assert {p % 12 for p in r["chords"][1]["notes"]} == {7, 9, 2} and set(r["chords"][1]["notes"]) > {43, 55, 67, 79}
    assert [(s["start_bar"][0], s["cubase_root"], s["cubase_scale"]) for s in r["scales"]] == [(1, "D", "Phrygian"), (9, "F", "Locrian")] and all(s["exact"] for s in r["scales"])
    assert [p["event_name"] for p in r["arranger"]["parts"]] == ["A Intro", "B Coda"] and r["arranger"]["split_midi_at_bars"] == [7]
    assert [(n.start, n.duration) for n in r["voices"]["Drone"]] == [(0, 24), (24, 24)]


def test_chords_that_cubase_leaves_out_are_named():
    """Seen in Cubase 16: Dm Dm gives one event, Gsus2 after Dsus4 none, a quartal chord none."""
    ch = _chords(("Dm", 0, 16, (38, 57, 65, 77)), ("Dquartal", 16, 16, (38, 55, 60)), ("Dsus4", 32, 16, (38, 55, 57)), ("Gsus2", 48, 16, (43, 57, 62)))
    parts = [{"name": "Intro", "from_bar": 1, "to_bar": 2}, {"name": "Theme", "from_bar": 3, "to_bar": 16}]
    r = to_cubase.build(ch, _strikes([c.voicing for c in ch], 16), {}, parts, None, 60, "T")
    assert [(c["bar"], c.get("cubase_name"), "draw_by_hand" in c) for c in r["chords"]] == [(1, None, False), (3, None, True), (5, "Dsus4/7", True), (9, None, False), (13, None, True)]
    text = to_cubase.steps_ru("T", r, {"Main Track": {"cubase_track": "Chords", "notes": 9}})
    assert "| 5 | Dquartal | Theme | да, как Dsus4/7 |" in text and "| 9 | Dsus4 | Theme |  |" in text and "| 13 | Gsus2 | Theme | да |" in text


# ------------------------------------------------------------------ the whole way
def _piece(mcp):
    mcp("connect")
    pid = mcp("compose", prompt="Dark Ambient 32 bars D Phrygian melody, two counterpoints")["plan_id"]
    assert mcp("apply_arrangement", plan_id=pid, confirm=True)["status"] == "VERIFIED_IN_SCALER"
    return pid


def test_export_and_proof(mcp, tmp_path, monkeypatch):
    pid = _piece(mcp)
    names = {"Main Track": "Chords ch1", "Lead Melody": "Melody ch3"}
    before = [list(t["notes"]) for t in mcp.fake.tracks]
    r = mcp("export_to_cubase", title="Мой / test", track_names=names)
    assert r["status"] == "EXPORTED_MIDI_ONLY" and r["parts_suggested"] and r["bars"] == 32 and pid in r["chord_names"], r["chord_names"]
    assert before == [t["notes"] for t in mcp.fake.tracks]
    got = midi_io.named_tracks(Path(r["files"]["voices"]))
    assert list(got)[0] == "Main Track" and to_cubase.GUIDE in got and len(got["Main Track"]) < len(before[0])
    steps = Path(r["files"]["steps"]).read_text(encoding="utf-8")
    assert "Melody ch3" in steps and "Arranger Track" in steps and r["parts"][0]["event_name"] in steps

    cpr = tmp_path / "Song.cpr"
    cpr.write_bytes(b"x")
    seen = {}

    def worker(python, job, timeout, spoil=False):
        seen.update(job)
        want = {t["cubase_track"]: t["content"] for t in json.loads(Path(r["files"]["manifest"]).read_text(encoding="utf-8"))["tracks"].values() if t["cubase_track"]}
        ns = {k: [Note(n["pitch"], n["start"], n["duration"], n["velocity"]) for n in v] for k, v in want.items()}
        if worker.spoil:
            ns["Melody ch3"] = ns["Melody ch3"][1:]
        if worker.chord_track:
            ns = {k: [*v, Note(30, 2, 4, 64)] for k, v in ns.items()}
        if worker.empty:
            del ns["Chords ch1"]
        midi_io.write_midi(Path(job["out"]), {**ns, "Mine": [Note(60, 0, 1, 90)]}, 60)
        return {"ok": True, "tempo": "60", "tracks": [{"name": n, "mute": n == "Chords ch1" and worker.empty} for n in want]}
    worker.spoil = worker.empty = worker.chord_track = False
    monkeypatch.setattr(cubase_live, "run_worker", worker)
    c = mcp("check_in_cubase", export_id=r["export_id"], project_path=str(cpr))
    assert c["status"] == "VERIFIED_IN_CUBASE" and set(c["tracks"]) == set(names.values()) and c["other_tracks"] == {"Mine": 1} and seen["action"] == "read" and seen["stem"] == "Song" and "hint" not in c
    worker.chord_track = True
    c = mcp("check_in_cubase", export_id=r["export_id"], project_path=str(cpr))
    assert c["status"] == "FAILED" and "Chord Track" in c["hint"] and {x["extra"] for x in c["tracks"].values()} == {1}
    worker.chord_track = False
    worker.spoil = True
    c = mcp("check_in_cubase", export_id=r["export_id"], project_path=str(cpr))
    assert c["status"] == "FAILED" and c["tracks"]["Melody ch3"]["missing"] == 1 and c["tracks"]["Chords ch1"]["exact"] and "hint" not in c
    worker.spoil, worker.empty = False, True
    c = mcp("check_in_cubase", export_id=r["export_id"], project_path=str(cpr))
    assert c["status"] == "FAILED" and "empty, muted" in c["tracks"]["Chords ch1"]["why"] and c["muted"] == ["Chords ch1"]


def test_export_refuses_what_cannot_be_right(mcp, tmp_path):
    mcp("connect")
    with pytest.raises(Exception):
        mcp("export_to_cubase")
    _piece(mcp)
    with pytest.raises(ValueError, match="end at bar"):
        mcp("export_to_cubase", parts=[{"name": "A", "from_bar": 1, "to_bar": 8}])
    with pytest.raises(ValueError, match="same Cubase track"):
        mcp("export_to_cubase", track_names={"Main Track": "X", "Lead Melody": "X"})
    r = mcp("export_to_cubase")
    cpr = tmp_path / "Song.cpr"
    cpr.write_bytes(b"x")
    with pytest.raises(ValueError, match="track_names"):
        mcp("check_in_cubase", export_id=r["export_id"], project_path=str(cpr))
    with pytest.raises(KeyError):
        mcp("check_in_cubase", export_id="nothing", project_path=str(cpr))


def test_names_written_by_cubase(tmp_path):
    f = midi_io.write_midi(tmp_path / "a.mid", {"A": [Note(60, 0, 1, 90)], "Empty": [], "B": [Note(61, 0, 1, 90)]}, 60)
    assert list(midi_io.named_tracks(f)) == ["A", "B"] and ad.H
