"""1.1.0: legato for MPE instruments, and faults that levels do not show, on audio whose faults are known."""
import json
from pathlib import Path

import mido
import numpy as np
import pytest
import soundfile as sf

from nocturne import registry
from nocturne.audio import faults
from nocturne.config import Config
from nocturne.ir.model import Clip, NoteEv, Track
from nocturne.midi import mpe
from nocturne.service_ext import NocturneServiceExt

SR = 24000
LINE = [(51, 0, 3), (48, 3, 1), (55, 4, 2), (55, 6, 1.5), (53, 7.5, .5), (51, 8, 2), (60, 10, 2), (58, 12, 2), (53, 14, 2)]


def rows(line=LINE, **k):
    return [{"pitch": p, "start": s, "duration": d, **k} for p, s, d in line]


def marked(*starts):
    return [{**r, "phrase": r["start"] in starts} for r in rows()]


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


# ------------------------------------------------------------------ the part
def test_a_phrase_is_struck_once_and_every_note_sounds_at_its_pitch(svc):
    r = svc.mpe_melody(rows(vibrato=20), "Lament", bpm=60)
    assert r["status"] == "PLAN_ONLY" and (r["written_notes"], r["struck"]) == (9, 1) and r["file_check"]["exact"]
    assert .1 < r["glides_s"][0] <= r["glides_s"][1] <= .42
    got = mpe.read(Path(r["files"]["midi"]))
    assert len(got["holds"]) == 1 and got["pressure"] > 50 and got["brightness"] > 20
    assert "Any" in Path(r["files"]["steps"]).read_text(encoding="utf-8")


def test_separate_notes_and_phrases(svc):
    assert svc.mpe_melody(rows(), bpm=60, style="separate")["struck"] == 9
    assert [p["bar"] for p in svc.mpe_melody(marked(4, 10), bpm=60)["phrases"]] == [1, 2, 3.5]
    assert svc.mpe_melody(rows(), bpm=60, longest_phrase=8)["struck"] == 2
    rest = [*LINE[:3], (55, 9, 1)]
    assert svc.mpe_melody(rows(rest), bpm=60)["struck"] == 2, "a rest ends a phrase"
    assert svc.mpe_melody([{**r, "phrase": i == 0} for i, r in enumerate(rows(rest))], bpm=60)["struck"] == 1, "marks win over rests"


def test_phrases_that_follow_at_once_overlap_and_take_channels_of_their_own():
    h = mpe.build(mpe.notes_of(marked(8)), 60)
    assert h[0].end == pytest.approx(8.35) and h[1].start == 8 and h[1].end == 16
    h = mpe.build(mpe.notes_of(marked(8)), 120)
    assert h[0].end == pytest.approx(8.7), "the overlap is time, not beats"


def test_two_voices(svc, tmp_path):
    two = rows() + [{"pitch": 36, "start": 0, "duration": 8, "voice": 2}, {"pitch": 38, "start": 8, "duration": 8, "voice": 2}]
    r = svc.mpe_melody(two, bpm=60)
    assert r["struck"] == 2 and len(r["channels"]) == 2 and r["file_check"]["exact"]


def test_pressure_does_not_fall_between_the_notes():
    h = mpe.build(mpe.notes_of(rows(peak=.8)), 60)[0]
    assert min(p[2] for p in h.points if 1 < p[0] < 14.5) > .7


def test_what_cannot_be_played_is_refused(svc):
    for bad, why, k in (([(60, 0, 2), (64, 1, 2)], "two notes at once", {}), ([(40, 0, 1), (64, 1, 1)], "needs a bend", {"bend_range": 12}), ([(200, 0, 1)], "out of range", {})):
        with pytest.raises(ValueError, match=why):
            svc.mpe_melody(rows(bad), bpm=60, **k)
    with pytest.raises(ValueError, match="unknown keys"):
        svc.mpe_melody([{"pitch": 60, "start": 0, "duration": 1, "loud": 1}], bpm=60)
    with pytest.raises(ValueError, match="bpm is needed"):
        svc.mpe_melody(rows())
    with pytest.raises(ValueError, match="more than 15"):
        mpe.write(Path("never.mid"), mpe.build([mpe.MpeNote(40 + i, 0, 4, voice=i + 1) for i in range(16)], 60), "x", 60)


