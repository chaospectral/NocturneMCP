"""1.5.0: the preset catalogue. The .vstpreset files are written here in the layout of the VST3 SDK, not by a plug-in."""
import os
import struct
from types import SimpleNamespace

import pytest

from nocturne.config import Config
from nocturne.plugins import catalogue, intelligence as pi
from nocturne.service_ext import NocturneServiceExt
from test_100_sounds import play

PAD, FAL = "A" * 32, "B" * 32


def write(path, cid=PAD, attrs=None, body=b"state", xml=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if xml is None:
        xml = ("<?xml version='1.0' encoding='utf-8'?><MetaInfo>" + "".join(f'<Attribute id="{k}" value="{v}" type="string"/>' for k, v in (attrs or {}).items()) + "</MetaInfo>").encode()
    at = 48 + len(body) + len(xml)
    path.write_bytes(b"VST3" + struct.pack("<i", 1) + cid.encode() + struct.pack("<q", at) + body + xml + b"List" + struct.pack("<i", 2)
                     + b"Comp" + struct.pack("<qq", 48, len(body)) + b"Info" + struct.pack("<qq", 48 + len(body), len(xml)))
    return path


@pytest.fixture
def env(tmp_path, monkeypatch):
    home = tmp_path / "user"
    for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(pi, "_documents", lambda: [home / "Documents", home / "OneDrive" / "Документы"])
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("APPDATA", str(home / "AppData"))
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path / "ProgramData"))
    s = NocturneServiceExt(Config(home=str(tmp_path / "n"), library_roots=[str(tmp_path / "lib")]))
    s.project_create("Song A", tempo=80)
    return SimpleNamespace(s=s, docs=home / "OneDrive" / "Документы" / "VST3 Presets", lib=tmp_path / "lib", tmp=tmp_path)


def measure(s, name, choose=False, tail=.25, **kw):
    r = s.sound_test_midi("pad", gap_s=2)
    return s.sound_test_measure(r["plan_id"], play(s._test_load(r["plan_id"])["plan"], s.cfg.ws / f"{name}.wav", tail=tail), choose=choose, **kw)


def names(rows):
    return [r["name"] for r in rows]


def test_reading_a_file(tmp_path):
    f = write(tmp_path / "a.vstpreset", attrs={"PlugInName": "Padshop", "MusicalInstrument": "Synth Pad|Drone", "MusicalCharacter": "Dark"})
    r = pi.read_vstpreset(f)
    assert r["valid"] and r["class_id"] == PAD and r["plugin"] == "Padshop" and r["tags"] == ["Synth Pad", "Drone", "Dark"]
    assert set(pi.vstpreset_info(str(f))) == {"path", "valid", "version", "class_id"}
    assert pi.read_vstpreset(write(tmp_path / "b.vstpreset", xml=b"<broken"))["tags"] == []
    whole = f.read_bytes()
    for n in range(len(whole)):  # a file cut anywhere is no crash
        (tmp_path / "c.vstpreset").write_bytes(whole[:n])
        assert pi.read_vstpreset(tmp_path / "c.vstpreset")["valid"] is (n >= 48)
    (tmp_path / "d.vstpreset").write_bytes(whole[:40] + b"\xff" * 8 + whole[48:])
    assert pi.read_vstpreset(tmp_path / "d.vstpreset")["valid"]


def test_no_entity_of_a_file_is_opened(tmp_path):
    (tmp_path / "secret").write_text("SECRET")
    xml = f'<!DOCTYPE m [<!ENTITY x SYSTEM "{(tmp_path / "secret").as_uri()}">]><MetaInfo><Attribute id="PlugInName" value="ok"/><Attribute id="MusicalStyle" value="a">&x;</Attribute></MetaInfo>'.encode()
    assert "SECRET" not in str(pi.read_vstpreset(write(tmp_path / "x.vstpreset", xml=xml)))


def test_documents_in_onedrive(tmp_path, monkeypatch):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("OneDrive", str(tmp_path / "OneDrive"))
    real = pi._documents
    monkeypatch.setattr(pi, "_documents", lambda: [d for d in real() if d.is_relative_to(tmp_path)])  # Windows also names the real Documents folder of the user
    f = write(tmp_path / "OneDrive" / "Документы" / "VST3 Presets" / "UVI" / "Falcon" / "FC_Pad.vstpreset")
    roots = pi.preset_roots()
    assert len(roots) == len(set(map(str, roots)))
    assert pi.find_vstpresets("Falcon") == [str(f)]


