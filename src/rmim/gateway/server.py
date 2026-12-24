"""MCP Gateway: one server, one namespace. stdio by default; optional Streamable HTTP bound to 127.0.0.1.

Exposed directly: high-level operations (compact context for the LLM). Everything else (~170 ops incl. the
low-level ones) is reachable through `rmim_call`, discoverable with `rmim_search_capabilities` / `rmim_describe`.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import traceback
from typing import Any, Optional

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore

from .. import registry, __version__
from ..config import Config
from ..service_ext import RMIMServiceExt

INSTRUCTIONS = """Optional EZdrummer 3 outside GIE: use ezdrummer_scan, test kit via ezdrummer_midi, confirm actual mapping, then ezdrummer_probe instead of generic palette_probe for rhythm. Include rhythm only when musically requested. Preserve original takes. No default metal workflow.
RMIM — REAPER Music Intelligence MCP. DMPS: use project_create, palette_probe per role, palette_status, then workflow_create_complete_composition and palette_write on a separate saved RPP. composition_generate without probes is sketch-only. Never master in REAPER. External FX: third party VST3 only. No Rea* or JSFX. Cubase internal FX allowed after transfer. Capture via production_capture before EDITABLE_PRODUCTION. In the REAPER -> Cubase route keep Cubase closed pending human transfer verification. Musical work: composition, harmony, counterpoint, arrangement,
timbre-aware writing, sound design with measured audio, and export to Cubase 16 Pro.
Start with project_get_capabilities and memory_context (if a project exists). Every change reports a verification
level; never claim more than it says. Low-level operations: rmim_search_capabilities -> rmim_describe -> rmim_call.
Refining the project OPEN in Cubase (preferred, no REAPER, no files by hand): ask for the path of the .cpr, cubase_live_open, confirm scales and
sections, edit (midi_read_track, midi_write_track, generators), cubase_live_apply shows the plan; only after the user's yes call it with confirm=true.
This is allowed while Cubase is open. Without the bridge: ask the user to export MIDI or DAWproject from Cubase (a .cpr cannot be read), cubase_open_project,
confirm the detected scales/sections, edit (midi_read_track, midi_write_track, generators), show cubase_list_changes, then
cubase_export_changes. Later Cubase edits: cubase_update_project. Never claim that something was changed in Cubase itself.
Standing rules for EVERY project (REAPER -> Cubase), applied automatically by project_push_to_reaper and the Cubase export:
1) REAPER always gets a muted MIDI track "CHORDS to Cubase (muted)" with block chords, no instrument, one item per section;
   if you build a REAPER project by other means, create this track yourself.
2) Cubase Chord Track: Create Chord Events from that track (Include Bass Notes + Tensions), turn Automatic Scales OFF and set
   the scale events explicitly (root + mode per chord span, e.g. Ebmaj7 in D minor -> D Phrygian) from
   02_Harmony/Cubase_Chord_Track_Scales.json.
3) MIDI events are cut at the Arranger Track part boundaries (section starts); Arranger events = sections, in Arranger Chain 1.
Report these in Cubase as manual steps unless they were done and verified.
4) REAPER Arranger analog: parts = coloured regions "A Intro", "B ..." (same names as the Cubase Arranger events), play order
   = SWS Region Playlist "Arranger Chain 1" (verified by save/reload). Manage parts with arranger_edit_reaper
   (duplicate/move/delete/reorder with all content); never edit a user's own project without being asked.
5) Colours: tracks by role (mixer strips follow), items shaded by part, regions by part (arranger_setup_in_reaper,
   reaper_colorize). Use sws_info for SWS action names; never guess command IDs.
