"""scaler_doctor: is everything there that SIE needs? Reads only.  python -m nocturne.scaler.doctor [--calibrate]"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .adapter import H, MidiPlayer, NotAvailable, ScalerAdapter, ScalerError

VST3 = Path(r"C:\Program Files\Common Files\VST3")


def run(cfg, session=None, calibrate: bool = False) -> dict:
    checks: list[dict] = []

    def add(name: str, ok: bool | None, detail: str, fix: str = ""):
        checks.append({"check": name, "result": "OK" if ok else "WARNING" if ok is None else "FAILED", "detail": detail, **({"fix": fix} if fix and not ok else {})})
    add("Windows", os.name == "nt", sys.platform)
    found = [p for d in (VST3, VST3 / "Scaler Music") if d.is_dir() for p in d.glob("Scaler*3*.vst3")]
    add("Scaler 3 VST3", bool(found), ", ".join(str(p) for p in found) or "not found in the common VST3 folder", "install Scaler 3.4 or later")
    ws = Path(cfg.workspace) / "scaler"
    here = next((p for p in (ws, *ws.parents) if p.exists()), None)
    add("workspace", bool(here and os.access(here, os.W_OK)), f"{ws}" + ("" if ws.exists() else " (will be created on first use)"), "set 'workspace' in config/nocturne.json to a folder you can write to")
    from ..cubase_live import DEFAULT_PYTHON
    py = cfg.cubase_bridge_python or os.environ.get("NOCTURNE_CUBASE_BRIDGE_PYTHON") or DEFAULT_PYTHON
    port = session.port if session else "MusicAI Keys"
    try:
        ports = MidiPlayer(py).ports()
        hit = [p for p in ports["outputs"] if p.rsplit(" ", 1)[0] == port]
        add("MIDI player", True, str(py))
        add(f"MIDI port '{port}'", bool(hit), ", ".join(ports["outputs"]), "start loopMIDI and create the port, or connect with another midi_port")
    except (ScalerError, OSError, ValueError) as e:
        add("MIDI player", False, str(e), "set cubase_bridge_python in config/nocturne.json to a Python with mido and python-rtmidi")
    a = session.adapter if session else ScalerAdapter()
    own = session is None
    calibration = None
    try:
        got = a.instances()
        inst = got["instances"]
        add("UI Automation", True, "worker answers")
        hosts = sorted({h["process"] for h in got["hosts"]})
        add("open Scaler window", None if not inst else True, "; ".join(f"{i['process']} pid {i['pid']} hwnd {i['hwnd']}" for i in inst) or f"none (running: {', '.join(hosts) or 'neither Cubase nor Scaler'})",
            "open the Scaler plug-in window in Cubase, or the standalone Scaler 3")
        for b in got.get("blocked", []):
            add("Scaler window without controls", None, f"'{b['title']}' (pid {b['pid']})", "answer the question shown in Scaler")
        if len(inst) > 1:
            add("one instance", None, f"{len(inst)} are open", "pass hwnd to scaler_connect")
        elif len(inst) == 1:
            if own:
                a.attach()
            els = a.elements()
            st = a.state()
            add("interface", True, f"page {st['page']}, scale {st['ui_scale']}, tempo {st['tempo']}")
            if calibrate:
                calibration = {"ui_scale": st["ui_scale"], "page": st["page"], "anchors": {k: (a.pick(els, help=v) or [{}])[0].get("rect") for k, v in H.items()}}
                f = ws / "calibration.json"
                ws.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(calibration, indent=2), encoding="utf-8")
                need = ["export", "favourite", "tempo", "play", "rewind"]
                miss = [k for k in need if not calibration["anchors"][k]]
                add("calibration", not miss, f"written to {f}" if not miss else f"missing anchors: {miss}", "this Scaler version names its controls differently; automatic work is not possible")
            if inst[0]["process"].lower().startswith("cubase"):
                add("writing in Cubase", None, "not proved on this computer until the first verified operation", "try it first on a copy of a project")
    except NotAvailable as e:
        add("open Scaler window", None, str(e))
    except ScalerError as e:
        add("UI Automation", False, str(e))
    finally:
        if own:
            a.detach()
    bad = [c for c in checks if c["result"] == "FAILED"]
    return {"ok": not bad, "ready_to_write": not bad and all(c["result"] == "OK" for c in checks if c["check"] in ("open Scaler window", "interface")) and any(c["check"] == "interface" for c in checks), "checks": checks,
            **({"calibration": calibration} if calibration else {})}


def main(argv=None) -> int:
    from ..config import Config
    argv = sys.argv[1:] if argv is None else argv
    r = run(Config.load(), calibrate="--calibrate" in argv)
    if "--json" in argv:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        for c in r["checks"]:
            print(f"[{c['result']:7}] {c['check']}: {c['detail']}" + (f"\n          -> {c['fix']}" if c.get("fix") else ""))
        print("Ready to write into Scaler." if r["ready_to_write"] else "Planning works; writing needs the points above.")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
