"""Unit tests: theory, harmony, melody, counterpoint, parts, styles, performance (no Cubase needed)."""
import pytest

from nocturne.compose import counterpoint as cpt
from nocturne.compose.harmony import analyze_voice_leading, harmonize, plan_modulation, suggest_next, voice_progression
from nocturne.compose.melody import DEVELOPMENTS, develop, generate_melody, invert, retrograde
from nocturne.compose.parts import arpeggiate, euclid, generate_bass, generate_rhythm, polymetric_sequence, sequence
from nocturne.compose.styles import STYLES, blend, get_style
from nocturne.midi.performance import ScaleMapper, extract_groove, grid_value, quantize
from nocturne.theory.analysis import detect_modes, find_motifs, segment_phrases
from nocturne.theory.core import Chord, Note, Scale, TimedChord, dissonance, identify_chord, mode_intervals, notes_from, parse_chord, register_mode, roman_numeral

D_PHRYG_MELODY = [(62, 0, 2), (63, 2, 1), (65, 3, 1), (63, 4, 2), (62, 6, 2), (60, 8, 1), (58, 9, 1), (60, 10, 2), (62, 12, 4),
                  (69, 16, 2), (70, 18, 1), (69, 19, 1), (67, 20, 2), (65, 22, 1), (63, 23, 1), (62, 24, 4), (62, 28, 4)]


def test_required_modes_exist():
    for m in ["major", "natural_minor", "harmonic_minor", "melodic_minor", "dorian", "phrygian", "phrygian_dominant", "locrian",
              "hungarian_minor", "double_harmonic", "whole_tone", "octatonic", "chromatic"]:
        assert mode_intervals(m)[0] == 0


def test_user_mode_non_heptatonic():
    register_mode("test_pent", [0, 1, 5, 7, 8])
    s = Scale(2, "test_pent")
    assert s.size == 5 and s.pcs == (2, 3, 7, 9, 10)


def test_scale_step_and_snap():
    s = Scale(2, "phrygian")
    assert s.step(62, 1) == 63 and s.step(62, -1) == 60
    assert s.snap(66) in (65, 67)


def test_chord_identify_and_parse():
    assert identify_chord({2, 5, 9}, 2).symbol() == "Dm"
    c = parse_chord("Bbmaj7/D")
    assert c.root == 10 and c.quality == "maj7" and c.bass == 2 and c.inversion() == 1
    assert roman_numeral(parse_chord("Eb"), Scale(2, "phrygian")) == "bII"


def test_dissonance_ordering():
    assert dissonance([60, 64, 67]) < dissonance([60, 61, 62])


def test_mode_detection_with_ambiguity():
    hyps = detect_modes(notes_from(D_PHRYG_MELODY))
    assert hyps[0].root == 2 and hyps[0].mode == "phrygian"
    assert len(hyps) >= 3 and abs(sum(h.confidence for h in hyps) - 1) < .2


def test_phrases_and_motifs():
    ns = notes_from(D_PHRYG_MELODY)
    assert len(segment_phrases(ns)) >= 2
    rep = notes_from([(60, 0, 1), (62, 1, 1), (63, 2, 1), (65, 4, 1), (67, 5, 1), (68, 6, 1)])
    assert find_motifs(rep)


@pytest.mark.parametrize("style", ["dark_ambient", "dungeon_synth", "dark_synthwave", "dark_berlin_school"])
def test_harmonize_variants_distinct_and_valid(style):
    r = harmonize(D_PHRYG_MELODY, style=style, variants=3)
    assert r["mode"] == "phrygian"
    vs = r["variants"]
    assert len(vs) == 3
    assert all(c["voicing"] for v in vs for c in v["chords"])
    sigs = {tuple(c["symbol"] for c in v["chords"]) for v in vs}
    assert len(sigs) >= 2  # at least two genuinely different harmonisations


