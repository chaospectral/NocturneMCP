-- Minimal in-memory REAPER API mock for testing rmim_ops.lua arranger/colour logic (constant tempo 120 bpm, 4/4).
-- Items are re-sorted by position after every change (like a worst case of REAPER's own re-sorting).
local M = { tracks = {}, master = { name = "MASTER", items = {}, envs = {}, color = 0, guid = "{MASTER}" }, markers = {}, ext = {}, guidn = 0 }
local SPB = 0.5 -- seconds per beat
local function sortitems(tr) table.sort(tr.items, function(a, b) return a.pos < b.pos end) end
local function newguid() M.guidn = M.guidn + 1; return string.format("{%08X-0000-0000-0000-%012X}", M.guidn, M.guidn) end
local function find_tr_of(it) for _, tr in ipairs(M.tracks) do for _, x in ipairs(tr.items) do if x == it then return tr end end end end
reaper = {}
function reaper.APIExists(n) return n == "SNM_GetIntConfigVar" end
function reaper.ReverseNamedCommandLookup() return nil end
function reaper.genGuid() return newguid() end
function reaper.GetProjExtState(_, s, k) local v = M.ext[s .. "/" .. k]; return v and 1 or 0, v or "" end
function reaper.SetProjExtState(_, s, k, v) M.ext[s .. "/" .. k] = v end
function reaper.ColorToNative(r, g, b) return r | (g << 8) | (b << 16) end
function reaper.ColorFromNative(c) return c & 255, (c >> 8) & 255, (c >> 16) & 255 end
function reaper.TimeMap2_QNToTime(_, q) return q * SPB end
function reaper.TimeMap2_timeToQN(_, t) return t / SPB end
function reaper.TimeMap2_timeToBeats(_, t) local q = t / SPB; return q % 4, math.floor(q / 4 + 1e-9) end
function reaper.UpdateTimeline() end
function reaper.UpdateArrange() end
function reaper.PreventUIRefresh() end
function reaper.TrackList_AdjustWindows() end
function reaper.CountTempoTimeSigMarkers() return 0 end
-- markers
local function msort() table.sort(M.markers, function(a, b) return a.pos < b.pos end) end
function reaper.CountProjectMarkers() local nm, nr = 0, 0; for _, m in ipairs(M.markers) do if m.isrgn then nr = nr + 1 else nm = nm + 1 end end; return nm + nr, nm, nr end
function reaper.EnumProjectMarkers3(_, k) local m = M.markers[k + 1]; return k, m.isrgn, m.pos, m.rend, m.name, m.num, m.color end
function reaper.AddProjectMarker2(_, isrgn, pos, rend, name, want, color)
  local n = 1
  for _, m in ipairs(M.markers) do if m.isrgn == isrgn and m.num >= n then n = m.num + 1 end end
  M.markers[#M.markers + 1] = { isrgn = isrgn, pos = pos, rend = isrgn and rend or 0, name = name, num = n, color = color }
  msort(); return n
end
function reaper.DeleteProjectMarker(_, num, isrgn)
  for i, m in ipairs(M.markers) do if m.num == num and m.isrgn == isrgn then table.remove(M.markers, i); return true end end
  return false
end
function reaper.SetProjectMarker3(_, num, isrgn, pos, rend, name, color)
  for _, m in ipairs(M.markers) do if m.num == num and m.isrgn == isrgn then m.pos, m.rend, m.name, m.color = pos, rend, name, color end end
  msort(); return true
end
-- tracks
function reaper.GetMasterTrack() return M.master end
function reaper.CountTracks() return #M.tracks end
function reaper.GetTrack(_, i) return M.tracks[i + 1] end
function reaper.GetTrackGUID(tr) return tr.guid end
function reaper.GetSetMediaTrackInfo_String(tr, k, v, set) if set then tr[k] = v end; return true, tr[k] or "" end
function reaper.SetMediaTrackInfo_Value(tr, k, v) if k == "I_CUSTOMCOLOR" then tr.color = v end end
function reaper.GetMediaTrackInfo_Value(tr, k) if k == "I_CUSTOMCOLOR" then return tr.color end; return 0 end
function reaper.CountTrackEnvelopes(tr) return #tr.envs end
function reaper.GetTrackEnvelope(tr, i) return tr.envs[i + 1] end
-- items
function reaper.CountTrackMediaItems(tr) return #tr.items end
function reaper.GetTrackMediaItem(tr, k) return tr.items[k + 1] end
function reaper.GetMediaItemInfo_Value(it, k) if k == "D_POSITION" then return it.pos elseif k == "D_LENGTH" then return it.len elseif k == "I_CUSTOMCOLOR" then return it.color or 0 end end
function reaper.SetMediaItemInfo_Value(it, k, v)
  if k == "D_POSITION" then it.pos = v; sortitems(find_tr_of(it)) elseif k == "D_LENGTH" then it.len = v elseif k == "I_CUSTOMCOLOR" then it.color = v end
end
function reaper.GetSetMediaItemInfo_String(it, k, v, set) it.ext = it.ext or {}; if set then it.ext[k] = v end; return true, it.ext[k] or "" end
function reaper.SplitMediaItem(it, t)
  local tr = find_tr_of(it)
  local right = { pos = t, len = it.pos + it.len - t, notes = {}, guid = newguid(), ext = {} }
  local left = {}
  for _, n in ipairs(it.notes) do if it.pos + n < t - 1e-9 then left[#left + 1] = n else right.notes[#right.notes + 1] = it.pos + n - t end end
  it.notes = left; it.len = t - it.pos
  tr.items[#tr.items + 1] = right; sortitems(tr); return right
end
function reaper.DeleteTrackMediaItem(tr, it) for i, x in ipairs(tr.items) do if x == it then table.remove(tr.items, i); return true end end end
function reaper.AddMediaItemToTrack(tr) local it = { pos = 0, len = 0, notes = {}, guid = newguid(), ext = {} }; tr.items[#tr.items + 1] = it; sortitems(tr); return it end
function reaper.GetItemStateChunk(it)
  return true, string.format("<ITEM\nPOSITION %.9f\nLENGTH %.9f\nNOTES %s\nIGUID %s\n>", it.pos, it.len, table.concat(it.notes, ";"), it.guid)
end
function reaper.SetItemStateChunk(it, ch)
  it.len = tonumber(ch:match("LENGTH ([%d%.%-]+)"))
  it.notes = {}
  for x in (ch:match("NOTES ([^\n]*)") or ""):gmatch("[^;]+") do it.notes[#it.notes + 1] = tonumber(x) end
  it.guid = ch:match("IGUID (%b{})")
  it.pos = tonumber(ch:match("POSITION ([%d%.%-]+)")); sortitems(find_tr_of(it)); return true
end
-- envelopes (linear)
function reaper.CountEnvelopePoints(env) return #env.pts end
function reaper.GetEnvelopePoint(env, k) local p = env.pts[k + 1]; return true, p.t, p.v, 0, 0, false end
function reaper.SetEnvelopePoint(env, k, t, v) local p = env.pts[k + 1]; if t then p.t = t end; if v then p.v = v end; return true end
function reaper.InsertEnvelopePoint(env, t, v) env.pts[#env.pts + 1] = { t = t, v = v }; return true end
function reaper.Envelope_SortPoints(env) table.sort(env.pts, function(a, b) return a.t < b.t end) end
function reaper.DeleteEnvelopePointRange(env, a, b)
  local keep = {}; for _, p in ipairs(env.pts) do if not (p.t >= a and p.t < b) then keep[#keep + 1] = p end end; env.pts = keep; return true
end
function reaper.Envelope_Evaluate(env, t)
  local pts = env.pts
  if #pts == 0 then return 0, 0 end
  if t <= pts[1].t then return 0, pts[1].v end
  for i = 2, #pts do
    if t < pts[i].t then local a, b = pts[i - 1], pts[i]; return 0, a.v + (b.v - a.v) * (t - a.t) / (b.t - a.t) end
  end
  return 0, pts[#pts].v
end
function reaper.CountAutomationItems() return 0 end
function reaper.GetActiveTake(it) return it end
function reaper.TakeIsMIDI(t) return not t.audio end
-- helpers for tests
function MOCK_add_track(name, color)
  local tr = { name = name, items = {}, envs = {}, color = color or 0, guid = newguid() }
  M.tracks[#M.tracks + 1] = tr; return tr
end
function MOCK_add_item(tr, pos, len, notes) local it = { pos = pos, len = len, notes = notes or {}, guid = newguid(), ext = {} }; tr.items[#tr.items + 1] = it; sortitems(tr); return it end
function MOCK_state() return M end

-- project-level functions used by project_info / SWS playlist writer
M.path = ""
M.rpp_base = "<REAPER_PROJECT 0.1 \"7.27/win64\" 1734300000\n  TEMPO 120 4 4\n  <EXTENSIONS\n  >\n>\n"
M.sws_playlists = {}
function reaper.EnumProjects(i) if i == -1 or i == 0 then return M, M.path end; return nil end
function reaper.GetProjectName() return "mock.rpp" end
function reaper.GetTrackName(tr) return true, tr.name end
function reaper.TrackFX_GetCount() return 0 end
function reaper.GetTempoTimeSigMarker() return false end
function reaper.GetProjectTimeSignature2() return 120, 4 end
function reaper.GetProjectLength() return 32 end
function reaper.GetSetProjectInfo() return 48000 end
function reaper.Undo_CanUndo2() return "" end
function reaper.GetProjectStateChangeCount() return 1 end
function reaper.EnumProjectMarkers(k) local m = M.markers[k + 1]; return k, m.isrgn, m.pos, m.rend, m.name, m.num end
-- "SWS": playlists live in memory; save writes them, open parses them (like the real extension)
M.deferred = {}
function reaper.defer(fn) M.deferred[#M.deferred + 1] = fn end
function MOCK_run_deferred() while #M.deferred > 0 do table.remove(M.deferred, 1)() end end
function reaper.Main_SaveProject()
  local pl = ""
  for _, p in ipairs(M.sws_playlists) do
    pl = pl .. "    <S&M_RGN_PLAYLIST \"" .. p.name .. "\"" .. (p.active and " 1" or "") .. "\n"
    for _, e in ipairs(p.items) do pl = pl .. "      " .. e[1] .. " " .. e[2] .. "\n" end
    pl = pl .. "    >\n"
  end
  local s = M.rpp_base:gsub("  <EXTENSIONS\n", function() return "  <EXTENSIONS\n" .. pl end)
  local f = io.open(M.path, "wb"); f:write(s); f:close()
end
function reaper.Main_openProject(fn)
  local f = io.open(fn, "rb"); local text = f:read("*a"); f:close()
  M.sws_playlists = {}
  local cur
  for ln in text:gmatch("[^\r\n]+") do
    if ln == "  <EXTENSIONS" then M.in_ext = true elseif ln == "  >" and not cur then M.in_ext = false end
    local name, flag
    if M.in_ext then name, flag = ln:match('^%s*<S&M_RGN_PLAYLIST "([^"]*)"%s*(%d?)') end
    if name then cur = { name = name, active = flag == "1", items = {} }
    elseif cur and ln:match("^%s*>%s*$") then M.sws_playlists[#M.sws_playlists + 1] = cur; cur = nil
    elseif cur then local a, b = ln:match("^%s*(%d+)%s+(%-?%d+)"); if a and #ln:gsub("%S+", "") >= 0 then cur.items[#cur.items + 1] = { a, b } end end
  end
end
return M