def test_index_again_and_again(env):
    s, d = env.s, env.docs
    a = write(d / "Steinberg" / "Padshop" / "Dark" / "Deep Drone.vstpreset")
    write(d / "UVI" / "Falcon" / "FC_Pad.vstpreset", FAL)
    (d / "UVI" / "Falcon" / "bad.vstpreset").write_bytes(b"nothing")
    r = s.preset_index()
    assert r["new"] == 2 and len(r["damaged_files"]) == 1 and r["catalogue"]["by_plugin"] == {"Padshop": 1, "Falcon": 1}
    assert s.preset_index()["unchanged"] == 2
    row = s.preset_search(text="deep")["by_name_only"][0]
    assert row["bank"] == "Dark" and row["path"] == str(a)
    s.preset_rate(row["id"], rating=5, note="cellar")
    write(a, body=b"another state", attrs={"MusicalInstrument": "Drone"})
    assert s.preset_index()["changed"] == 1
    row = s.preset_search(text="deep")["by_name_only"][0]
    assert row["rating"] == 5 and row["note"] == "cellar" and row["tags"] == ["Drone"]
    a.unlink()
    assert s.preset_index()["gone"] == 1 and s.preset_index()["gone"] == 0
    r = s.preset_search(text="deep")
    assert not r["by_name_only"] and r["left_out"] == {"file_missing": 1}
    write(a, body=b"another state", attrs={"MusicalInstrument": "Drone"})
    assert s.preset_index()["back"] == 1
    assert s.preset_search(text="deep")["by_name_only"][0]["rating"] == 5


def test_a_moved_file_keeps_its_judgement(env):
    s, d = env.s, env.docs / "Steinberg" / "Padshop"
    a = write(d / "Mist.vstpreset")
    s.preset_index()
    pid = s.preset_rate(plugin="Padshop 2", preset="mist", rating=4)["id"]
    measure(s, "m", preset_id=pid)
    (d / "New").mkdir()
    os.rename(a, d / "New" / "Mist.vstpreset")
    r = s.preset_index()
    assert (r["moved"], r["new"], r["gone"]) == (1, 0, 0)
    row = s.preset_search(text="mist")["measured"][0]
    assert row["id"] == pid and row["rating"] == 4 and row["bank"] == "New"
    write(d / "Other" / "Mist.vstpreset", body=b"quite different")  # a second one of that name is another sound
    assert s.preset_index()["new"] == 1
    with pytest.raises(ValueError, match="more than once"):
        s.preset_rate(plugin="Padshop", preset="Mist", rating=1)


def test_an_unplugged_drive_loses_nothing(env):
    s = env.s
    write(env.lib / "mine" / "Hollow.vstpreset")
    s.cfg.preset_dirs = [str(env.lib)]
    assert s.preset_index()["plugin_not_recognised"] == 1
    env.lib.rename(env.tmp / "away")
    r = s.preset_index()
    assert r["gone"] == 0 and str(env.lib) in r["absent_folders"]
    assert names(s.preset_search(text="hollow")["by_name_only"]) == ["Hollow"]


def test_class_id_names_the_plugin(env):
    write(env.docs / "UVI" / "Falcon" / "One.vstpreset", FAL)
    write(env.lib / "Two.vstpreset", FAL)
    assert env.s.preset_index([str(env.lib)])["catalogue"]["by_plugin"] == {"Falcon": 2}
    with pytest.raises(PermissionError):
        env.s.preset_index([str(env.tmp)])


def test_files_in_the_cloud_are_not_downloaded(env, monkeypatch):
    f = write(env.docs / "UVI" / "Falcon" / "Far.vstpreset", FAL)
    monkeypatch.setattr(catalogue, "_stamp", lambda st: "1:1")
    real, cloud = catalogue.getattr if hasattr(catalogue, "getattr") else getattr, [True]
    monkeypatch.setattr(catalogue, "getattr", lambda o, n, d=None: (0x400000 if cloud[0] else 0) if n == "st_file_attributes" else real(o, n, d), raising=False)
    monkeypatch.setattr(catalogue, "read_vstpreset", lambda p: pytest.fail("read") if cloud[0] else pi.read_vstpreset(p))
    r = env.s.preset_index()
    assert r["names_only_in_the_cloud"] == 1 and r["new"] == 1
    cloud[0] = False
    assert env.s.preset_index()["changed"] == 1 and env.s._catalogue().find("Falcon", f.stem)[0]["class_id"] == FAL