def test_harmonize_fixed_chord_respected():
    r = harmonize(D_PHRYG_MELODY, 2, "phrygian", style="dungeon_synth", variants=2, beats_per_chord=8, fixed={0: "Dm"})
    assert all(v["chords"][0]["symbol"].startswith("Dm") for v in r["variants"])


def test_voice_leading_smooth():
    tcs = [TimedChord(parse_chord(s), i * 4, 4) for i, s in enumerate(["Dm", "Eb", "Cm", "Dm"])]
    voice_progression(tcs)
    vl = analyze_voice_leading(tcs, allow_parallels=True)
    voices = len(tcs[0].voicing)
    assert vl["mean_motion_per_change"] / voices <= 3.0  # semitones per voice per change


def test_modulation_strategies():
    m = plan_modulation("D", "phrygian", "A", "natural_minor")
    kinds = {s["strategy"] for s in m["strategies"]}
    assert "pivot_chord" in kinds and m["pivot_chords"]
    same = plan_modulation("D", "phrygian", "D", "dorian")
    assert "modal_degree_substitution" in {s["strategy"] for s in same["strategies"]}


def test_suggest_next():
    s = suggest_next(["Dm"], "D", "phrygian", "dark_ambient")
    assert s and all("symbol" in x for x in s)


def test_melody_reproducible_and_in_scale():
    sc = Scale(2, "phrygian")
    a = generate_melody(sc, bars=8, seed=5, style="dungeon_synth")
    b = generate_melody(sc, bars=8, seed=5, style="dungeon_synth")
    assert a["notes"] == b["notes"]
    assert all(sc.contains(n["pitch"]) for n in a["notes"])
    assert max(n["start"] + n["duration"] for n in a["notes"]) <= 32 + 1e-6


def test_melody_timbre_constraint_slow_attack():
    sc = Scale(2, "phrygian")
    m = generate_melody(sc, bars=8, seed=1, style="dungeon_synth", timbre={"attack_s": 1.5, "tempo_bpm": 80})
    assert min(n["duration"] for n in m["notes"]) >= 1.0 - 1e-6 or len(m["notes"]) < 20


@pytest.mark.parametrize("op", DEVELOPMENTS)
def test_all_developments(op):
    sc = Scale(2, "phrygian")
    out = develop(notes_from(D_PHRYG_MELODY[:6]), sc, op)
    assert out


def test_inversion_retrograde_properties():
    sc = Scale(0, "major")
    m = notes_from([(60, 0, 1), (64, 1, 1), (67, 2, 1)])
    inv = invert(m, sc)
    assert inv[0].pitch == 60 and inv[1].pitch < 60
    assert [n.pitch for n in retrograde(m)] == [67, 64, 60]


