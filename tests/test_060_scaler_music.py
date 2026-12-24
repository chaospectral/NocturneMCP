"""Scaler Intelligence Engine: the musical core, without any Scaler."""
import pytest

from nocturne.scaler import counterpoint as cpt
from nocturne.scaler import material, midi_io, modal, modulation, planning, quality, timbre, voicing
from nocturne.scaler.task import ScalerTask, parse_prompt
from nocturne.theory.core import Note, Scale, TimedChord, parse_chord


# ------------------------------------------------------------------ prompt -> task
def test_russian_prompt():
    t = parse_prompt("Создай 64 такта в D Locrian для Dark Ambient, мрачность 9, диссонанс 2, четыре голоса и два независимых контрапункта")
    assert (t.root, t.mode, t.bars, t.main_style, t.voices) == ("D", "locrian", 64, "dark_ambient", 4)
    assert t.dials["darkness"] == 9 and t.dials["dissonance"] == 2
    assert {"counterpoint1", "counterpoint2"} <= set(t.tracks)


def test_modulation_in_prompt_and_chain_of_centres():
    t = parse_prompt("Dark Ambient, 64 bars, 60 BPM, D Phrygian; last 16 bars smooth modulation to F Locrian")
    m = t.modulations[-1]
    assert (t.bpm, m.root, m.mode, m.bars) == (60, "F", "locrian", 16)
    c = parse_prompt("Dark Berlin School 128 bars 80 BPM D Locrian -> G Locrian -> C Locrian")
    assert [(x.root, x.mode) for x in c.modulations] == [("G", "locrian"), ("C", "locrian")]


def test_explicit_values_beat_the_genre_and_defaults_are_named():
    a, b = parse_prompt("Dark Ambient, dissonance 0"), parse_prompt("Dark Ambient")
    assert a.dial("dissonance") == 0 and b.dial("dissonance") > 0
    assert b.assumptions


def test_hybrid_styles_with_percentages():
    t = parse_prompt("70% Dark Ambient + 30% Dungeon Synth, 16 bars, A Aeolian")
    assert t.styles["dark_ambient"] == pytest.approx(.7) and t.styles["dungeon_synth"] == pytest.approx(.3)


def test_bad_values_are_refused():
    with pytest.raises(ValueError):
        ScalerTask(mode="no_such_mode")
    with pytest.raises(ValueError):
        ScalerTask(voices=12)
    with pytest.raises(ValueError):
        ScalerTask(dials={"darkness": 42})


# ------------------------------------------------------------------ modes and centres
MODES = ["natural_minor", "phrygian", "locrian", "dorian", "harmonic_minor", "melodic_minor", "phrygian_dominant", "double_harmonic_minor", "hungarian_minor", "neapolitan_minor", "whole_tone", "chromatic"]


@pytest.mark.parametrize("mode", MODES)
def test_every_required_mode_composes(mode):
    p = planning.compose(ScalerTask(mode=mode, bars=16, tracks=["harmony", "melody"]))
    assert p.chords[-1].end == 64 and p.tracks["melody"]
    assert all(2 <= len(set(c.voicing)) <= 8 for c in p.chords)


def test_octatonic_is_known():
    assert any("octatonic" in m or "diminished" in m for m in __import__("nocturne.theory.core", fromlist=["MODES"]).MODES)


def test_locrian_keeps_its_centre_without_a_perfect_fifth():
    p = planning.compose(parse_prompt("Dark Ambient, 32 bars, D Locrian, drone, melody"))
    allv = [n for v in p.tracks.values() for n in v]
    s = Scale(2, "locrian")
    c = modal.centre_strength(allv, s, 0, 128)
    assert c["strength"] >= .62
    assert not any(n.pitch % 12 == 9 for n in allv), "A natural is not in D Locrian"


@pytest.mark.parametrize("where", ["Dark Ambient 32 bars D Locrian", "Dungeon Synth 32 bars E Phrygian", "Gothic Ambient 32 bars D Aeolian"])
def test_dark_is_not_automatically_dissonant(where):
    from nocturne.theory.core import dissonance
    r = lambda d: (lambda p: sum(dissonance(list(c.voicing)) for c in p.chords) / len(p.chords))(planning.compose(parse_prompt(f"{where}, darkness 9, dissonance {d}")))
    assert r(1) < r(9)


@pytest.mark.parametrize("q,want", [("Dark Ambient, 32 bars, D Locrian, melody and two counterpoints", ["D locrian"]), ("Gothic Ambient 32 bars, G harmonic minor, choir", ["G harmonic_minor"]),
                                    ("Dungeon Synth 48 bars, melody, E Phrygian to B Aeolian", ["E phrygian", "B natural_minor"])])
