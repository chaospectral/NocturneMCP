"""1.6.0: use of presets in projects, backup and restore of the catalogue."""
import sqlite3
from pathlib import Path

import pytest

from nocturne.plugins import preset_backup as pb
from nocturne.plugins.catalogue import PresetCatalogue
from nocturne.service_ext import NocturneServiceExt
from test_150_presets import env, measure, names, write  # noqa: F401


def use(s, preset, **kw):
    return s.preset_use(plugin=kw.pop("plugin", "Pigments"), preset=preset, **kw)


# ---- use
def test_a_track_holds_one_preset_and_remembers_the_others(env):
    s = env.s
    assert use(s, "Ghost", track="Pad", role="pad")["project"] == "Song A"
    r = use(s, "Abyss", track="pad")
    assert r["replaced"] == ["Pigments: Ghost"]
    use(s, "Hall", track="Pad", slot=1, plugin="Blackhole")  # an insert replaces no instrument
    u = s.preset_usage()
    assert [(x["preset"], x["slot"]) for x in u["now"]] == [("Abyss", 0), ("Hall", 1)] and [x["preset"] for x in u["before"]] == ["Ghost"] and u["before"][0]["until"]
    use(s, "Abyss", track="Pad", note="darker")
    assert len(s.preset_usage()["now"]) == 2 and s.preset_usage()["now"][0]["note"] == "darker"
    assert not s.preset_search(not_used_in=["Song A"], text="abyss")["by_name_only"]
    assert names(s.preset_search(not_used_in=["Song A"], text="ghost")["by_name_only"]) == ["Ghost"]  # replaced: free again


def test_one_preset_on_two_tracks_and_a_role_that_gets_a_track(env):
    s = env.s
    use(s, "Ghost", role="pad")
    use(s, "Ghost", role="pad", track="Pad L")
    use(s, "Ghost", role="pad", track="Pad R")
    assert [x["track"] for x in s.preset_usage()["now"]] == ["Pad L", "Pad R"]
    pid = s.preset_search(text="ghost")["by_name_only"][0]["id"]
    s.preset_rate(pid, used_in="Song A")  # says nothing new
    assert len(s.preset_usage()["now"]) == 2
    use(s, "One", role="lead")
    assert use(s, "Two", role="Lead")["replaced"] == ["Pigments: One"]


def test_over_all_projects(env):
    s = env.s
    use(s, "Ghost", track="Pad")
    use(s, "Bell", track="Bell")
    assert use(s, "Ghost", track="X", project="Song B")["also_used_in"] == ["Song A"]
    r = s.preset_usage(all_projects=True)
    assert r["projects"] == [{"project": "Song A", "presets": 2}, {"project": "Song B", "presets": 1}]
    assert [x["preset"] for x in r["in_several_projects"]] == ["Pigments: Ghost"] and r["by_plugin"] == {"Pigments": 2}
    assert s.preset_usage()["now"][0]["also_used_in"] == ["Song B"]
    r = s.preset_usage(preset_id=r["in_several_projects"][0]["id"])
    assert [x["project"] for x in r["now"]] == ["Song A", "Song B"]


def test_release_and_mistake(env):
    s = env.s
    use(s, "Ghost", track="Pad")
    use(s, "Bell", track="Bell")
    assert s.preset_release(track="pad")["closed"][0]["preset"] == "Ghost"
    s.preset_release(track="Bell", mistake=True)
    u = s.preset_usage()
    assert not u["now"] and [x["preset"] for x in u["before"]] == ["Ghost"]
    for kw in (dict(), dict(track="Pad")):
        with pytest.raises(ValueError):
            s.preset_release(**kw)


def test_a_measured_choice_is_recorded_with_its_track(env):
    s = env.s
    s.plugin_get_parameters = lambda track, slot=0, text=None, limit=0: {"plugin": "Pigments", "complete": True, "params": [{"index": 0, "name": "a", "normalized": .5, "display": ""}]}
    measure(s, "a", choose=True, plugin="Pigments", preset="Ghost", cubase_track="Pad")
    assert [(x["track"], x["role"]) for x in s.preset_usage()["now"]] == [("Pad", "pad")]
    measure(s, "b", choose=False, plugin="Pigments", preset="Other")
    assert len(s.preset_usage()["now"]) == 1