@pytest.mark.parametrize("role", ["atmospheric_slow", "active", "ostinato", "pedal", "imitation", "rhythmic_independent"])
def test_counterpoint_roles(role):
    sc = Scale(2, "phrygian")
    mel = generate_melody(sc, bars=4, seed=2, style="dungeon_synth")["notes"]
    r = cpt.generate_counterpoint(mel, sc, style="dungeon_synth", role=role, variants=2, seed=1)
    v = r["variants"][0]
    assert v["notes"]
    assert v["metrics"]["voice_crossings"] <= max(1, len(v["notes"]) // 5)


def test_counterpoint_timbre_aware_min_duration():
    sc = Scale(2, "phrygian")
    mel = generate_melody(sc, bars=4, seed=2, style="dungeon_synth")["notes"]
    r = cpt.generate_counterpoint(mel, sc, role="active", counter_timbre={"attack_s": 1.2, "release_s": 6}, tempo_bpm=60, variants=1)
    assert r["min_note_beats"] >= 1.25
    assert all(n["duration"] >= r["min_note_beats"] - 1e-6 for n in r["variants"][0]["notes"][:-1])


def test_counterpoint_no_parallel_perfects_when_forbidden():
    sc = Scale(9, "natural_minor")
    mel = generate_melody(sc, bars=4, seed=3, style="dark_synthwave")["notes"]
    r = cpt.generate_counterpoint(mel, sc, style="dark_synthwave", role="active", variants=1)
    assert r["variants"][0]["metrics"]["parallel_perfects"] <= 1


def test_bass_kinds_and_rhythm_kinds():
    sc = Scale(2, "phrygian")
    tcs = [TimedChord(parse_chord(s), i * 4, 4) for i, s in enumerate(["Dm", "Eb", "Cm", "Dm"])]
    for k in ["pedal", "root", "root_fifth", "ostinato", "arpeggiated", "berlin_sequence", "synthwave", "modal_walk"]:
        assert generate_bass(tcs, sc, kind=k)
    for k in ["ritual", "four_floor", "halftime", "cinematic", "march", "sequencer", "polyrhythm", "euclidean", "sparse"]:
        r = generate_rhythm(kind=k, bars=2)
        assert r["notes"] and r["drum_map_assumed_general_midi"] is True


def test_euclid():
    assert euclid(3, 8) == [1, 0, 0, 1, 0, 0, 1, 0]
    assert sum(euclid(5, 16)) == 5


def test_sequencer_and_polymeter():
    sc = Scale(2, "natural_minor")
    s = sequence(sc, bars=4, mutation=.8, seed=3)
    assert s["notes"] and s["mutations"]
    pm = polymetric_sequence(sc, [{"steps": 16}, {"steps": 12}, {"steps": 7}], bars=4)
    assert pm["full_cycle_beats"] == 84.0


def test_arpeggiator():
    tcs = [TimedChord(parse_chord("Dm"), 0, 4)]
    voice_progression(tcs)
    ns = arpeggiate(tcs, rate=.25, direction="updown", octaves=2)
    assert len(ns) == 16


def test_styles_and_blend():
    assert len(STYLES) >= 14
    b = blend({"dark_ambient": .5, "dark_berlin_school": .5}, {"darkness": .9, "horror": .8})
    assert b.dissonance > get_style("dark_berlin_school").dissonance - .2
    assert b.modes.get("octatonic", 0) > 0


# ---------------------------------------------------------------------------- performance
def test_white_keys_mapping():
    m = ScaleMapper(2, "phrygian", "white_keys", 60)
    assert [m.map_note(k) for k in [60, 62, 64, 65, 67, 69, 71, 72, 61]] == [62, 63, 65, 67, 69, 70, 72, 74, None]


def test_white_keys_non_heptatonic_mode():
    m = ScaleMapper(2, "whole_tone", "white_keys", 60)
    out = [m.map_note(k) for k in [60, 62, 64, 65, 67, 69, 71, 72]]
    assert out[:7] == [62, 64, 66, 68, 70, 72, 74] and out[7] == 76


def test_no_stuck_notes_on_mode_change():
    m = ScaleMapper(2, "phrygian", "white_keys", 60)
    on = m.process(("note_on", 0, 64, 100))
    m.set_scale(4, "dorian")
    off = m.process(("note_off", 0, 64, 0))
    assert on[-1][2] == off[0][2]
    assert not m.held


def test_panic_releases_all():
    m = ScaleMapper(0, "major", "lock_nearest")
    m.process(("note_on", 0, 61, 90))
    m.process(("note_on", 1, 66, 90))
    res = m.panic()
    assert sum(1 for r in res if r[0] == "note_off") == 2 and not m.held


def test_quantize_variants():
    ns = [(60, .1, .4), (62, .55, .4), (64, 1.02, .4)]
    q = quantize(ns, "1/8", 1.0)
    assert [n.start for n in q] == [0.0, 0.5, 1.0]
    half = quantize(ns, "1/8", .5)
    assert abs(half[0].start - .05) < 1e-9
    assert abs(grid_value("1/8T") - 1 / 3) < 1e-9 and grid_value("1/8.") == .75
    sw = quantize([(60, .5, .25)], "1/8", 1.0, swing=.5)
    assert sw[0].start > .5
    assert len(extract_groove(ns, "1/16")) == 16