DMPS mode /scaler (only when the user asks to work INSIDE Scaler 3). scaler_compose is a direct tool; every other scaler_* operation goes through
rmim_call(name, args), schema via rmim_describe. scaler_connect to the Scaler window that is already open (Cubase may stay
open in this mode only; the closed-Cubase rule of the REAPER route is unchanged). Order: PLAN (scaler_compose, scaler_plan_modulation,
scaler_reharmonize, scaler_generate_counterpoint...) -> PREVIEW (show the variants, let the user choose) -> APPLY with confirm=true only after the
user's yes -> READBACK -> VERIFY (done by the operation). Fill the structured task yourself from the user's words; explicit user values override
genre defaults. Report the returned status literally: PLAN_ONLY, VERIFIED_IN_SCALER, EXPORTED_MIDI_ONLY, MANUAL_ACTION_REQUIRED or FAILED. MIDI in
Cubase or in a file is not a result inside Scaler. While SIE writes, the user must not touch Scaler nor switch windows while tracks are made. Undo: scaler_rollback.
Verified notes say nothing about the sound: new tracks start with 'Felt Piano' at 0 dB, which nobody hears under the chords. Read 'balance' in the answer (measured on Scaler's own audio; scaler_check_balance repeats
it), tell the user in plain words what is masked, and offer scaler_set_sounds with its suggestion.
Scaler's voices on Cubase instruments: one MIDI channel per track (scaler_midi_channels). Let the Main Track itself feed the chord instrument, never a copy, so that every change of its chords is heard; it strikes chords
anew per slot, so give that instrument a slow attack and a long release. Prove routes by arriving notes. Hand-over to Cubase as MIDI: scaler_export_to_cubase (ties the repeated chords, plans Chord Track, scales and Arranger
Track), then scaler_check_in_cubase. Afterwards Monitor off on these tracks and the Chord Track muted, or notes sound twice; say that the parts no longer follow Scaler. Chord and Arranger Track have no interface: look."""

log = logging.getLogger("rmim")


def _wrap(fn):
    """Structured errors instead of stack traces leaking to the client."""
    import functools

    @functools.wraps(fn)
    def inner(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception as e:  # noqa: BLE001
            log.error("tool %s failed: %s\n%s", fn.__name__, e, traceback.format_exc())
            code = getattr(e, "code", type(e).__name__)
            return {"ok": False, "error": {"code": code, "message": str(e)},
                    "may_have_executed": bool(getattr(e, "may_have_executed", False))}
    return inner


def build(cfg: Config | None = None, bridge=None) -> tuple[Any, RMIMServiceExt]:
    svc = RMIMServiceExt(cfg, bridge)
    reg = registry.collect(svc)
    server = _Server(name="rmim", instructions=INSTRUCTIONS)
    protocol = getattr(server, "_mcp_server", None)
    if hasattr(protocol, "version"):
        protocol.version = __version__
    for name, spec in reg.items():
        if spec.high_level:
            server.add_tool(_wrap(spec.func), name=name, description=f"[{spec.category}] {spec.summary}"
                            + (" (needs REAPER)" if spec.needs_reaper else ""))

    def rmim_search_capabilities(query: str = "", category: Optional[str] = None, limit: int = 40) -> list[dict]:
        """Search all RMIM operations (high- and low-level) by keywords/category."""
        return registry.search(query, category, limit)

    def rmim_describe(name: str) -> dict:
        """Full JSON schema and flags of one operation."""
        return registry.REGISTRY[name].describe()

    def rmim_call(name: str, args: Optional[dict] = None) -> Any:
        """Call any registered RMIM operation by name with JSON arguments (validated against its schema)."""
        return registry.call(name, args or {})

    for f in (rmim_search_capabilities, rmim_describe, rmim_call):
        server.add_tool(_wrap(f), name=f.__name__, description=f.__doc__)

    @server.resource("rmim://capabilities")
    def res_caps() -> str:
        return json.dumps(svc.project_get_capabilities(), default=str)

    @server.resource("rmim://styles")
    def res_styles() -> str:
        from ..compose.styles import list_styles
        return json.dumps(list_styles())

    @server.resource("rmim://modes")
    def res_modes() -> str:
        from ..theory.core import MODES
        return json.dumps({k: list(v) for k, v in MODES.items()})

    @server.resource("rmim://project/current")
    def res_project() -> str:
        return svc.project.to_json() if svc.project else json.dumps({"project": None})

    @server.resource("rmim://project/current/memory")
    def res_memory() -> str:
        return json.dumps(svc.memory.context_summary(svc.project.id) if svc.project else {}, default=str)

    @server.resource("rmim://operations")
    def res_ops() -> str:
        return json.dumps(registry.search("", None, 1000))

    @server.prompt(name="compose_from_melody")
    def p_melody(style: str = "dark_ambient") -> str:
        return (f"I will give you a melody. Use harmony_detect_scale (keep the ambiguity), offer 3 harmonisations with "
                f"harmony_harmonize_melody in style {style}, explain each in musical terms, then build the piece with "
                "workflow_compose_from_melody, push it to REAPER and report the verification level.")

    @server.prompt(name="design_instrument")
    def p_design(role: str = "pad", kind: str = "dark spectral pad") -> str:
        return (f"Design a {kind} for the role '{role}'. First plugin_scan for suitable installed instruments, then "
                "workflow_design_instrument (PRESET_FIRST if .vstpreset candidates exist, else CUSTOM_SYNTHESIS). "
                "Judge only by the measured TimbreProfile; report unreachable parameters honestly.")

    @server.prompt(name="timbre_aware_counterpoint")
    def p_cp(block: str = "Theme") -> str:
        return (f"For block {block}: make sure TimbreProfiles exist for lead and counter roles (sound_design_analyze_timbre), "
                "then workflow_generate_timbre_aware_counterpoint; explain how attack/release/spectral overlap shaped the line.")

    @server.prompt(name="export_to_cubase")
    def p_export() -> str:
        return ("Export the current project with workflow_export_to_cubase (FULL_HYBRID). Report what transfers fully, "
                "partially, needs manual steps, and what is not verified; give the user the README path and "
                "13_Cubase_Import/Cubase_Steps.md (Chord Track from the muted chords track, explicit scales, Arranger parts, MIDI splits).")

    @server.prompt(name="scaler")
    def p_scaler(request: str = "") -> str:
        return ("DMPS mode /scaler: work inside the Scaler 3 window that is already open. scaler_compose is a direct tool, the other scaler_* operations are called with rmim_call. 1) scaler_connect(mode='SCALER_FIRST'); if it fails, say what the "
                "user has to open and continue with plans only. 2) scaler_get_state and scaler_analyze when existing material matters. 3) Make a plan and show at "
                "least three variants with their reasons. 4) Ask which one to write and where (Main Track, Sketch lanes, new User Tracks). 5) Apply with confirm=true "
                "and report the status exactly as returned. Never replace existing chords unless the user agreed; every change can be undone with scaler_rollback."
                + (f" The user's request: {request}" if request else ""))

    @server.prompt(name="new_dark_piece")
    def p_new(style: str = "dark_ambient", mood: str = "ritual, cavernous") -> str:
        return (f"Compose an original {style} piece, mood: {mood}. Plan sections and an intensity curve first, ask for "
                "approval of the plan, then workflow_create_complete_composition. Never imitate specific existing works.")

    return server, svc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="rmim-server")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    ap.add_argument("--config", default=None)
    ap.add_argument("--list-tools", action="store_true")
    a = ap.parse_args(argv)
    cfg = Config.load(a.config)
    logging.basicConfig(filename=str(cfg.ws / "logs" / "rmim_server.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    server, svc = build(cfg)
    if a.list_tools:
        hl = [s for s in registry.REGISTRY.values() if s.high_level]
        print(json.dumps({"direct_tools": [s.name for s in hl] + ["rmim_search_capabilities", "rmim_describe", "rmim_call"],
                          "total_operations": len(registry.REGISTRY)}, indent=1))
        return 0
    if a.transport == "http":
        if not cfg.http_enabled:
            print("HTTP transport disabled in config (http_enabled=false). Refusing to open a network listener.", file=sys.stderr)
            return 2
        if cfg.http_host not in ("127.0.0.1", "localhost", "::1"):
            print("Refusing: http_host must be loopback.", file=sys.stderr)
            return 2
        try:
            server.settings.host, server.settings.port = cfg.http_host, cfg.http_port  # SDK 1.x
        except AttributeError:
            pass
        server.run("streamable-http")
    else:
        server.run("stdio")
    return 0


if __name__ == "__main__":
    sys.exit(main())