def test_against_cubase(env):
    s, value = env.s, [.5]
    s.plugin_get_parameters = lambda track, slot=0, text=None, limit=0: {"plugin": "Pigments", "complete": track != "Slow", "params": [{"index": 0, "name": "a", "normalized": value[0], "display": ""}]}
    inst = lambda t, p: {"track": t, "slots": [{"slot": 0, "kind": "instrument", "plugin": p}]}
    s.plugin_slots = lambda tracks=None: {"tracks": [inst("Pad", "Pigments"), inst("Bell", "Falcon"), inst("New", "Padshop"), inst("Slow", "Pigments"), inst("Own", "Own"), {"track": "Twin", "problem": "several tracks have this name"}, inst("Empty", None)]}
    use(s, "Ghost", track="Pad", check_cubase=True)
    for t in ("Bell", "Gone", "Own", "Twin"):
        use(s, "P " + t, track=t)
    r = s.preset_usage(check_cubase=True)["cubase"]
    assert r["settings_as_recorded"] == ["Pad"] and r["track_not_found"] == ["Gone"]
    assert r["other_plugin"] == [{"track": "Bell", "slot": 0, "recorded": "Pigments", "in_cubase": "Falcon"}]
    assert [x["track"] for x in r["tracks_without_a_record"]] == ["New", "Slow"]
    value[0] = .7
    assert s.preset_usage(check_cubase=True)["cubase"]["settings_changed"] == ["Pad"]
    with pytest.raises(ValueError, match="complete"):
        use(s, "Zed", track="Slow", check_cubase=True)
    assert not s.preset_search(text="zed")["by_name_only"]  # refused as a whole


def test_wrong_records(env):
    for kw in (dict(track="x", slot=-1), dict(check_cubase=True), dict(note="password: x")):
        with pytest.raises(ValueError):
            use(env.s, "Ghost", **kw)
    env.s.project = None
    with pytest.raises(ValueError, match="no current project"):
        use(env.s, "Ghost")


def test_records_of_1_5_0_are_taken_over():
    db = sqlite3.connect(":memory:")
    c = PresetCatalogue(db)
    pid = c.add("P", "Q")["id"]
    db.executescript(f"CREATE TABLE preset_uses(preset_id INTEGER, project TEXT, project_key TEXT, created REAL); INSERT INTO preset_uses VALUES({pid},'Old','old',5.0);")
    for _ in range(2):
        assert PresetCatalogue(db).uses() == {pid: ["Old"]}


# ---- backup
def filled(env):
    s = env.s
    write(env.docs / "Steinberg" / "Padshop" / "Mist.vstpreset")
    s.preset_index()
    pid = s.preset_rate(plugin="Padshop", preset="Mist", rating=5, note="мрак")["id"]
    measure(s, "m", choose=True, preset_id=pid)
    use(s, "Ghost", track="Pad")
    return pid


def test_back_to_the_state_of_the_backup(env):
    s, pid = env.s, filled(env)
    b = s.preset_backup("before big change")
    assert b["verified"] and (b["presets"], b["rated"], b["measurements"], b["uses_in_projects"]) == (2, 1, 1, 2)
    state = pb.fingerprint(s.memory.db)
    s.preset_rate(pid, rating=1, note="")
    use(s, "Later", track="Pad")
    title = s.project.title
    plan = s.preset_restore(b["file"])
    assert plan["status"] == "PLAN_ONLY" and plan["changes"]["presets"] == {"lost": 1, "comes_back": 0} and plan["changes"]["judgements"] == {"lost": 1, "comes_back": 1}
    assert pb.fingerprint(s.memory.db) != state
    s.project_create("After the backup")
    r = s.preset_restore(b["file"], confirm=True)
    assert r["status"] == "RESTORED" and pb.fingerprint(s.memory.db) == state
    assert {p["title"] for p in s.project_list()} == {title, "After the backup"}  # projects are not turned back
    assert s.preset_search(text="mist")["measured"][0]["note"] == "мрак"
    s.preset_restore(r["state_before"], confirm=True)
    assert s.preset_search(text="later")["by_name_only"]
    assert use(s, "Fresh", track="Q")["new_in_catalogue"]