def test_centres_are_heard_again_in_the_notes(q, want):
    p = planning.compose(parse_prompt(q))
    got = [c["centre"] for c in material.centre_map([n for v in p.tracks.values() for n in v], p.task.bars)]
    assert got == want


# ------------------------------------------------------------------ modulation
@pytest.mark.parametrize("a,b", [(("D", "locrian"), ("G", "locrian")), (("D", "phrygian"), ("F", "locrian")), (("E", "phrygian"), ("B", "natural_minor")), (("D", "harmonic_minor"), ("F", "harmonic_minor"))])
@pytest.mark.parametrize("bars", [4, 8, 16, 32])
def test_three_modulations_of_every_length(a, b, bars):
    vs = modulation.variants(modulation.scale_of(*a), modulation.scale_of(*b), bars=bars)
    assert [v["variant"] for v in vs] == ["seamless", "dark_cinematic", "abyssal"]
    for v in vs:
        assert v["possible"], v.get("reason")
        ch = modulation.to_timed(v)
        assert ch[-1].end - ch[0].start == bars * 4
        assert len({c["symbol"] for c in v["chords"]}) >= 2
        assert v["common_degrees"] is not None and v["voice_motion"] and v["tension_curve"]
    if bars >= 8:
        assert all(v["new_centre"]["formed"] for v in vs), [v["new_centre"] for v in vs]


def test_modulation_continues_from_the_given_voicing():
    v = modulation.build(modulation.scale_of("D", "locrian"), modulation.scale_of("G", "locrian"), bars=8, start_voicing=(50, 56, 62, 65))
    first = v["chords"][0]["voicing"]
    assert max(abs(x - y) for x, y in zip(sorted(first), (50, 56, 62, 65))) <= 5


# ------------------------------------------------------------------ voices
@pytest.mark.parametrize("voices", range(2, 9))
def test_two_to_eight_voices(voices):
    ch = [TimedChord(parse_chord(s), i * 4.0, 4.0) for i, s in enumerate(["Dm", "Bb", "Gm", "Eb", "Dm"])]
    voicing.lead_voices(ch, voices, "minimal_movement")
    assert all(len(c.voicing) == voices and list(c.voicing) == sorted(c.voicing) for c in ch)
    a = voicing.analyze([c.voicing for c in ch], "minimal_movement")
    assert a["crossings"] == 0 and a["mean_motion"] < 5


@pytest.mark.parametrize("mode", list(voicing.MODES))
def test_every_voice_leading_mode(mode):
    ch = [TimedChord(parse_chord(s), i * 4.0, 4.0) for i, s in enumerate(["Dm", "Cm", "Eb", "Dm"])]
    voicing.lead_voices(ch, 4, mode)
    assert all(c.voicing for c in ch)


def test_classical_mode_avoids_parallel_fifths_and_octaves():
    ch = [TimedChord(parse_chord(s), i * 4.0, 4.0) for i, s in enumerate(["Dm", "Gm", "Bb", "Eb", "Cm", "Dm"])]
    voicing.lead_voices(ch, 4, "classical")
    assert voicing.analyze([c.voicing for c in ch], "classical")["parallel_perfects"] == 0


CANTUS = [Note(p, i * 4.0, 4.0) for i, p in enumerate([62, 65, 64, 62, 67, 65, 69, 67, 65, 64, 62])]


@pytest.mark.parametrize("kind", [1, 2, 3, 4])
def test_strict_species(kind):
    r = cpt.species(CANTUS, Scale(2, "dorian"), kind)
    assert r["notes"] and len(r["violations"]) <= 1, r["violations"]


def test_free_counterpoint_is_independent_and_in_the_mode():
    p = planning.compose(parse_prompt("Dark Ambient, 32 bars, D Locrian, melody and two counterpoints, dissonance 2"))
    mel = p.tracks["melody"]
    for r in ("counterpoint1", "counterpoint2"):
        assert cpt.independence(p.tracks[r], mel)["score"] >= .6
        assert all(p.scale_at(n.start).contains(n.pitch) or n.pitch % 12 in p.chord_at(n.start).chord.pcs for n in p.tracks[r])


def test_complementary_sequences_do_not_play_together():
    p = planning.compose(parse_prompt("Berlin School, 32 bars, D Locrian, two sequences, bass"))
    a, b = ({round(n.start * 4) for n in p.tracks[k]} for k in ("sequence1", "sequence2"))
    assert a and b and len(a & b) / len(b) < .5, "mostly in the gaps"


# ------------------------------------------------------------------ timbre, quality
def test_unknown_timbre_is_called_an_assumption():
    assert timbre.resolve("melody", None, "dark_ambient")["source"] == "assumed_genre_profile"