def test_the_check_reads_what_cubase_wrote(svc, tmp_path, monkeypatch):
    r = svc.mpe_melody(rows(), "Lament", bpm=60)
    cpr = svc.cfg.ws / "Song.cpr"
    cpr.write_bytes(b"x")
    source = {"file": r["files"]["midi"]}
    monkeypatch.setattr(svc, "_live", lambda job, timeout: Path(job["out"]).write_bytes(Path(source["file"]).read_bytes()) and {"ok": True})
    assert svc.mpe_check(r["plan_id"], str(cpr))["status"] == "VERIFIED_IN_CUBASE"
    assert "another name" in svc.mpe_check(r["plan_id"], str(cpr), track="Falcon")["why"]
    m = mido.MidiFile(source["file"])  # the bends are lost: only the held note is left
    for t in m.tracks:
        t[:] = [x if x.type != "pitchwheel" else x.copy(pitch=0) for x in t]
    source["file"] = str(tmp_path / "flat.mid")
    m.save(source["file"])
    c = svc.mpe_check(r["plan_id"], str(cpr))
    assert c["status"] == "FAILED" and len(c["wrong_pitch"]) >= 6
    with pytest.raises(KeyError):
        svc.mpe_check("nothing", str(cpr))


# ------------------------------------------------------------------ the sound
def play(line, attack=.02, release=.05, bell=None, drive=0.0, held=False, seconds=17):
    t = np.arange(SR * seconds) / SR
    y = np.zeros(t.size)
    for p, s, d in line:
        f0 = 440 * 2 ** ((p - 69) / 12)
        here = slice(round(s * SR), round((s + d) * SR))
        u, tt = t[here] - s, t[here]
        env = np.clip(u / attack, 0, 1) * np.where(u > d - release, np.clip((d - u) / release, 0, 1), 1) if not held else np.ones(u.size)
        for k in range(1, int(7000 / f0)):
            g = 1 / k ** 1.3 * (1 + (bell[1] - 1) * np.exp(-(np.log2(k * f0 / bell[0]) / .15) ** 2) if bell else 1)
            y[here] += .1 * g * env * np.sin(2 * np.pi * k * f0 * tt)
    if drive:
        y = np.tanh(y * drive) / drive
    return np.stack([y, y], 1)


SUNG = [(p, float(s), float(s + d)) for p, s, d in LINE]


def test_struck_notes_and_legato_are_told_apart():
    hard = faults.attacks(play(LINE), SR, SUNG)
    assert not hard["legato"] and hard["median_dip_db"] > 6 and "mpe_melody" in hard["problems"][0]
    soft = faults.attacks(play(LINE, held=True), SR, SUNG)
    assert soft["legato"] and not soft["problems"] and soft["struck_notes"] <= 1
    with pytest.raises(ValueError, match="silent"):
        faults.attacks(play(LINE) * 0, SR, SUNG)
    with pytest.raises(ValueError, match="from_bar"):
        faults.attacks(play(LINE), SR, [(60, 100.0, 101.0)])


def test_a_fixed_resonance_is_found_and_a_plain_tone_is_clean():
    line = [(p, i * 3.0, 2.5) for i, p in enumerate((45, 52, 47, 55, 50, 57))]
    sung = [(p, s, s + d) for p, s, d in line]
    assert faults.resonances(play(line, seconds=19), SR, sung, tail=.2)["resonances"] == []
    r = faults.resonances(play(line, bell=(2500, 5), seconds=19), SR, sung, tail=.2)["resonances"]
    assert r and r[0]["hz"] == pytest.approx(2500, rel=.15) and r[0]["above_surroundings_db"] > 6
    with pytest.raises(ValueError, match="four notes"):
        faults.resonances(play(line[:2], seconds=19), SR, sung[:2])


