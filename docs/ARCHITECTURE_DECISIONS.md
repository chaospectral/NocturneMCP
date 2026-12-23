# ARCHITECTURE_DECISIONS (ADR log)

**ADR-1 Single REAPER bridge = reaper-daemon file protocol v3.** Installed, MIT, main-thread Lua, undo blocks, risk
gates, GUIDs, no network port. RMIM does not modify it (third-party project left untouched) and does not start a second
bridge. Consequence: RMIM needs `allow_script_execution` (for `rmim_ops.lua`) and `allow_audio_writes` (renders).

**ADR-2 REAPER-side logic lives in `lua/rmim_ops.lua`, executed via `run_script` with `path` + `args`.** One RMIM
operation = one REAPER undo point. Whole arrangements are pushed in one call (`push_arrangement`) to minimise round trips.
Identities: tracks carry `P_EXT:rmim_id`, items `P_EXT:rmim_clip`; GUIDs are bound back into the IR.

**ADR-3 DAW-independent IR (Pydantic).** Beats are the primary time base; seconds come from the TempoMap (incl. linear
ramps). Every object has a stable id. Clips record `source` (generated/recorded/imported/user) and `locked`; generators
never overwrite locked/user material.

**ADR-4 Theory engine is local and deterministic** (no LLM required). Seeds are stored. The MCP client plans; RMIM computes.

**ADR-5 Search, not dice.** Harmonisation and counterpoint are beam searches over scored candidates; melody generation is
motif-and-phrase-plan based. Several distinct variants are returned with scores and reasons.

**ADR-6 Timbre awareness through measured TimbreProfiles.** Profiles come only from real renders (test MIDI -> REAPER
render -> DSP). Generators consume constraints (min note length from attack, overlap from release, spectral overlap ->
register separation / density).

**ADR-7 Compact MCP surface.** 56 direct tools (high-level + discovery) and `rmim_call` for all 156 operations. MCP SDK 1.x
(FastMCP) and 2.x (MCPServer) are both supported. stdio by default; HTTP only if enabled and bound to loopback.

**ADR-8 Cubase: hybrid, honest export.** No fake .cpr. SMF type 1 + maps + DAWproject (XSD-validated) + stems + presets +
import assistant. Each item is classified (full / partial / auto / manual / unsupported / not verified).

**ADR-9 Compensation-based transactions.** REAPER has no multi-command atomicity; RMIM records compensating actions and
snapshots `.rpp` copies, and reports irreversible steps.

**ADR-10 (withdrawn in 0.4: RMIM uses third-party VST3 only; mapping is done offline) Live scale mapping in a JSFX on the track input FX** (no device grabbing, no conflicting MIDI drivers). The
Python `ScaleMapper` is the reference implementation; both produce identical output (verified in REAPER).

**ADR-11 Steinberg/Arturia presets:** REAPER reports 0 programs for Padshop; VST3 presets are therefore discovered as
`.vstpreset` files and loaded by path (`TrackFX_SetPreset` accepts VST3 preset paths). REAPER state chunks are never
presented as VST3 presets.

**ADR-12 MIDI channel 1 for melodic tracks.** One track drives one instrument, and multitimbral instruments load the first patch on
channel 1. `midi/channels.py` decides the channel for REAPER, SMF, DAWproject and verification alike; drums keep their channel.

**ADR-13 A repeated push updates in place.** RMIM owns only the items it wrote (`P_EXT:rmim_clip`), recognises edits by a fingerprint
(`P_EXT:rmim_fp`) and never overwrites them silently. The undo data is returned by the push itself.