def test_scores_are_named_and_explained():
    p = planning.compose(parse_prompt("Dark Ambient, 48 bars, D Phrygian, melody, counterpoint, last 16 bars modulation to F Locrian"))
    q = quality.evaluate(p)
    assert set(q["scores"]) >= {"Harmony Quality", "Voice Leading", "Counterpoint Quality", "Modulation Smoothness", "Modal Integrity", "Style Match", "Musical Development", "Timbre Compatibility"}
    assert all(0 <= s["score"] <= 100 and (s["score"] >= 70 or s["reasons"]) for s in q["scores"].values())


def test_quality_notices_a_damaged_piece():
    p = planning.compose(parse_prompt("Dark Ambient, 32 bars, D Phrygian, melody"))
    good = quality.evaluate(p)["scores"]["Modal Integrity"]["score"]
    p.tracks["melody"] = [Note(n.pitch + 1, n.start, n.duration, n.velocity) for n in p.tracks["melody"]]
    assert quality.evaluate(p)["scores"]["Modal Integrity"]["score"] < good - 5


def test_three_variants_differ():
    p = planning.compose(parse_prompt("Dark Ambient 32 bars D Phrygian"))
    seqs = [tuple(c["symbol"] for c in v["chords"]) for v in p.variants]
    assert len(seqs) >= 3 and len(set(seqs)) == len(seqs)


def test_reharmonise_leaves_the_other_bars_alone():
    p = planning.compose(parse_prompt("Dark Ambient 32 bars D Phrygian melody"))
    new = planning.reharmonize(p.task, p.chords, 25, 32, "chromatic_mediants", p.tracks["melody"])
    same = lambda cs: [(c.start, c.duration, c.voicing) for c in cs if c.start < 96]
    assert same(p.chords) == same(new) and [c.voicing for c in new if c.start >= 96] != [c.voicing for c in p.chords if c.start >= 96]


# ------------------------------------------------------------------ MIDI exchange
def test_slots_hold_long_chords_as_repeats():
    ch = [TimedChord(parse_chord("Dm"), 0, 8, (50, 57, 62)), TimedChord(parse_chord("Eb"), 8, 4, (51, 58, 63)), TimedChord(parse_chord("Dm"), 12, 4, (50, 57, 62))]
    s = midi_io.to_slots(ch)
    assert (s.beats, len(s.voicings), s.repeated) == (4.0, 4, 1)
    assert [(c.start, c.duration, c.voicing) for c in midi_io.merge_repeats(midi_io.chords_from_notes(s.notes))] == [(c.start, c.duration, c.voicing) for c in ch]


def test_slots_refuse_gaps_and_too_many_notes():
    with pytest.raises(ValueError):
        midi_io.to_slots([TimedChord(parse_chord("Dm"), 0, 4, (50,)), TimedChord(parse_chord("Dm"), 6, 4, (50,))])
    with pytest.raises(ValueError):
        midi_io.to_slots([TimedChord(parse_chord("Dm"), 0, 4, tuple(range(50, 59)))])


def test_midi_round_trip_and_compare(tmp_path):
    ns = [Note(60, 0, 1, 90), Note(63, 1.25, .5, 70), Note(60, 2, 2, 80)]
    f = midi_io.write_midi(tmp_path / "a.mid", {"x": ns}, 72)
    got = midi_io.read_midi(f)[1]
    assert midi_io.compare(ns, got)["exact"]
    assert not midi_io.compare(ns, got[1:])["exact"]
    assert midi_io.compare(ns, got + [Note(70, 0, 1)])["extra"] == 1
    assert midi_io.compare(ns, [Note(n.pitch, n.start, n.duration / 2, n.velocity) for n in got])["changed_length_or_velocity"] == 3


def test_replace_range_keeps_everything_else():
    old = [Note(60 + i, i * 4.0, 4.0) for i in range(8)]
    new = material.replace_range(old, [Note(80, 8, 2), Note(81, 99, 1)], 8, 16)
    r = quality.compare_range(old, new, 8, 16)
    assert r["outside_unchanged"] and [n.pitch for n in new] == [60, 61, 80, 64, 65, 66, 67]

def test_length_tolerance_is_below_half_a_sixteenth():
    want = [Note(60, 0, .5, 80)]
    got = lambda d, s=0.0: midi_io.compare(want, [Note(60, s, d, 80)])["exact"]
    assert got(.41) and not got(.375) and not got(.25) and not got(.5, .05)
    assert [n.duration for n in material.tidy([Note(60, 0, .41, 80)])] == [.5]


def test_a_dependent_line_gets_its_own_rhythm():
    p = planning.compose(parse_prompt("Symphonic Black Metal, 16 bars, melody, counterpoint, D harmonic minor"))
    f = cpt.independence(p.tracks["counterpoint1"], p.tracks["melody"])
    assert f["rhythmic_independence"] >= .25 and f["clashes"] == 0