def test_measured_before_guessed(env):
    s = env.s
    for n in ("Dark Bell", "Dark Metal Chime", "Sunny Pad"):
        write(env.docs / "Steinberg" / "Padshop" / f"{n}.vstpreset")
    s.preset_index()
    r = measure(s, "bell", plugin="padshop", preset="dark bell")
    assert r["catalogue"]["new_in_catalogue"] is False and r["profile"]["preset"] == "Dark Bell" and r["profile"]["plugin"] == "Padshop"
    r = s.preset_search("haunting bells")
    assert names(r["measured"]) == ["Dark Bell"] and names(r["by_name_only"]) == ["Dark Metal Chime"]
    assert any(m.startswith("release_s") for m in r["measured"][0]["misses"]) and "cannot load" in r["load"]
    slow = s.preset_search(targets={"attack_s": [2, 10]})["measured"][0]
    fast = s.preset_search(targets={"attack_s": [0, .1], "pitched": True})["measured"][0]
    assert fast["score"] == 1 and slow["score"] < .5
    write(env.docs / "Steinberg" / "Padshop" / "Dark Bell.vstpreset", body=b"saved again")
    s.preset_index()
    r = s.preset_search("haunting bells")
    assert not r["measured"] and any("out of date" in x.get("measurement", "") for x in r["by_name_only"])


def test_the_plugin_name_is_no_hint(env):
    for n in ("Deep Pad", "Laser"):
        write(env.docs / "Steinberg" / "Padshop" / f"{n}.vstpreset")
    env.s.preset_index()
    assert names(env.s.preset_search("dark analog pad")["by_name_only"]) == ["Deep Pad"]


def test_factory_sound_and_projects(env):
    s = env.s
    r = measure(s, "x", choose=True, plugin="Pigments", preset="Ancient Menace")
    assert r["catalogue"]["new_in_catalogue"] and r["in_palette"]
    s.project_create("Song B")  # the catalogue belongs to all projects
    hit = s.preset_search(text="menace")["measured"][0]
    assert hit["used_in"] == ["Song A"] and "path" not in hit
    r = s.preset_search(not_used_in=["song a"])
    assert not r["measured"] and r["left_out"] == {"used_in_these_projects": 1} and "warning" not in r
    assert "Song X" .casefold() in s.preset_search(not_used_in=["Song X"])["warning"]
    s.preset_rate(hit["id"], avoid=True)
    assert s.preset_search()["left_out"] == {"avoided_by_user": 1}
    s.preset_rate(hit["id"], avoid=False)
    assert s.preset_search()["measured"]
    again = NocturneServiceExt(s.cfg)
    assert names(again.preset_search(plugin="pigments 7")["measured"]) == ["Ancient Menace"]


def test_register(env):
    measure(env.s, "r", plugin="P", preset="Q")
    assert env.s.preset_search(note_range=[36, 48])["measured"][0]["register_fit"] > .8
    assert "no test note" in env.s.preset_search(note_range=[110, 120])["measured"][0]["register_fit"]
    from nocturne.preset_ops import register_fit
    p = {"loudness_by_register_lufs": {"36": -50, "60": -20, "84": -20}}
    assert register_fit(p, 30, 40) == 0 and register_fit(p, 55, 65) == 1


def test_rating_breaks_a_tie(env):
    s = env.s
    for n in ("A", "B"):
        measure(s, n, plugin="P", preset=n)
    s.preset_rate(plugin="P", preset="B", rating=5, tags=["cellar "])
    assert names(s.preset_search(targets={"pitched": True})["measured"]) == ["B", "A"]
    assert names(s.preset_search(min_rating=4)["measured"]) == ["B"] == names(s.preset_search(text="cellar")["measured"])


@pytest.mark.parametrize("kw", [dict(kind="nonsense"), dict(targets={"x": [1, 2]}), dict(targets={"attack_s": [3, 1]}), dict(targets={"attack_s": True}), dict(targets={"pitched": [0, 1]}), dict(note_range=[60]), dict(note_range=[70, 60])])
def test_wrong_questions(env, kw):
    with pytest.raises(ValueError):
        env.s.preset_search(**kw)


def test_wrong_judgements(env):
    s = env.s
    for kw in (dict(plugin="P", preset="Q"), dict(plugin="P", rating=3), dict(rating=3), dict(plugin="P", preset="Q", rating=6), dict(plugin="P", preset="Q", note="password: x"), dict(plugin="P", preset="Q", used_in=" ")):
        with pytest.raises(ValueError):
            s.preset_rate(**kw)
    with pytest.raises(KeyError):
        s.preset_rate(99, rating=3)
    with pytest.raises(ValueError, match="together"):
        measure(s, "z", plugin="Padshop")
    assert s.preset_search()["measured"] == [] and "preset_index" in s.preset_search()["note"]


def test_through_the_gateway(env):
    from nocturne import registry
    registry.collect(env.s)
    assert registry.call("preset_search", {"targets": {"attack_s": [2, 10], "pitched": True}, "note_range": [26, 38]})["measured"] == []
    registry.call("preset_rate", {"plugin": "P", "preset": "Q", "rating": 4})
    r = registry.call("preset_search", {"targets": {"attack_s": [2, 10], "pitched": True}})
    assert r["wanted"]["targets"] == {"attack_s": (2, 10), "pitched": True} and names(r["by_name_only"]) == ["Q"]
