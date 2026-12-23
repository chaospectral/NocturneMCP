"""0.4.8 audit: a stem render contains the chosen track only; a saved project really gets its file name."""
from pathlib import Path

import pytest

pytest.importorskip("lupa")
from test_048_push import svc  # noqa: E402,F401

# How REAPER 7.86 behaves (checked live 2026-12-23): 0 and 2 -> the master mix, 1 -> master and stems, 3 -> stems of the selected tracks.
RENDER = """
local info, text, selected = {RENDER_SETTINGS = 0}, {}, {}
local function get_set(store, empty) return function(_, k, v, set) if set then store[k] = v end; return store[k] or empty end end
reaper.GetSetProjectInfo = get_set(info, 0)
reaper.GetSetProjectInfo_String = function(_, k, v, set) if set then text[k] = v end; return true, text[k] or "" end
reaper.IsTrackSelected = function(tr) return selected[tr] or false end
reaper.SetTrackSelected = function(tr, on) selected[tr] = on or nil end
reaper.TimeMap2_QNToTime = function(_, q) return q * 0.5 end
reaper.TimeMap2_timeToQN = function(_, t) return t * 2 end
reaper.GetProjectLength = function() return 8 end
local written = {}
reaper.EnumerateFiles = function(_, i) return written[i + 1] end
local function names()
  local out, mode = {}, info.RENDER_SETTINGS
  if mode ~= 3 then out[1] = "Master" end
  if mode == 3 or mode == 1 then
    for i = 0, reaper.CountTracks(0) - 1 do local tr = reaper.GetTrack(0, i)
      if selected[tr] then out[#out + 1] = select(2, reaper.GetTrackName(tr)) end end
  end
  for k, n in ipairs(out) do out[k] = text.RENDER_PATTERN:gsub("%$track", n) .. ".wav" end
  return out
end
local old = reaper.Main_OnCommand
reaper.Main_OnCommand = function(id, flag)
  if id ~= 42230 then return old and old(id, flag) end
  for _, n in ipairs(names()) do
    local f = io.open(text.RENDER_FILE .. "/" .. n, "wb"); f:write("RIFF"); f:close(); written[#written + 1] = n
  end
end
"""


def render(s, tmp_path, tracks, master=False):
    b = s.bridge
    guids = [t["guid"] for t in b.lua("create_tracks", tracks=[{"name": "Lead"}, {"name": "Bass"}])["created"]]
    b.L.execute(RENDER)
    r = b.lua("render_tracks", tracks=[guids[i] for i in tracks], start_qn=0, end_qn=8, dir=tmp_path.as_posix(),
              pattern="x" if master else "x_$track", master=master)
    return [Path(f["path"]).name for f in r["files"]]


def test_stem_is_the_chosen_track_not_the_whole_mix(svc, tmp_path):
    assert render(svc, tmp_path, [1]) == ["x_Bass.wav"]


def test_several_stems(svc, tmp_path):
    assert render(svc, tmp_path, [0, 1]) == ["x_Lead.wav", "x_Bass.wav"]


def test_master_render_is_one_file(svc, tmp_path):
    assert render(svc, tmp_path, [], master=True) == ["x.wav"]


def test_save_project_as_names_the_project(svc, tmp_path):
    """Main_SaveProjectEx adopts the new file name only with flag 8; without it the tab stays unnamed."""
    b = svc.bridge
    b.L.execute("SAVED = {} reaper.Main_SaveProjectEx = function(_, p, flags) SAVED.path, SAVED.flags = p, flags end")
    b.lua("save_project_as", path=str(tmp_path / "new.rpp"))
    assert b.L.globals().SAVED.flags & 8