def test_distortion_shows_between_the_partials():
    chord = [(45, 0, 16), (52, 0, 16), (56, 0, 16)]
    rng = np.random.default_rng(3)
    clean = play(chord)
    dirty = clean + rng.normal(scale=.006, size=clean.shape)
    a, b = faults.noise_between(clean, SR), faults.noise_between(dirty, SR)
    assert all(b[k] - a[k] > 6 for k in ("300-700", "700-1500", "1500-4000"))
    assert faults.noise_between(clean * .1, SR) == pytest.approx(a, abs=.2), "the level does not matter"
    assert faults.flat_tops(clean, SR) == [] and faults.flat_tops(np.clip(clean, -.12, .12), SR)


def test_overload_compares_two_exports(svc):
    rng = np.random.default_rng(3)
    clean = play([(45, 0, 16), (52, 0, 16)])
    for name, noise in (("was", .006), ("now", 0)):
        d = svc.cfg.ws / "audio" / name
        d.mkdir(parents=True)
        sf.write(d / f"{name} - 01 - Pad.wav", clean + rng.normal(scale=noise, size=clean.shape), SR, subtype="FLOAT")
        sf.write(d / f"{name} - 02 - Bass.wav", np.clip(play([(33, 0, 16)]) * 9, -1, 1), SR, subtype="FLOAT")
        sf.write(d / f"{name} - 03 - Off.wav", clean * 0, SR, subtype="FLOAT")
        sf.write(d / f"{name} - Stereo Out.wav", clean, SR, subtype="FLOAT")
    r = svc.mixing_check_overload(str(d), before=str(d.parent / "was"))
    assert r["tracks"]["Pad"]["verdict"] == "cleaner" and r["tracks"]["Stereo Out"]["verdict"] == "same" and r["tracks"]["Off"] == {"silent": True}
    assert any("'Bass' has flat tops" in p for p in r["problems"]) and any("'Bass' reaches" in p for p in r["problems"]) and not any("Pad" in p for p in r["problems"])
    sf.write(d / "now - 01 - Pad.wav", clean[:SR * 6], SR, subtype="FLOAT")
    with pytest.raises(ValueError, match="same bars"):
        svc.mixing_check_overload(str(d), before=str(d.parent / "was"))


def test_the_notes_come_from_plan_project_or_call(svc):
    svc.project_create("Song", tempo=60)
    svc.project.tracks.append(Track(name="Lead", role="lead", clips=[Clip(start=0, length=16, notes=[NoteEv(pitch=p, start=s, duration=d) for p, s, d in LINE])]))
    f = svc.cfg.ws / "lead.wav"
    sf.write(f, play(LINE), SR, subtype="FLOAT")
    plan = svc.mpe_melody(rows())["plan_id"]  # the tempo comes from the project
    a, b, c = (svc.sound_check_attacks(str(f), **k) for k in ({"track": "Lead"}, {"plan_id": plan}, {"notes": rows()}))
    assert a == b == c and a["notes_measured"] == 8
    later = svc.sound_check_attacks(str(f), notes=rows([(p, s + 8, d) for p, s, d in LINE]), from_bar=3)
    assert later["median_dip_db"] == a["median_dip_db"], "from_bar moves the notes to the start of the export"
    for bad in ({}, {"track": "Lead", "plan_id": plan}, {"track": "Nobody"}):
        with pytest.raises(ValueError):
            svc.sound_check_attacks(str(f), **bad)
    assert svc.sound_check_resonance(str(f), track="Lead")["partials_used"] > 20


def test_the_operations_are_registered(svc):
    registry.collect(svc)
    for n in ("mpe_melody", "mpe_check", "sound_check_attacks", "sound_check_resonance", "mixing_check_overload"):
        json.dumps(registry.REGISTRY[n].describe())
    assert "mpe_melody" in [r["name"] for r in registry.search("legato mpe")[:2]]