def test_a_damaged_backup_changes_nothing(env):
    s = env.s
    filled(env)
    f = env.s._preset_backups / s.preset_backup()["file"]
    state = pb.fingerprint(s.memory.db)
    with sqlite3.connect(f) as db:
        db.execute("UPDATE presets SET rating=1")
    db.close()
    (f.parent / "presets_cut.sqlite").write_bytes(f.read_bytes()[:5000])
    (f.parent / "presets_text.sqlite").write_text("no database")
    with sqlite3.connect(f.parent / "presets_other.sqlite") as db:
        db.execute("CREATE TABLE a(b)")
    db.close()
    rows = {b["file"]: b for b in s.preset_backup_list()["backups"]}
    assert len(rows) == 4 and not any(b["ok"] for b in rows.values())
    for n in rows:
        with pytest.raises(ValueError):
            s.preset_restore(n, confirm=True)
    for n in ("nope.sqlite", ".."):
        with pytest.raises((ValueError, PermissionError)):
            s.preset_restore(n, confirm=True)
    with pytest.raises(PermissionError):
        s.preset_restore(str(env.tmp), confirm=True)
    assert pb.fingerprint(s.memory.db) == state


def test_a_restore_that_breaks_off_changes_nothing(env, monkeypatch):
    s = env.s
    filled(env)
    f = s.preset_backup()["file"]
    s.preset_rate(plugin="Pigments", preset="Ghost", rating=2)
    state, real, n = pb.fingerprint(s.memory.db), pb._rows, []

    def broken(db, table):
        n.append(table)
        if len(n) > 14 and table == "preset_placements":
            raise sqlite3.OperationalError("disk")
        return real(db, table)
    path = s._preset_backups / f
    monkeypatch.setattr(pb, "check", lambda p: {"fingerprint": "x"})
    with pytest.raises(ValueError, match="nothing was changed"):  # the comparison at the end fails
        pb.restore(s.memory.db, path)
    assert pb.fingerprint(s.memory.db) == state
    n.extend("x" * 14)
    monkeypatch.setattr(pb, "_rows", broken)
    with pytest.raises(sqlite3.OperationalError):
        pb.restore(s.memory.db, path)
    monkeypatch.setattr(pb, "_rows", real)
    assert pb.fingerprint(s.memory.db) == state


def test_automatic_backups(env, monkeypatch):
    s = env.s
    assert s.preset_index()["backup_before"] is None  # nothing to lose yet
    s.preset_rate(plugin="P", preset="Q", rating=3)
    assert "auto" in s.preset_index()["backup_before"]["file"]
    s.preset_rate(plugin="P", preset="Q", rating=4)
    assert s.preset_index()["backup_before"] is None  # one a day
    mine = s.preset_backup("mine")["file"]
    monkeypatch.setattr(pb, "AUTO_EVERY_S", -1)
    for i in range(13):
        s.preset_rate(plugin="P", preset="Q", note=str(i))
        assert s.preset_index()["backup_before"]
        assert s.preset_index()["backup_before"] is None  # unchanged
    have = [b["file"] for b in s.preset_backup_list()["backups"]]
    assert sum("auto" in f for f in have) == pb.KEEP_AUTO and mine in have
    with pytest.raises(ValueError):
        s.preset_backup("Auto")


def test_second_copy(env):
    s = env.s
    use(s, "Ghost", track="Pad")
    s.cfg.preset_backup_dir = str(env.tmp / "other disk")
    b = s.preset_backup()
    assert b["second_copy"].startswith(s.cfg.preset_backup_dir)
    (s._preset_backups / b["file"]).unlink()
    assert s.preset_backup_list()["second_folder"]["backups"][0]["ok"]
    assert s.preset_restore(b["file"], confirm=True)["status"] == "RESTORED"
    (env.tmp / "file").write_text("")
    s.cfg.preset_backup_dir = str(env.tmp / "file")
    assert "second_copy_failed" in s.preset_backup()


def test_on_another_computer(env):
    s, pid = env.s, filled(env)
    b = s.preset_backup()
    (env.docs / "Steinberg").rename(env.docs / "Elsewhere")
    s.preset_restore(b["file"], confirm=True)
    assert s.preset_index()["moved"] == 1
    assert s.preset_search(text="mist")["measured"][0]["id"] == pid


def test_it_lasts_and_goes_through_the_gateway(env):
    from nocturne import registry
    use(env.s, "Ghost", track="Pad")
    again = NocturneServiceExt(env.s.cfg)
    registry.collect(again)
    assert registry.call("preset_usage", {})["projects"] == [{"project": "Song A", "presets": 1}]
    f = registry.call("preset_backup", {"label": "../x y"})["path"]
    assert pb.check(Path(f))["label"] == "x_y"
