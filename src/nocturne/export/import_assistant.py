#!/usr/bin/env python3
"""Nocturne Cubase Import Assistant (standalone; Python 3.10+, standard library only).

Usage:  python import_assistant.py <export_root> [--vst3-dirs DIR ...] [--library-roots DIR ...]

What it does (documented, file-based checks only):
  1. reads project_manifest.json
  2. verifies every exported file against its SHA-256
  3. checks that each required plugin exists in the VST3/VST2 folders
  4. checks required sample libraries when paths are listed
  5. prints a personalised, ordered restore checklist for Cubase Pro 16 and writes 14_Reports/Import_Assistant_Report.md

What it does NOT do: it does not drive Cubase's GUI. Steinberg documents no file/script API that creates a
.cpr from outside, and no GUI-automation path has been verified on this machine; claiming a fully automatic
import would be false. The checklist names the exact files and menu items instead.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

DEFAULT_VST3 = [r"C:\Program Files\Common Files\VST3"]
DEFAULT_VST2 = [r"C:\Program Files\Steinberg\VstPlugins", r"C:\Program Files\VSTPlugins", r"C:\Program Files\Common Files\Steinberg\VST2"]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def plugin_index(dirs: list[str]) -> dict[str, str]:
    idx = {}
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for dp, dn, fn in os.walk(d):
            for x in dn + fn:
                if x.lower().endswith((".vst3", ".dll")):
                    idx[x.lower().rsplit(".", 1)[0]] = os.path.join(dp, x)
    return idx


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--vst3-dirs", nargs="*", default=DEFAULT_VST3)
    ap.add_argument("--vst2-dirs", nargs="*", default=DEFAULT_VST2)
    ap.add_argument("--library-roots", nargs="*", default=[])
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    man = json.loads((root / "project_manifest.json").read_text(encoding="utf-8"))
    lines = [f"# Import Assistant — {man['project_title']} ({man['mode']})", ""]
    bad, ok = [], 0
    for f in man["files"]:
        p = root / f["path"]
        if not p.exists():
            bad.append(f"missing: {f['path']}")
        elif sha256(p) != f["sha256"]:
            bad.append(f"checksum mismatch: {f['path']}")
        else:
            ok += 1
    lines += ["## 1. Integrity", f"- {ok}/{len(man['files'])} files verified"] + [f"- ✘ {b}" for b in bad] + [""]
    deps = json.loads((root / "13_Cubase_Import" / "Dependencies.json").read_text(encoding="utf-8")).get("plugins", [])
    idx = plugin_index(a.vst3_dirs + a.vst2_dirs)
    lines += ["## 2. Plugins"]
    missing = []
    for d in deps:
        key = (d.get("plugin") or "").lower()
        key = key.split(":", 1)[-1].strip()
        key = key.split(" (")[0]
        hit = next((v for k, v in idx.items() if key and (key == k or key in k)), None)
        lines.append(f"- {'✔' if hit else '✘'} {d['track']}: {d['plugin']}" + (f" → {hit}" if hit else " — NOT FOUND"))
        if not hit:
            missing.append(d)
        for lib in d.get("required_libraries") or []:
            found = any(Path(r, lib).exists() for r in a.library_roots) or Path(lib).exists()
            lines.append(f"    - library {lib}: {'found' if found else 'not found'}")
    lines.append("")
    tm = json.loads((root / "13_Cubase_Import" / "Track_Mapping.json").read_text(encoding="utf-8"))["tracks"]
    lines += ["## 3. Restore checklist (Cubase Pro 16)",
              "1. New empty project; Project Setup: sample rate 48 kHz (or as stems), tempo track on.",
              f"2. File › Import › MIDI File… → `01_MIDI/Full_Project.mid` (tempo {man['tempo_map']['points'][0]['bpm']} BPM, markers included).",
              "   or File › Import › DAWproject… → `13_Cubase_Import/*.dawproject` (unverified on your system: compare once).",
              "3. Track order / names / roles:"]
    for t in tm:
        lines.append(f"   - {t['order']:02d} **{t['name']}** ({t['role']}) ← `{t['midi_file']}`" + (f" — instrument: {t['instrument']}" if t["instrument"] else ""))
    lines += ["4. Chord Track: Harmony_Guide.mid → *Project › Chord Track › Create Chord Symbols*.",
              "5. Arranger Track: events per `03_Arrangement/Sections.json` (start/end bars listed).",
              "6. Instruments: load presets from `04_VST_Presets/*/` (.vstpreset when present).",
              "7. Audio: one of wet stems OR dry+group+FX returns (avoid double effects). All stems start at bar 1.",
              "8. Automation: `05_Automation/Envelopes.csv` (bars + seconds + normalized values).", ""]
    if missing:
        lines += ["## 4. Missing plugins → use audio renders / MIDI only for:"] + [f"- {m['track']}: {m['plugin']}" for m in missing]
    out = root / "14_Reports" / "Import_Assistant_Report.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
