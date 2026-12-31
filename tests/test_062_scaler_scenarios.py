"""The integration scenarios A-F of the task, from the prompt to a verified readback, against the in-memory Scaler.

These prove the logic of SIE. What the real Scaler 3.4 did is recorded in docs/SCALER_REPORT_RU.md."""
import pytest
from scaler_fake import FakePlayer, FakeScaler

from nocturne import registry
from nocturne.config import Config
from nocturne.gateway.server import build
from nocturne.scaler import ops
from nocturne.scaler.adapter import ScalerAdapter
from nocturne.theory.core import Note
from test_061_scaler_live import quick  # noqa: F401  (fixture)


@pytest.fixture
def mcp(tmp_path, quick):  # noqa: F811
    srv, svc = build(Config(workspace=str(tmp_path), scaler_enabled=True))
    f = FakeScaler()
    svc._sie_adapter = lambda: ScalerAdapter(f, FakePlayer(f), quick.sleep)

    def call(op_, **a):
        return registry.call("scaler_" + op_, a)
    call.fake, call.svc = f, svc
    call("connect")
    return call


def run(mcp, prompt):
    r = mcp("compose", prompt=prompt)
    a = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    assert a["status"] == "VERIFIED_IN_SCALER", (a.get("error"), a.get("problems"))
    return r, a


def test_A_dark_ambient(mcp):
    r, a = run(mcp, "Dark Ambient, 64 bars, 60 BPM, D Phrygian: harmony, drone, main melody, two slow counterpoints; last 16 bars smooth modulation to F Locrian")
    assert set(r["tracks"]) == {"Harmony Main", "Drone", "Lead Melody", "Counterpoint I", "Counterpoint II"}
    assert r["modulations"][0]["new_centre_formed"] and r["modulations"][0]["bars"] == 16 and r["quality"]["overall"] >= 80
    assert mcp.fake.tempo == 60 and len(mcp.fake.tracks) == 5
    assert mcp("verify", plan_id=r["plan_id"])["status"] == "VERIFIED_IN_SCALER"


def test_B_dark_berlin_school(mcp):
    r, a = run(mcp, "Dark Berlin School, 128 bars, 80 BPM, D Locrian -> G Locrian -> C Locrian, two complementary sequences, modal bass, independent atmospheric voices")
    assert {"Berlin Sequence I", "Berlin Sequence II", "Modal Bass"} <= set(r["tracks"])
    assert [m["to"] for m in r["modulations"]] == ["G locrian", "C locrian"] and all(m["new_centre_formed"] for m in r["modulations"])
    seq = next(t["notes"] for t in mcp.fake.tracks if t["name"] == "SIE Berlin Sequence I")
    per_bar = [sum(1 for n in seq if b * 4 <= n.start < b * 4 + 4) for b in range(int(min(n.start for n in seq) // 4) + 1, int(max(n.start for n in seq) // 4))]
    assert min(per_bar) >= .5 * max(per_bar), "the rhythm keeps going through the modulations"


def test_C_dungeon_synth(mcp):
    r, a = run(mcp, "Dungeon Synth 96 bars 72 BPM, main motif melody, imitative counterpoint, bass, open fifths, E Phrygian to B Aeolian")
    assert r["modulations"][0]["to"] == "B natural_minor" and r["quality"]["scores"]["Musical Development"]["score"] >= 60
    assert "Counterpoint I" in r["tracks"] and max(n.end for t in mcp.fake.tracks for n in t["notes"]) <= 384.1


def test_D_symphonic_black_metal_with_given_theme(mcp):
    riff = [Note([50, 50, 53, 51, 50, 50, 56, 55][i % 8], i * 2.0, 2.0, 100) for i in range(32)]
    r = mcp("compose", prompt="Symphonic Black Metal, 16 bars, 160 BPM, two choir voices, counterpoint, bass, D harmonic minor")
    a = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    assert a["status"] == "VERIFIED_IN_SCALER"
    t = mcp("create_track", name="Guitar theme", notes=[n.as_dict() for n in riff], confirm=True)
    assert t["status"] == "VERIFIED_IN_SCALER"
    c = mcp("generate_counterpoint", against="Guitar theme", kind="free", prompt="Symphonic Black Metal", position="above")
    f = c["independence"]["Counterpoint I"]
    assert c["against"].startswith("SIE Guitar") and f["score"] >= .5
    assert mcp("apply_arrangement", plan_id=c["plan_id"], confirm=True)["status"] == "VERIFIED_IN_SCALER"


def test_E_bidirectional_edit(mcp):
    mel = [Note(62 + [0, 1, 3, 5, 3, 1][i % 6], i * 2.0, 2.0, 80) for i in range(32)]
    mcp.fake.user_track("My Theme", mel)
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    e = mcp("edit_track", track="My Theme", from_bar=5, to_bar=8, operation="transpose", semitones=12, confirm=True)
    assert e["status"] == "VERIFIED_IN_SCALER" and e["other_bars_in_scaler"]["outside_unchanged"]
    new = next(t["notes"] for t in mcp.fake.tracks if t["name"] == e["edited_track"])
    assert [n.pitch for n in new] == [n.pitch + (12 if 16 <= n.start < 32 else 0) for n in mel]
    assert next(t["notes"] for t in mcp.fake.tracks if t["name"] == "My Theme") == mel, "the user's own track is kept"
    w = mcp("edit_track", track="My Theme", from_bar=9, to_bar=12, operation="rework", confirm=True)
    assert w["status"] == "VERIFIED_IN_SCALER" and w["other_bars_in_scaler"]["outside_unchanged"]


def test_F_harmony_changed_by_the_user_between_plan_and_apply(mcp):
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    h = mcp("reharmonize", from_bar=9, to_bar=16)
    mcp.fake.tracks[0]["notes"] = mcp.fake.tracks[0]["notes"][:-1]
    a = mcp("apply_arrangement", plan_id=h["plan_id"], confirm=True, replace_existing=True)
    assert a["status"] == "FAILED" and a["conflict"] and "nothing was changed" in a["note"]


def test_F_readback_impossible_is_never_a_success(mcp, monkeypatch):
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    real, n = mcp.fake._save_midi, [0]

    def once(path):
        n[0] += 1
        if n[0] == 1:
            real(path)
    monkeypatch.setattr(mcp.fake, "_save_midi", once)
    a = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    assert a["status"] == "FAILED" and "exported file" in a["error"] and "scaler_rollback" in a["hint"]


def test_a_whole_piece_is_listened_to_after_it_was_written(mcp, monkeypatch):
    monkeypatch.setattr(ops, "LISTEN", True)
    r = mcp("compose", prompt="Dark Ambient, 16 bars, 60 BPM, D Phrygian: harmony, drone, main melody, one counterpoint", confirm=True)
    b = r["applied"]["balance"]
    assert r["status"] == "VERIFIED_IN_SCALER" and mcp.fake.audio_exports == len(mcp.fake.tracks) == len(b["tracks"]) and b["tracks"]["SIE Lead Melody"]["part"] == "lead"
    assert not b["ok"] and b["suggestion"]["sounds"]["SIE Lead Melody"] == "Dusty Nostalgia", "new tracks start with the sound nobody hears"
    assert not any(t.get("solo") or t.get("mute") for t in mcp.fake.tracks)
