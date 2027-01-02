"""MCP Gateway: one server, one namespace. stdio by default; optional Streamable HTTP bound to 127.0.0.1.

Exposed directly: high-level operations (compact context for the LLM). Everything else (incl. the
low-level ones) is reachable through `nocturne_call`, discoverable with `nocturne_search_capabilities` / `nocturne_describe`.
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
from ..service_ext import NocturneServiceExt

INSTRUCTIONS = """Nocturne: composition, harmony, counterpoint, arrangement, guitar parts, sound and mix for Cubase 16 Pro. Cubase is the only host.
Start with project_get_capabilities and memory_context (if a project exists). Every change reports a verification level or status; never claim more than it says. Most operations are not direct tools:
nocturne_search_capabilities -> nocturne_describe -> nocturne_call.
«микшируем», «сводим», «сведи», 'mix it' = the whole mixing pass, always in this order: phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics. Start with workflow_mix_project (without folder: the process), follow its `process` to the end: treat, export again,
workflow_mix_project(new, before=old) as proof. The word is the user's yes for inserts, EQ and faders of the tracks, after a copy of the project was saved; ask first for notes, automation, main bus and for plug-ins the user has set.
Working on the project OPEN in Cubase (preferred): ask for the path of the .cpr, cubase_live_open, confirm scales and sections, edit (midi_read_track, midi_write_track, generators), cubase_live_apply shows the plan;
only after the user's yes call it with confirm=true. Without the bridge: the user exports MIDI or DAWproject from Cubase (a .cpr cannot be read), cubase_open_project, edit, cubase_list_changes, cubase_export_changes;
later Cubase edits: cubase_update_project. A new project: compose, then cubase_export_project. The user saves the .cpr. Never claim that something changed in Cubase unless the operation proved it.
Rules for every project, applied by the export: 1) a MIDI track "CHORDS to Cubase (muted)" with block chords, one part per section. 2) Chord Track: Create Chord Events from that track (Include Bass Notes and Tensions),
Automatic Scales OFF, scale events set explicitly (root + mode per chord span) from 02_Harmony/Cubase_Chord_Track_Scales.json. 3) MIDI parts are cut at the section starts; Arranger events = sections, in Arranger Chain 1.
Listening and checks in the open project: cubase_play(section or bars), cubase_check_sounding (tracks that stay silent), cubase_check_before_export (forgotten solo, mutes), cubase_set_switches, cubase_find_commands -> cubase_send_command.
Chord and Arranger Track have no interface: report them as manual steps unless they were done and looked at.
Plug-ins and mixer in the open project: plugin_slots, plugin_scan, plugin_get_parameters read; plugin_load, plugin_set_parameters, plugin_restore_state and mixing_apply need confirm=true after the user's yes and read back.
Prefer third-party plug-ins if the user does. Acustica Audio shows its parameters only after its window was opened once, and titles can be shifted: trust the read-back. The bridge does not write automation: automation_create plans it,
automation_steps gives the points to draw. Many points, or patterns without mouse work: the user (or screen control) exports the tracks as a track archive -> cubase_archive_read (all curves, leftover points) -> cubase_archive_write into a copy ->
import by hand, only the changed tracks -> new export -> cubase_archive_compare. Save the project before every import.
Sound is judged on audio that the user exports from Cubase, never on names or parameters: sound_test_midi -> export -> sound_test_measure -> sound_design_evaluate; mixing_check_stems (tracks cancelling in the lows, stereo,
squashed dynamics, clicks), mixing_check_overload, mixing_check_movement (does a pad really move), verify_tracks_audible. A composition for measured sounds: palette_status, then workflow_create_complete_composition; composition_generate alone is a sketch.
The user wants music that does not repeat: composition_explore gives several unlike drafts with MIDI to listen to, composition_choose takes one. Leave seed out, leave out what the user did not ask for, and do not fall back on the same key, form or progression as last time.
After listening keep the verdict: composition_rate, in the words of the user.
A new piece or album in the sound of finished ones: sound_profile_list -> sound_profile_get(profile, subprofile) gives target and rules; mix against it with workflow_mix_project(sound_profile='profile/sub-profile'); a finished piece goes in with sound_profile_add_piece.
Harmony must not repeat older pieces: harmony_learn takes in old songs once (MIDI, DAWproject, another memory.sqlite), harmony_check_repetition says which older piece has the same chain of chords. Check chords that you write
yourself too, before they go into the project.
Which sound for a part: preset_search over all plug-ins (preset_index first, once and after new presets). Measured hits come first; the others are only guesses by name. Offer a few with reasons, the user loads and hears them, then
preset_rate keeps the verdict and preset_use the track it sounds on. Every time a sound was loaded or changed: preset_use; preset_usage shows what sounds where and what several projects share. Give plugin and preset to sound_test_measure, so that the catalogue learns. Never invent the name of a preset.
Overload heard although no level is near 0 dB: the distortion sits inside an instrument (drive, saturation, multiband compressor, grain layers) or before its first insert. mixing_check_overload(before=an earlier export) ranks the tracks and proves the
repair; export the layers of a suspect one by one. Layers clean but their group (Instrument Stack, bus) dirty: mixing_check_drive(group, inputs) finds the section where rising automation drives its saturator; less level before it, the same back behind it.
'A note breaks off': sound_check_phrase_ends names every torn-off end; one alone is often a jump of the volume curve (jumps in cubase_archive_read), many need a longer release or a ducked echo. Say what was measured, never that it sounds clean: the user hears it.
Melodies for MPE instruments: mpe_melody (legato = one held note per phrase, the pitch glides by bend) -> import by hand -> mpe_check -> export -> sound_check_attacks, sound_check_resonance. 'Attack too sharp' or 'more legato': measure first. A dip before
every note means that each note starts the voice anew, and a longer attack does not cure it.
One melody for two instruments that answer each other: melody_dialogue (turns, legato, crossfades) -> show who sings what -> sound_check_entries on the export. 'Enters too sharply': slower attack AND an earlier start, or the joint gets a hole.
An ending that speeds up and fades: sequence_fade_out -> cubase_pattern_plan -> mixing_check_levels(expect='fade_out').
A last part that gets faster and more threatening: finale_accelerate (chords, false calm, one bar of breath) -> show the stages -> cubase_tempo_track -> patterns and archive -> export -> mixing_check_levels(expect='rise', phrase=8, tempo=...).
'Not steadily but in steps', faster and then a while on that tempo: tempo_in_steps(bars where something begins, hold_s) -> show the times -> cubase_tempo_track; finale_accelerate takes hold_s too. An export made before a change of tempo: before_tempo in mixing_compare_exports.
Frightening = contrast: minor chords, short minor-second neighbours, a sudden calm, near silence before the last attack; not more level. When the tempo changes pass tempo=[{bar, bpm}] to every mixing check.
After every change of effects or balance export the same bars again and call mixing_compare_exports: compression makes a sound heavier but can lift quiet bars and flatten the user's rises and fades.
Drums only when wanted: ezdrummer_midi (test) -> export -> ezdrummer_probe with the confirmed kit; no default metal workflow.
Guitar: gie_capabilities -> gie_studio_maps or gie_test_articulations + export + gie_measure_articulations -> gie_generate (bpm of the project) -> gie_to_project (key switches OR Expression Map, never both on a track) ->
cubase_live_apply. Sound: guitar_tone_plan (inserts), guitar_process_audio (a dry DI file), guitar_render (a sketch without a guitar library). Keep the user's own takes.
One-voice parts for Cubase (sequence, bass, arpeggio) belong into its Melodic Pattern Sequencer when the user works with patterns: cubase_pattern_plan (or cubase_pattern_bass, a bass that does not rub against the voices there), via
nocturne_call -> show the plan -> make the patterns in the Pattern Editor by hand or screen control in the order of Pattern_Steps.md: number of steps, resolution, ROOT AND SCALE WHILE THE PATTERN IS EMPTY (a root chosen later
transposes the notes), then the notes with cubase_pattern_enter (long ones included), gates, name, placing -> cubase_pattern_check. Report VERIFIED_IN_CUBASE only from that check.
It proves notes, not sound: before praising a part, export the audio of its track and call cubase_pattern_sound (bass presets often play one or two octaves below the written notes, or only rumble)."""

# added only when the operations are switched on (scaler_enabled)
SCALER_INSTRUCTIONS = """Mode /scaler (only when the user asks to work INSIDE Scaler 3). scaler_compose is a direct tool; every other scaler_* operation goes through
nocturne_call(name, args), schema via nocturne_describe. scaler_connect to the Scaler window that is already open. Order: PLAN (scaler_compose, scaler_plan_modulation,
scaler_reharmonize, scaler_generate_counterpoint...) -> PREVIEW (show the variants, let the user choose) -> APPLY with confirm=true only after the
user's yes -> READBACK -> VERIFY (done by the operation). Fill the structured task yourself from the user's words; explicit user values override
genre defaults. Report the returned status literally: PLAN_ONLY, VERIFIED_IN_SCALER, EXPORTED_MIDI_ONLY, MANUAL_ACTION_REQUIRED or FAILED. MIDI in
Cubase or in a file is not a result inside Scaler. While SIE writes, the user must not touch Scaler nor switch windows while tracks are made. Undo: scaler_rollback.
Verified notes say nothing about the sound: new tracks start with 'Felt Piano' at 0 dB, which nobody hears under the chords. Read 'balance' in the answer (measured on Scaler's own audio; scaler_check_balance repeats
it), tell the user in plain words what is masked, and offer scaler_set_sounds with its suggestion.
Scaler's voices on Cubase instruments: one MIDI channel per track (scaler_midi_channels). Let the Main Track itself feed the chord instrument, never a copy, so that every change of its chords is heard; it strikes chords
anew per slot, so give that instrument a slow attack and a long release. Prove routes by arriving notes. Hand-over to Cubase as MIDI: scaler_export_to_cubase (ties the repeated chords, plans Chord Track, scales and Arranger
Track), then scaler_check_in_cubase. Afterwards Monitor off on these tracks and the Chord Track muted, or notes sound twice; say that the parts no longer follow Scaler. Chord and Arranger Track have no interface: look."""


def instructions(scaler: bool = False) -> str:
    return INSTRUCTIONS + ("\n" + SCALER_INSTRUCTIONS if scaler else "")

log = logging.getLogger("nocturne")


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


def build(cfg: Config | None = None) -> tuple[Any, NocturneServiceExt]:
    svc = NocturneServiceExt(cfg)
    reg = registry.collect(svc)
    server = _Server(name="nocturne", instructions=instructions(svc.cfg.scaler_enabled))
    protocol = getattr(server, "_mcp_server", None)
    if hasattr(protocol, "version"):
        protocol.version = __version__
    for name, spec in reg.items():
        if spec.high_level:
            server.add_tool(_wrap(spec.func), name=name, description=f"[{spec.category}] {spec.summary}"
                            + (" (needs Cubase open)" if spec.needs_cubase else ""))

    def nocturne_search_capabilities(query: str = "", category: Optional[str] = None, limit: int = 40) -> list[dict]:
        """Search all Nocturne operations (high- and low-level) by keywords/category."""
        return registry.search(query, category, limit)

    def nocturne_describe(name: str) -> dict:
        """Full JSON schema and flags of one operation."""
        return registry.get(name).describe()

    def nocturne_call(name: str, args: Optional[dict] = None) -> Any:
        """Call any registered Nocturne operation by name with JSON arguments (validated against its schema)."""
        return registry.call(name, args or {})

    for f in (nocturne_search_capabilities, nocturne_describe, nocturne_call):
        server.add_tool(_wrap(f), name=f.__name__, description=f.__doc__)

    @server.resource("nocturne://capabilities")
    def res_caps() -> str:
        return json.dumps(svc.project_get_capabilities(), default=str)

    @server.resource("nocturne://styles")
    def res_styles() -> str:
        from ..compose.styles import list_styles
        return json.dumps(list_styles())

    @server.resource("nocturne://modes")
    def res_modes() -> str:
        from ..theory.core import MODES
        return json.dumps({k: list(v) for k, v in MODES.items()})

    @server.resource("nocturne://project/current")
    def res_project() -> str:
        return svc.project.to_json() if svc.project else json.dumps({"project": None})

    @server.resource("nocturne://project/current/memory")
    def res_memory() -> str:
        return json.dumps(svc.memory.context_summary(svc.project.id) if svc.project else {}, default=str)

    @server.resource("nocturne://operations")
    def res_ops() -> str:
        return json.dumps(registry.search("", None, 1000))

    @server.prompt(name="compose_from_melody")
    def p_melody(style: str = "dark_ambient") -> str:
        return (f"I will give you a melody. Use harmony_detect_scale (keep the ambiguity), offer 3 harmonisations with "
                f"harmony_harmonize_melody in style {style}, explain each in musical terms, then build the piece with "
                "workflow_compose_from_melody and offer cubase_export_project for a new Cubase project. Report the verification level.")

    @server.prompt(name="design_instrument")
    def p_design(role: str = "pad", kind: str = "dark spectral pad") -> str:
        return (f"Design a {kind} for the role '{role}'. First plugin_scan for suitable installed instruments, then "
                "sound_design_create_plan. The user loads it (or plugin_load) and tries two or three sounds: sound_test_midi, export, sound_test_measure(choose=false) for each, "
                "then sound_design_evaluate ranks them and proposes parameter moves. Judge only by measured profiles; report unreachable parameters honestly.")

    @server.prompt(name="timbre_aware_counterpoint")
    def p_cp(block: str = "Theme") -> str:
        return (f"For block {block}: make sure TimbreProfiles exist for lead and counter roles (sound_test_midi, sound_test_measure), "
                "then workflow_generate_timbre_aware_counterpoint; explain how attack/release/spectral overlap shaped the line.")

    @server.prompt(name="export_to_cubase")
    def p_export() -> str:
        return ("Export the current project with workflow_export_to_cubase. Report what transfers fully, "
                "partially, needs manual steps, and what is not verified; give the user the README path and "
                "13_Cubase_Import/Cubase_Steps.md (Chord Track from the muted chords track, explicit scales, Arranger parts, MIDI splits).")

    @server.prompt(name="guitar_part")
    def p_guitar(genre: str = "melodic-death", library: str = "hydra") -> str:
        return (f"Write a {genre} guitar part for the project open in Cubase, library: {library}. Ask for tuning, tempo and sections. Prove the key switches first (gie_test_articulations, export, gie_measure_articulations), then "
                "gie_generate as a preview, show bars and tracks, gie_to_project, cubase_live_apply after a yes. For the sound: guitar_tone_plan(search=true).")

    @server.prompt(name="mix")
    def p_mix(folder: str = "") -> str:
        from ..audio.mixdown import PROCESS
        return ("Mix the piece that is open in Cubase: phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics, in this order. Tool: workflow_mix_project.\n" + "\n".join(PROCESS)
                + (f"\nThe export is already here: {folder}" if folder else ""))

    def p_scaler(request: str = "") -> str:
        return ("Mode /scaler: work inside the Scaler 3 window that is already open. scaler_compose is a direct tool, the other scaler_* operations are called with nocturne_call. 1) scaler_connect(mode='SCALER_FIRST'); if it fails, say what the "
                "user has to open and continue with plans only. 2) scaler_get_state and scaler_analyze when existing material matters. 3) Make a plan and show at "
                "least three variants with their reasons. 4) Ask which one to write and where (Main Track, Sketch lanes, new User Tracks). 5) Apply with confirm=true "
                "and report the status exactly as returned. Never replace existing chords unless the user agreed; every change can be undone with scaler_rollback."
                + (f" The user's request: {request}" if request else ""))

    if svc.cfg.scaler_enabled:
        server.prompt(name="scaler")(p_scaler)

    @server.prompt(name="new_dark_piece")
    def p_new(style: str = "dark_ambient", mood: str = "ritual, cavernous") -> str:
        return (f"Compose an original {style} piece, mood: {mood}. Plan sections and an intensity curve first, ask for "
                "approval of the plan, then composition_generate as a sketch, or workflow_create_complete_composition when the sounds were measured. Never imitate specific existing works.")

    return server, svc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="nocturne-server")
    ap.add_argument("--version", action="version", version=__version__)
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    ap.add_argument("--config", default=None)
    ap.add_argument("--list-tools", action="store_true")
    a = ap.parse_args(argv)
    cfg = Config.load(a.config)
    logging.basicConfig(filename=str(cfg.ws / "logs" / "nocturne_server.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    server, svc = build(cfg)
    if a.list_tools:
        hl = [s for s in registry.REGISTRY.values() if s.high_level]
        print(json.dumps({"direct_tools": [s.name for s in hl] + ["nocturne_search_capabilities", "nocturne_describe", "nocturne_call"],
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
