# REAPER Arranger analog (RMIM 0.3.0)

REAPER has no Arranger Track. RMIM builds the same workflow from native regions and the SWS Region Playlist.

| Cubase | REAPER (RMIM) |
|---|---|
| Arranger event "A Intro" | Region "A Intro" (coloured), listed in project ext state `RMIM_ARR/parts` |
| Arranger Chain 1 | SWS Region Playlist "Arranger Chain 1" (repeats = loop count) |
| Flatten Chain | SWS Region Playlist: *Crop project to playlist* (menu of the Region Playlist window) |
| Move / duplicate / remove an event with content | `arranger_edit_reaper` (all tracks, envelopes, markers) |

## Operations
- `arranger_setup_in_reaper(parts=None, chain=None)`: parts from the composition blocks (or given), chain = all parts
  once by default; also colours tracks, items and mixer strips; writes the SWS playlist when the project is saved.
  `project_push_to_reaper` calls it automatically.
- `arranger_edit_reaper(edit, part, to, order)`: `duplicate` (copy to `to` or the end), `move`, `delete`
  (closes the gap), `reorder` (e.g. `["A","C","B","D"]`). One RMIM transaction with a project snapshot; also one
  REAPER undo point. Only with one tempo/meter at project start; automation items inside a part are refused.
- `arranger_set_chain_reaper(chain=[{part:1,count:1},{part:3,count:2}])`, `arranger_write_sws_playlist()`.
- `reaper_colorize()`, `sws_info()`, `sws_region_playlist_action(name)` (exact action names from `sws_info`).

## SWS Region Playlist format
Checked on a project saved by SWS 2.14.0.7: the playlist lives inside the project's `<EXTENSIONS>` block as
`<S&M_RGN_PLAYLIST "name" 1` (1 = playlist being edited), one line `id count` per entry, `>`; the id is the region
number with bit 30 set (`0x40000000 | number`, e.g. region 1 = 1073741825). A chunk at the top level of the .rpp is
not read by SWS (REAPER reports "Project tokens not recognized"). RMIM writes the chunk into the saved RMIM project,
reopens it, saves again and compares the chunk that SWS wrote back (`verified`). reaper-daemon does not allow
`reaper.defer`, so the reopen happens inside the call.

## Colours
Tracks by role (guitars blue, pads violet, lead red, bass green, drums amber, FX returns teal, chords grey ...);
REAPER shows track colours on mixer strips. MIDI items are cut at the part boundaries first (audio is not cut); items keep their track's hue with a lightness per part (A base, B lighter,
C darker ...). Regions take part colours; a repeated part name keeps its colour. On dark MIDI item bodies the item colour shows only when the global *Preferences > Appearance > Media item
colors* option tints item backgrounds. Full mixer-strip tint is the global
option *Preferences > Appearance > Tint track panel backgrounds*; RMIM does not change global preferences.
