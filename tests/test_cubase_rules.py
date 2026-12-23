"""RMIM standing rules: muted chords track, explicit Chord Track scales, MIDI split at Arranger parts."""
import json

from rmim.compose import cubase_rules as R
from rmim.ir.model import ChordEv, Clip, CompositionBlock, NoteEv, Project, Track


def _fc():
    p = Project(title="FC rules")
    for i, n in enumerate(["Intro", "Build", "Theme", "Cadence"]):
        p.blocks.append(CompositionBlock(name=n, start=16 * i, end=16 * (i + 1), tonal_center=2, mode="aeolian"))

    def C(s, d, sym, r, q, b=None):
        return ChordEv(start=s, duration=d, symbol=sym, root_pc=r, quality=q, bass_pc=b)
    p.harmony = [C(0, 8, "Dm(add9)", 2, "madd9"), C(8, 8, "Bbmaj7", 10, "maj7"), C(16, 8, "Gm(add9)", 7, "madd9"),
                 C(24, 8, "Dm/A", 2, "m", 9), C(32, 8, "Dm(add9)", 2, "madd9"), C(40, 8, "Bbmaj7", 10, "maj7"),
                 C(48, 4, "Gm(add9)", 7, "madd9"), C(52, 4, "Ebmaj7", 3, "maj7"), C(56, 4, "Asus2", 9, "sus2"),
                 C(60, 4, "Dm(add9)", 2, "madd9")]
    p.tracks.append(Track(name="GTR", clips=[Clip(start=0, length=64, notes=[NoteEv(pitch=60, start=x, duration=1, velocity=80)
                                                                             for x in range(0, 64, 2)])]))
    return p


def test_scale_plan_modes_follow_chords():
    plan = R.scale_plan(_fc())
    got = [(s["start_bar"][0], s["cubase_root"], s["cubase_scale"]) for s in plan]
    assert got == [(1, "D", "Aeolian (nat. minor)"), (14, "D", "Phrygian"), (15, "D", "Dorian"), (16, "D", "Aeolian (nat. minor)")]


def test_chords_track_muted_one_item_per_section():
    p = _fc()
    r = R.apply_all(p)
    tr = next(t for t in p.tracks if t.role == "harmony_guide")
    assert tr.mute and tr.name == R.CHORDS_TRACK_NAME and tr.instrument is None
    assert [c.name for c in tr.clips][0] == "A Intro - Dm(add9) Bbmaj7"
    assert len(tr.clips) == 4 and all(c.notes for c in tr.clips)
    assert r["chords_track"]["muted"] is True


def test_midi_split_at_arranger_parts():
    p = _fc()
    r = R.apply_all(p)
    gtr = p.tracks[0]
    assert [(c.start, c.length) for c in gtr.clips] == [(0, 16), (16, 16), (32, 16), (48, 16)]
    assert sum(len(c.notes) for c in gtr.clips) == 32
    assert r["arranger"]["split_midi_at_bars"] == [5, 9, 13]
    assert R.apply_all(p)["clips_split"] == 0  # idempotent


def test_push_args_carry_mute():
    from rmim.reaper.sync import build_push_args
    p = _fc()
    R.apply_all(p)
    a = build_push_args(p)
    ch = next(t for t in a["tracks"] if t["name"] == R.CHORDS_TRACK_NAME)
    assert ch["mute"] is True and ch["instrument"] is None
    assert json.dumps(a)


def test_cubase_export_writes_rule_files(tmp_path):
    from rmim.export.cubase import export
    p = _fc()
    r = export(p, tmp_path, "FULL_HYBRID")
    import pathlib
    root = pathlib.Path(r["root"])
    paths = {str(x.relative_to(root)).replace("\\", "/") for x in root.rglob("*") if x.is_file()}
    assert "02_Harmony/Chords_to_Cubase.mid" in paths
    assert "02_Harmony/Cubase_Chord_Track_Scales.json" in paths
    assert "13_Cubase_Import/Cubase_Steps.md" in paths
    sec = json.loads((root / "03_Arrangement" / "Sections.json").read_text(encoding="utf-8"))
    assert sec["split_midi_at_bars"] == [5, 9, 13] and sec["midi_already_split_at_parts"] is True
    assert len(p.tracks) == 1  # caller IR unchanged


def test_track_colours_by_name():
    from rmim.compose import colors as C
    got = {n: C.role_for(n) for n in ["GTR L (G02 Ethereal Falcon)", "FX05 Long Snare Hall", "FX02 Dark Cathedral",
                                      "DRUMS (Groove Agent)", "PAD2 LOW (Falcon)", "LEAD (Falcon analog)", "BASS DI (live, empty)",
                                      "VOCAL MAIN (empty)", "HARMONY GUIDE (MIDI, empty)", "CHORDS to Cubase (muted)"]}
    assert got == {"GTR L (G02 Ethereal Falcon)": "guitar", "FX05 Long Snare Hall": "fx_return", "FX02 Dark Cathedral": "fx_return",
                   "DRUMS (Groove Agent)": "drums", "PAD2 LOW (Falcon)": "pad", "LEAD (Falcon analog)": "lead",
                   "BASS DI (live, empty)": "bass", "VOCAL MAIN (empty)": "vocal", "HARMONY GUIDE (MIDI, empty)": "chords",
                   "CHORDS to Cubase (muted)": "chords"}
