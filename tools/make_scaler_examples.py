"""Writes the test pieces of the Scaler engine as MIDI files: python tools/make_scaler_examples.py [A B C D L]"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nocturne.scaler import midi_io, planning, quality  # noqa: E402
from nocturne.scaler.task import ROLE_NAMES, parse_prompt  # noqa: E402
from nocturne.theory.core import Note  # noqa: E402

PIECES = {
    "A": ("dark_ambient_D_phrygian_F_locrian", "Dark Ambient, 64 bars, 60 BPM, D Phrygian: harmony, drone, main melody, two slow counterpoints; last 16 bars smooth modulation to F Locrian"),
    "B": ("dark_berlin_school_D_G_C_locrian", "Dark Berlin School, 128 bars, 80 BPM, D Locrian -> G Locrian -> C Locrian, two complementary sequences, modal bass, independent atmospheric voices"),
    "C": ("dungeon_synth_E_phrygian_B_aeolian", "Dungeon Synth 96 bars 72 BPM, main motif melody, imitative counterpoint, bass, open fifths, E Phrygian to B Aeolian"),
    "D": ("symphonic_black_metal_D_F_harmonic_minor", "Symphonic Black Metal, 64 bars, 160 BPM, two choir voices, melody, counterpoint, bass, D harmonic minor -> F harmonic minor"),
    "L": ("dark_ambient_D_locrian", "Dark Ambient, 64 bars, D Locrian, darkness 9, dissonance 2, four voices, melody and two independent counterpoints"),
}


def main(which) -> int:
    out = ROOT / "examples" / "scaler"
    for k in which or PIECES:
        name, prompt = PIECES[k]
        p = planning.compose(parse_prompt(prompt))
        q = quality.evaluate(p)
        midi_io.write_midi(out / f"{k}_{name}.mid", {ROLE_NAMES.get(r, r): ns for r, ns in p.tracks.items()}, p.task.bpm)
        print(k, q["overall"], {n: s["score"] for n, s in q["scores"].items()}, {r: len(n) for r, n in p.tracks.items()})
    if not which or "D" in which:
        riff = [50, 50, 53, 51, 50, 50, 56, 55]
        midi_io.write_midi(out / "guitar_theme_for_counterpoint.mid", {"Guitar theme": [Note(riff[i % 8], i * 2.0, 2.0, 100) for i in range(32)]}, 160)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))