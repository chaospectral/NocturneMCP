-- RMIM REAPER-side operations library.
-- Executed through reaper-daemon's `run_script` (path = this file, args = {op=..., ...}).
-- Every call runs in ONE undo block opened by the daemon, so one RMIM operation = one Ctrl+Z.
-- All identities are GUIDs; indices are never trusted across calls.
-- Returns plain Lua tables (the daemon serialises them to JSON).

local A = args or {}
local R = {}

local function guid_of_track(tr) return reaper.GetTrackGUID(tr) end

local function proj()
  -- Optional project targeting: fail closed if the active project is not the expected one.
  local p = 0
  if A.expect_project_path and A.expect_project_path ~= "" then
    local _, fn = reaper.EnumProjects(-1, "")
    if (fn or ""):lower() ~= A.expect_project_path:lower() then
      error("PROJECT_MISMATCH: active project is '" .. tostring(fn) .. "'")
    end
  end
  return p
end

local function find_track(guid)
  local p = proj()
  local rid = type(guid) == "string" and guid:match("^rmim:(.+)$")
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    if rid then
      local _, id = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", "", false)
      if id == rid then return tr, i end
    elseif guid_of_track(tr) == guid then return tr, i end
  end
  local m = reaper.GetMasterTrack(p)
  if guid_of_track(m) == guid then return m, -1 end
  error("NO_TRACK: " .. tostring(guid))
end

local function hex2rgb(h)
  if not h then return nil end
  h = h:gsub("#", "")
  local r, g, b = tonumber(h:sub(1, 2), 16), tonumber(h:sub(3, 4), 16), tonumber(h:sub(5, 6), 16)
  return reaper.ColorToNative(r, g, b) | 0x1000000
end

local function track_info(tr, i)
  local _, name = reaper.GetTrackName(tr)
  local fx = {}
  for k = 0, reaper.TrackFX_GetCount(tr) - 1 do
    local _, fxn = reaper.TrackFX_GetFXName(tr, k, "")
    fx[#fx + 1] = { index = k, name = fxn, guid = reaper.TrackFX_GetFXGUID(tr, k),
                    enabled = reaper.TrackFX_GetEnabled(tr, k), params = reaper.TrackFX_GetNumParams(tr, k) }
  end
  local _, rid = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", "", false)
  return { guid = guid_of_track(tr), index = i, name = name, rmim_id = rid ~= "" and rid or nil,
           color = (function(c) if c == 0 then return nil end local r, g, b = reaper.ColorFromNative(c & 0xFFFFFF)
                    return string.format("#%02X%02X%02X", r, g, b) end)(math.floor(reaper.GetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR"))),
           items = reaper.CountTrackMediaItems(tr), fx = fx,
           depth = reaper.GetMediaTrackInfo_Value(tr, "I_FOLDERDEPTH"),
           volume = reaper.GetMediaTrackInfo_Value(tr, "D_VOL"), pan = reaper.GetMediaTrackInfo_Value(tr, "D_PAN"),
           mute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE") == 1 }
end

-- ------------------------------------------------------------------ project
function R.production_routing()
  local tr = find_track(A.track)
  local sends = {}
  for i = 0, reaper.GetTrackNumSends(tr, 0) - 1 do
    local function value(key) return reaper.GetTrackSendInfo_Value(tr, 0, i, key) end
    local dest = value("P_DESTTRACK")
    sends[#sends+1] = { index=i, destination=dest and guid_of_track(dest) or nil,
      gain=value("D_VOL"), pan=value("D_PAN"), mode=value("I_SENDMODE"), muted=value("B_MUTE")~=0,
      source_channels=value("I_SRCCHAN"), destination_channels=value("I_DSTCHAN"), midi_flags=value("I_MIDIFLAGS") }
  end
  local parent = reaper.GetParentTrack(tr)
  return { sends=sends, parent=parent and guid_of_track(parent) or nil,
    main_send=reaper.GetMediaTrackInfo_Value(tr,"B_MAINSEND")~=0 }
end

function R.project_info()
  local p = proj()
  local tabs = {}
  local i = 0
  while true do
    local pr, fn = reaper.EnumProjects(i, "")
    if not pr then break end
    tabs[#tabs + 1] = { index = i, path = fn, name = reaper.GetProjectName(pr, "") }
    i = i + 1
  end
  local _, cur = reaper.EnumProjects(-1, "")
  local tracks = {}
  for k = 0, reaper.CountTracks(p) - 1 do tracks[#tracks + 1] = track_info(reaper.GetTrack(p, k), k) end
  local markers = {}
  local _, nm, nr = reaper.CountProjectMarkers(p)
  for k = 0, nm + nr - 1 do
    local _, isrgn, pos, rgnend, name, idx = reaper.EnumProjectMarkers(k)
    markers[#markers + 1] = { region = isrgn, pos = pos, ["end"] = rgnend, name = name, idx = idx,
                              pos_qn = reaper.TimeMap2_timeToQN(p, pos), end_qn = isrgn and reaper.TimeMap2_timeToQN(p, rgnend) or nil }
  end
  local tempo = {}
  for k = 0, reaper.CountTempoTimeSigMarkers(p) - 1 do
    local _, tpos, measure, beat, bpm, num, den, linear = reaper.GetTempoTimeSigMarker(p, k)
    tempo[#tempo + 1] = { time = tpos, qn = reaper.TimeMap2_timeToQN(p, tpos), bpm = bpm, num = num, den = den, linear = linear }
  end
  local bpm, _ = reaper.GetProjectTimeSignature2(p)
  return { tabs = tabs, current_path = cur, project_name = reaper.GetProjectName(p, ""), tracks = tracks,
           markers = markers, tempo_markers = tempo, base_bpm = bpm, length = reaper.GetProjectLength(p),
           srate = reaper.GetSetProjectInfo(p, "PROJECT_SRATE", 0, false),
           undo = reaper.Undo_CanUndo2(p), state_count = reaper.GetProjectStateChangeCount(p) }
end

function R.new_project_tab()
  reaper.Main_OnCommand(41929, 0) -- New project tab (ignore default template)
  local p = 0
  if reaper.CountTracks(p) > 0 then error("NEW_TAB_NOT_EMPTY") end
  return R.project_info()
end

function R.save_project_as()
  -- args.path : absolute .rpp path; only used for new RMIM projects (never overwrites an existing file)
  local path = A.path
  if not path or not path:match("%.[rR][pP][pP]$") then error("BAD_PATH") end
  local f = io.open(path, "r")
  if f then f:close(); if not A.allow_overwrite then error("FILE_EXISTS: " .. path) end end
  reaper.Main_SaveProjectEx(0, path, 8) -- 8: the tab takes this file name
  return { saved = path }
end

function R.snapshot_copy()
  -- write a copy of the current project state to args.path (does not change the project's own path)
  local path = A.path
  if not path then error("BAD_PATH") end
  reaper.Main_SaveProjectEx(0, path, 0x10000) -- save copy (flag: do not change current project path)
  local f = io.open(path, "r"); local ok = f ~= nil; if f then f:close() end
  return { snapshot = path, written = ok }
end

function R.set_tempo_map()
  -- args.points = {{qn=, bpm=, linear=bool}}, args.sigs = {{qn=, num=, den=}} ; replaces all tempo/timesig markers
  local p = proj()
  for k = reaper.CountTempoTimeSigMarkers(p) - 1, 0, -1 do reaper.DeleteTempoTimeSigMarker(p, k) end
  -- first: base tempo
  local pts = A.points or {}
  if #pts > 0 then reaper.SetCurrentBPM(p, pts[1].bpm, false) end
  local sig_at = {}
  for _, s in ipairs(A.sigs or {}) do sig_at[string.format("%.6f", s.qn)] = s end
  for i, pt in ipairs(pts) do
    local t = reaper.TimeMap2_QNToTime(p, pt.qn)
    local s = sig_at[string.format("%.6f", pt.qn)]
    reaper.SetTempoTimeSigMarker(p, -1, t, -1, -1, pt.bpm, s and s.num or 0, s and s.den or 0, pt.linear and true or false)
    if s then sig_at[string.format("%.6f", pt.qn)] = nil end
  end
  for _, s in pairs(sig_at) do
    local t = reaper.TimeMap2_QNToTime(p, s.qn)
    reaper.SetTempoTimeSigMarker(p, -1, t, -1, -1, 0, s.num, s.den, false)
  end
  reaper.UpdateTimeline()
  return R.project_info().tempo_markers
end

function R.create_tracks()
  -- args.tracks = {{name=, color="#RRGGBB", rmim_id=, folder_depth=0}}; returns guids
  local p = proj()
  local out = {}
  for _, t in ipairs(A.tracks or {}) do
    local idx = reaper.CountTracks(p)
    reaper.InsertTrackAtIndex(idx, true)
    local tr = reaper.GetTrack(p, idx)
    reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", t.name or ("Track " .. idx), true)
    if t.color then reaper.SetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR", hex2rgb(t.color)) end
    if t.rmim_id then reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", t.rmim_id, true) end
    if t.folder_depth then reaper.SetMediaTrackInfo_Value(tr, "I_FOLDERDEPTH", t.folder_depth) end
    out[#out + 1] = { name = t.name, guid = guid_of_track(tr), index = idx, rmim_id = t.rmim_id }
  end
  reaper.TrackList_AdjustWindows(false)
  return { created = out }
end

function R.find_by_rmim_id()
  local p = proj()
  local out = {}
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    local _, id = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", "", false)
    if id ~= "" then out[id] = guid_of_track(tr) end
  end
  return out
end

-- ------------------------------------------------------------------ MIDI
function R.insert_clip()
  -- args.track, args.start_qn, args.length_qn, args.notes={{p,s,d,v,c}} (s,d in QN rel. to item), args.cc={{t,cc,val,ch}}
  -- args.pb={{t,val,ch}}, args.name, args.rmim_clip_id, args.replace_rmim_clip (delete previous item with same id)
  local p = proj()
  local tr = find_track(A.track)
  if A.rmim_clip_id and A.replace_rmim_clip then
    for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do
      local it = reaper.GetTrackMediaItem(tr, i)
      local _, cid = reaper.GetSetMediaItemInfo_String(it, "P_EXT:rmim_clip", "", false)
      if cid == A.rmim_clip_id then reaper.DeleteTrackMediaItem(tr, it) end
    end
  end
  local t0 = reaper.TimeMap2_QNToTime(p, A.start_qn)
  local t1 = reaper.TimeMap2_QNToTime(p, A.start_qn + A.length_qn)
  local item = reaper.CreateNewMIDIItemInProj(tr, t0, t1, false)
  if not item then error("ITEM_CREATE_FAILED") end
  local take = reaper.GetActiveTake(item)
  if A.name then reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", A.name, true) end
  if A.rmim_clip_id then reaper.GetSetMediaItemInfo_String(item, "P_EXT:rmim_clip", A.rmim_clip_id, true) end
  local n_ok = 0
  for _, n in ipairs(A.notes or {}) do
    local s = reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + n[2])
    local e = reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + n[2] + n[3])
    if reaper.MIDI_InsertNote(take, false, false, s, e, n[5] or 0, n[1], n[4] or 80, true) then n_ok = n_ok + 1 end
  end
  for _, c in ipairs(A.cc or {}) do
    local s = reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + c[1])
    reaper.MIDI_InsertCC(take, false, false, s, 0xB0, c[4] or 0, c[2], c[3])
  end
  for _, b in ipairs(A.pb or {}) do
    local s = reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + b[1])
    local v = b[2] + 8192
    reaper.MIDI_InsertCC(take, false, false, s, 0xE0, b[3] or 0, v & 0x7F, (v >> 7) & 0x7F)
  end
  for _, c in ipairs(A.pc or {}) do -- program change {t, program, ch}
    reaper.MIDI_InsertCC(take, false, false, reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + c[1]), 0xC0, c[3] or 0, c[2], 0)
  end
  for _, c in ipairs(A.at or {}) do -- aftertouch {t, value, pitch or -1 for the whole channel, ch}
    local s = reaper.MIDI_GetPPQPosFromProjQN(take, A.start_qn + c[1])
    if c[3] < 0 then reaper.MIDI_InsertCC(take, false, false, s, 0xD0, c[4] or 0, c[2], 0)
    else reaper.MIDI_InsertCC(take, false, false, s, 0xA0, c[4] or 0, c[3], c[2]) end
  end
  reaper.MIDI_Sort(take)
  if A.rmim_clip_id then reaper.GetSetMediaItemInfo_String(item, "P_EXT:rmim_fp", R.item_print(item), true) end
  local _, cnt = reaper.MIDI_CountEvts(take)
  local _, iguid = reaper.GetSetMediaItemInfo_String(item, "GUID", "", false)
  return { item_guid = iguid, notes_requested = #(A.notes or {}), notes_inserted = n_ok, notes_in_take = cnt }
end

function R.read_track_notes()
  -- returns all notes on a track in project QN; args.track
  local p = proj()
  local tr = find_track(A.track)
  local out, items = {}, {}
  for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, i)
    local take = reaper.GetActiveTake(it)
    local _, iguid = reaper.GetSetMediaItemInfo_String(it, "GUID", "", false)
    local _, cid = reaper.GetSetMediaItemInfo_String(it, "P_EXT:rmim_clip", "", false)
    local pos = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
    local len = reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
    items[#items + 1] = { guid = iguid, rmim_clip = cid, start_qn = reaper.TimeMap2_timeToQN(p, pos),
                          end_qn = reaper.TimeMap2_timeToQN(p, pos + len), midi = take ~= nil and reaper.TakeIsMIDI(take) }
    if take and reaper.TakeIsMIDI(take) then
      local _, nn = reaper.MIDI_CountEvts(take)
      for k = 0, nn - 1 do
        local _, sel, mute, s, e, ch, pitch, vel = reaper.MIDI_GetNote(take, k)
        if not mute then
          local qs = reaper.MIDI_GetProjQNFromPPQPos(take, s)
          local qe = reaper.MIDI_GetProjQNFromPPQPos(take, e)
          out[#out + 1] = { pitch, qs, qe - qs, vel, ch, cid }
        end
      end
    end
  end
  return { notes = out, items = items, count = #out }
end

function R.read_rmim_notes()
  -- all tracks tagged with P_EXT:rmim_id -> notes (project QN), plus item list
  local p = proj()
  local out = {}
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    local _, id = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", "", false)
    if id ~= "" then
      A = { track = guid_of_track(tr) }
      local r = R.read_track_notes()
      out[id] = { guid = A.track, notes = r.notes, items = #r.items }
    end
  end
  return out
end

-- ------------------------------------------------------------------ markers / regions
function R.set_regions()
  -- args.regions = {{name=, start_qn=, end_qn=, color=}} ; args.clear_rmim = delete regions named with prefix args.prefix
  local p = proj()
  local out = {}
  if A.clear_prefix then
    local _, nm, nr = reaper.CountProjectMarkers(p)
    for k = nm + nr - 1, 0, -1 do
      local _, isrgn, _, _, name, idx = reaper.EnumProjectMarkers(k)
      if name:sub(1, #A.clear_prefix) == A.clear_prefix then reaper.DeleteProjectMarker(p, idx, isrgn) end
    end
  end
  for _, r in ipairs(A.regions or {}) do
    local s = reaper.TimeMap2_QNToTime(p, r.start_qn)
    local e = r.end_qn and reaper.TimeMap2_QNToTime(p, r.end_qn) or s
    local idx = reaper.AddProjectMarker2(p, r.end_qn ~= nil, s, e, r.name, -1, r.color and hex2rgb(r.color) or 0)
    out[#out + 1] = { name = r.name, idx = idx, region = r.end_qn ~= nil, start = s, ["end"] = e }
  end
  return { added = out }
end

-- ------------------------------------------------------------------ FX / plugins
local function find_fx(tr, guid)
  local ix = type(guid) == "string" and guid:match("^index:(%d+)$")
  if ix then return tonumber(ix) end
  for k = 0, reaper.TrackFX_GetCount(tr) - 1 do
    if reaper.TrackFX_GetFXGUID(tr, k) == guid then return k end
  end
  error("NO_FX: " .. tostring(guid))
end

function R.fx_params()
  local tr = find_track(A.track)
  local fx = find_fx(tr, A.fx)
  local out = {}
  local n = reaper.TrackFX_GetNumParams(tr, fx)
  local first, last = A.first or 0, math.min(n - 1, (A.first or 0) + (A.limit or 4096) - 1)
  for k = first, last do
    local _, pname = reaper.TrackFX_GetParamName(tr, fx, k, "")
    local v = reaper.TrackFX_GetParamNormalized(tr, fx, k)
    local _, disp = reaper.TrackFX_GetFormattedParamValue(tr, fx, k, "")
    local _, step, small, large, istog = reaper.TrackFX_GetParameterStepSizes(tr, fx, k)
    local ok_ident, ident = reaper.TrackFX_GetNamedConfigParm(tr, fx, "param." .. k .. ".ident")
    out[#out + 1] = { index = k, name = pname, normalized = v, display = disp,
                      step = step and step > 0 and step or nil, toggle = istog or nil,
                      ident = ok_ident and ident or nil }
  end
  local _, preset = reaper.TrackFX_GetPreset(tr, fx, "")
  local pidx, pcount = reaper.TrackFX_GetPresetIndex(tr, fx)
  return { count = n, params = out, preset = preset, preset_index = pidx, preset_count = pcount }
end

function R.fx_set_params()
  -- args.values = {{index=, normalized=}} ; read back each value
  local tr = find_track(A.track)
  local fx = find_fx(tr, A.fx)
  local out = {}
  for _, v in ipairs(A.values or {}) do
    local before = reaper.TrackFX_GetParamNormalized(tr, fx, v.index)
    reaper.TrackFX_SetParamNormalized(tr, fx, v.index, v.normalized)
    local after = reaper.TrackFX_GetParamNormalized(tr, fx, v.index)
    local _, disp = reaper.TrackFX_GetFormattedParamValue(tr, fx, v.index, "")
    out[#out + 1] = { index = v.index, before = before, requested = v.normalized, after = after, display = disp,
                      applied = math.abs(after - v.normalized) < 1e-3 }
  end
  return { results = out }
end

function R.fx_presets()
  -- enumerates factory/user presets REAPER can see for the FX (VST programs / .vstpreset / REAPER presets)
  local tr = find_track(A.track)
  local fx = find_fx(tr, A.fx)
  local cur, count = reaper.TrackFX_GetPresetIndex(tr, fx)
  local out = {}
  if A.enumerate and count > 0 then
    local limit = math.min(count, A.limit or 64)
    for k = 0, limit - 1 do
      reaper.TrackFX_SetPresetByIndex(tr, fx, k)
      local _, nm = reaper.TrackFX_GetPreset(tr, fx, "")
      out[#out + 1] = { index = k, name = nm }
    end
    if cur >= 0 then reaper.TrackFX_SetPresetByIndex(tr, fx, cur) end
  end
  local _, curname = reaper.TrackFX_GetPreset(tr, fx, "")
  return { current_index = cur, count = count, current = curname, presets = out }
end

function R.fx_load_preset()
  local tr = find_track(A.track)
  local fx = find_fx(tr, A.fx)
  local ok
  if A.index then ok = reaper.TrackFX_SetPresetByIndex(tr, fx, A.index) else ok = reaper.TrackFX_SetPreset(tr, fx, A.name) end
  local _, nm = reaper.TrackFX_GetPreset(tr, fx, "")
  return { ok = ok, current = nm }
end

function R.fx_state()
  -- returns the FX block of the track chunk (REAPER state; NOT a VST3 preset)
  local tr = find_track(A.track)
  local fx = find_fx(tr, A.fx)
  local _, chunk = reaper.GetTrackStateChunk(tr, "", false)
  local _, ident = reaper.TrackFX_GetNamedConfigParm(tr, fx, "fx_ident")
  local _, ftype = reaper.TrackFX_GetNamedConfigParm(tr, fx, "fx_type")
  return { chunk_len = #chunk, fx_ident = ident, fx_type = ftype, chunk = A.include_chunk and chunk or nil }
end

-- ------------------------------------------------------------------ envelopes
function R.write_envelope()
  -- args.track, args.target = "volume"|"pan"|"fx", args.fx (guid), args.param, args.points={{qn,val,shape,tension}}, args.clear
  local p = proj()
  local tr = find_track(A.track)
  local env
  if A.target == "volume" then
    env = reaper.GetTrackEnvelopeByName(tr, "Volume")
    if not env then reaper.SetOnlyTrackSelected(tr); reaper.Main_OnCommand(40406, 0); env = reaper.GetTrackEnvelopeByName(tr, "Volume") end
  elseif A.target == "pan" then
    env = reaper.GetTrackEnvelopeByName(tr, "Pan")
    if not env then reaper.SetOnlyTrackSelected(tr); reaper.Main_OnCommand(40407, 0); env = reaper.GetTrackEnvelopeByName(tr, "Pan") end
  else
    env = reaper.GetFXEnvelope(tr, find_fx(tr, A.fx), A.param, true)
  end
  if not env then error("NO_ENVELOPE") end
  local mode = reaper.GetEnvelopeScalingMode(env)
  if A.clear then
    local t0 = reaper.TimeMap2_QNToTime(p, A.clear_from_qn or 0)
    local t1 = reaper.TimeMap2_QNToTime(p, A.clear_to_qn or 1e7)
    reaper.DeleteEnvelopePointRange(env, t0, t1 + 1e-6)
  end
  local shapes = { linear = 0, square = 1, slow = 2, fast_start = 3, fast_end = 4, bezier = 5 }
  for _, pt in ipairs(A.points or {}) do
    local t = reaper.TimeMap2_QNToTime(p, pt[1])
    local v = pt[2]
    if A.target == "volume" and A.value_is_gain then v = reaper.ScaleToEnvelopeMode(mode, pt[2]) end
    reaper.InsertEnvelopePoint(env, t, v, shapes[pt[3] or "linear"] or 0, pt[4] or 0, false, true)
  end
  reaper.Envelope_SortPoints(env)
  -- read back
  local back = {}
  for k = 0, reaper.CountEnvelopePoints(env) - 1 do
    local _, t, v, sh, ten = reaper.GetEnvelopePoint(env, k)
    back[#back + 1] = { reaper.TimeMap2_timeToQN(p, t), v, sh, ten }
  end
  local _, ename = reaper.GetEnvelopeName(env, "")
  return { envelope = ename, scaling_mode = mode, points = back }
end

function R.read_envelopes()
  local p = proj()
  local tr = find_track(A.track)
  local out = {}
  for e = 0, reaper.CountTrackEnvelopes(tr) - 1 do
    local env = reaper.GetTrackEnvelope(tr, e)
    local _, ename = reaper.GetEnvelopeName(env, "")
    local pts = {}
    for k = 0, reaper.CountEnvelopePoints(env) - 1 do
      local _, t, v, sh, ten = reaper.GetEnvelopePoint(env, k)
      pts[#pts + 1] = { reaper.TimeMap2_timeToQN(p, t), v, sh, ten, t }
    end
    out[#out + 1] = { name = ename, points = pts, scaling_mode = reaper.GetEnvelopeScalingMode(env) }
  end
  return { envelopes = out }
end

-- ------------------------------------------------------------------ render (stem of one track)
function R.render_tracks()
  -- Renders selected tracks as stems to args.dir with pattern args.pattern over [start_qn,end_qn] (+tail seconds).
  -- Saves and restores render settings, solo/mute untouched (REAPER stems render via selection).
  local p = proj()
  local keys = { "RENDER_SETTINGS", "RENDER_BOUNDSFLAG", "RENDER_STARTPOS", "RENDER_ENDPOS", "RENDER_TAILFLAG", "RENDER_TAILMS",
                 "RENDER_SRATE", "RENDER_CHANNELS" }
  local saved = {}
  for _, k in ipairs(keys) do saved[k] = reaper.GetSetProjectInfo(p, k, 0, false) end
  local _, sfile = reaper.GetSetProjectInfo_String(p, "RENDER_FILE", "", false)
  local _, spat = reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", "", false)
  local _, sfmt = reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", "", false)
  -- selection
  local selected = {}
  for i = 0, reaper.CountTracks(p) - 1 do local tr = reaper.GetTrack(p, i); selected[i] = reaper.IsTrackSelected(tr); reaper.SetTrackSelected(tr, false) end
  for _, g in ipairs(A.tracks or {}) do reaper.SetTrackSelected((find_track(g)), true) end
  local s = reaper.TimeMap2_QNToTime(p, A.start_qn or 0)
  local e = reaper.TimeMap2_QNToTime(p, A.end_qn or reaper.TimeMap2_timeToQN(p, reaper.GetProjectLength(p)))
  reaper.GetSetProjectInfo(p, "RENDER_SETTINGS", A.master and 0 or 3, true) -- 0 master mix, 3 stems of the selected tracks only (2 alone renders the master mix)
  reaper.GetSetProjectInfo(p, "RENDER_BOUNDSFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_STARTPOS", s, true)
  reaper.GetSetProjectInfo(p, "RENDER_ENDPOS", e + (A.tail_s or 0), true)
  reaper.GetSetProjectInfo(p, "RENDER_TAILFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_SRATE", A.srate or 48000, true)
  reaper.GetSetProjectInfo(p, "RENDER_CHANNELS", 2, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", A.dir, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", A.pattern or "$track", true)
  -- WAV 32-bit float: 'evaw' sink, bits 32 float -> base64 of config. Use REAPER's own string for wav 32f.
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", A.format_b64 or "ZXZhdyAAAQ==", true)
  local _, targets = reaper.GetSetProjectInfo_String(p, "RENDER_TARGETS", "", false)
  -- avoid modal windows that would block the bridge: force auto-close (+ no stats window on 7.75+), restore afterwards
  local rcw = reaper.SNM_GetIntConfigVar and reaper.SNM_GetIntConfigVar("renderclosewhendone", -1) or -1
  if rcw >= 0 then reaper.SNM_SetIntConfigVar("renderclosewhendone", rcw | 1 | (1 << 21)) end
  reaper.Main_OnCommand(42230, 0) -- File: Render project, using the most recent render settings, auto-close render dialog
  if rcw >= 0 then reaper.SNM_SetIntConfigVar("renderclosewhendone", rcw) end
  -- restore
  for _, k in ipairs(keys) do reaper.GetSetProjectInfo(p, k, saved[k], true) end
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", sfile, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", spat, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", sfmt, true)
  for i = 0, reaper.CountTracks(p) - 1 do reaper.SetTrackSelected(reaper.GetTrack(p, i), selected[i]) end
  -- RENDER_TARGETS is not reliable before/after rendering: also scan the folder for files with the pattern prefix
  local files, seen = {}, {}
  local function add(f)
    if seen[f:lower()] then return end
    local h = io.open(f, "rb"); local size = 0
    if h then size = h:seek("end"); h:close() end
    if size > 0 then seen[f:lower()] = true; files[#files + 1] = { path = f, bytes = size } end
  end
  for f in (targets or ""):gmatch("[^;]+") do add(f) end
  local prefix = (A.pattern or ""):gsub("%$.*$", "")
  if prefix ~= "" then
    local i = 0
    while true do
      local fn = reaper.EnumerateFiles(A.dir, i)
      if not fn then break end
      if fn:sub(1, #prefix) == prefix and fn:lower():match("%.wav$") then add(A.dir .. "\\" .. fn) end
      i = i + 1
    end
  end
  return { files = files, start = s, ["end"] = e, tail_s = A.tail_s or 0 }
end

-- ------------------------------------------------------------------ third-party VST3 only (no Rea*, no JSFX)
local COCKOS = {}
for n in ("eq verb verbate comp xcomp gate delay pitch tune fir surround surroundpan stream insert samplomatic synth controlmidi limit vocode voice cast ninjam nqi"):gmatch("%S+") do COCKOS["rea" .. n] = true end

local function fx_forbidden(name)
  local n = tostring(name or ""):lower():gsub("^%s+", "")
  if n:match("^jsf?x?:") or n:find("cockos", 1, true) or n:find("%.jsfx") or n:find("scalemapper", 1, true) then return true end
  local kind = n:match("^(%w+):")
  if kind and kind ~= "vst3" and kind ~= "vst3i" then return true end
  return COCKOS[(n:gsub("^%w+:%s*", "")):match("^%a+") or ""] or false
end

-- Adds an FX instance and checks what REAPER really loaded: its name search is fuzzy.
local function add_fx(tr, name, input_fx, pos)
  if fx_forbidden(name) then error("FX_NOT_ALLOWED: " .. tostring(name) .. " (third-party VST3 only)") end
  local idx = reaper.TrackFX_AddByName(tr, name, input_fx and true or false, pos)
  if idx < 0 then return nil, "FX_NOT_FOUND: " .. tostring(name) end
  local at = input_fx and idx < 0x1000000 and idx + 0x1000000 or idx
  local _, got = reaper.TrackFX_GetFXName(tr, at, "")
  local ok, typ = reaper.TrackFX_GetNamedConfigParm(tr, at, "fx_type")
  if fx_forbidden(got) or (ok and not tostring(typ):match("^VST3")) then
    reaper.TrackFX_Delete(tr, at)
    error("FX_NOT_ALLOWED: '" .. tostring(name) .. "' loads " .. tostring(got) .. " (third-party VST3 only)")
  end
  return at, got
end

function R.fx_add()
  local tr = find_track(A.track)
  local idx, nm = add_fx(tr, A.name, A.input_fx, -1000 - (A.position or 999))
  if not idx then error(nm) end
  return { index = idx, name = nm, guid = reaper.TrackFX_GetFXGUID(tr, idx), params = reaper.TrackFX_GetNumParams(tr, idx) }
end

-- ------------------------------------------------------------------ timeline state (tempo, markers, arranger) for undo
local ARR_KEYS = { "parts", "chain", "chain_name" }

function R.timeline_state()
  local out = { tempo = {}, markers = {}, arr = {} }
  for k = 0, reaper.CountTempoTimeSigMarkers(0) - 1 do
    local _, t, _, _, bpm, num, den, lin = reaper.GetTempoTimeSigMarker(0, k)
    out.tempo[#out.tempo + 1] = { t = t, bpm = bpm, num = num or 0, den = den or 0, lin = lin and true or false }
  end
  out.bpm = reaper.GetProjectTimeSignature2(0)
  local _, nm, nr = reaper.CountProjectMarkers(0)
  for k = 0, nm + nr - 1 do
    local _, isrgn, pos, rend, name, num, color = reaper.EnumProjectMarkers3(0, k)
    out.markers[#out.markers + 1] = { isrgn = isrgn and true or false, pos = pos, rend = rend, name = name, num = num, color = color }
  end
  for _, k in ipairs(ARR_KEYS) do local _, v = reaper.GetProjExtState(0, "RMIM_ARR", k); out.arr[k] = v or "" end
  return out
end

local function restore_tempo(st)
  for k = reaper.CountTempoTimeSigMarkers(0) - 1, 0, -1 do reaper.DeleteTempoTimeSigMarker(0, k) end
  if #st.tempo == 0 and st.bpm then reaper.SetCurrentBPM(0, st.bpm, false) end
  for _, m in ipairs(st.tempo) do
    reaper.SetTempoTimeSigMarker(0, -1, m.t, -1, -1, m.bpm, math.max(0, m.num or 0), math.max(0, m.den or 0), m.lin)
  end
end

local function restore_markers(st)
  local _, nm, nr = reaper.CountProjectMarkers(0)
  for k = nm + nr - 1, 0, -1 do
    local _, isrgn, _, _, _, num = reaper.EnumProjectMarkers3(0, k)
    reaper.DeleteProjectMarker(0, num, isrgn)
  end
  for _, m in ipairs(st.markers) do reaper.AddProjectMarker2(0, m.isrgn, m.pos, m.rend, m.name, m.num, m.color or 0) end
  for _, k in ipairs(ARR_KEYS) do reaper.SetProjExtState(0, "RMIM_ARR", k, (st.arr or {})[k] or "") end
  reaper.UpdateTimeline()
end

-- ------------------------------------------------------------------ what RMIM wrote last time (to notice user edits)
local function hash_values(...)
  local h = 5381
  for _, v in ipairs({ ... }) do h = (h * 33 + math.floor(v + 0.5)) % 2147483647 end
  return h
end

-- Order-independent content sum of a MIDI item: position, length, notes, controllers.
local function item_print(it)
  local take = reaper.GetActiveTake(it)
  if not take or not reaper.TakeIsMIDI(take) then return "" end
  local pos = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
  local q0 = reaper.TimeMap2_timeToQN(0, pos)
  local q1 = reaper.TimeMap2_timeToQN(0, pos + reaper.GetMediaItemInfo_Value(it, "D_LENGTH"))
  local sum = 0
  local _, nn, nc = reaper.MIDI_CountEvts(take)
  for k = 0, nn - 1 do
    local _, _, mute, s, e, ch, pitch, vel = reaper.MIDI_GetNote(take, k)
    sum = (sum + hash_values(s, e, ch, pitch, vel, mute and 1 or 0)) % 2147483647
  end
  for k = 0, (nc or 0) - 1 do
    local _, _, mute, t, msg, ch, a, b = reaper.MIDI_GetCC(take, k)
    sum = (sum + hash_values(t, msg, ch, a, b, mute and 1 or 0)) % 2147483647
  end
  return string.format("%d:%d:%d:%d:%d", math.floor(q0 * 960 + 0.5), math.floor(q1 * 960 + 0.5), nn, nc or 0, sum)
end

R.item_print = item_print

local function env_print(env)
  local s = {}
  for k = 0, reaper.CountEnvelopePoints(env) - 1 do
    local _, t, v = reaper.GetEnvelopePoint(env, k)
    s[#s + 1] = string.format("%.3f=%.4f", t, v)
  end
  return table.concat(s, ";")
end

local function item_ext(it, key) local _, v = reaper.GetSetMediaItemInfo_String(it, "P_EXT:" .. key, "", false); return v or "" end
local function track_ext(tr, key) local _, v = reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:" .. key, "", false); return v or "" end

-- Items written from the RMIM project. Takes made by other operations (quantized_…, audition…) are the user's.
local function owned_items(tr)
  local out = {}
  for i = 0, reaper.CountTrackMediaItems(tr) - 1 do
    local it = reaper.GetTrackMediaItem(tr, i)
    if item_ext(it, "rmim_clip"):sub(1, 5) == "clip_" then out[#out + 1] = it end
  end
  return out
end

local function edited_on(tr)
  local out = {}
  local _, tname = reaper.GetTrackName(tr)
  for _, it in ipairs(owned_items(tr)) do
    local fp = item_ext(it, "rmim_fp")
    if fp ~= item_print(it) then
      out[#out + 1] = string.format("%s @ %.2f s%s", tname, reaper.GetMediaItemInfo_Value(it, "D_POSITION"),
                                    fp == "" and " (written before 0.4.8, edits unknown)" or "")
    end
  end
  local env, fp = reaper.GetTrackEnvelopeByName(tr, "Volume"), track_ext(tr, "rmim_env_volume")
  if env and fp ~= "" and fp ~= env_print(env) then out[#out + 1] = tname .. " volume envelope" end
  return out
end

local function delete_all(tr, items) for _, it in ipairs(items) do reaper.DeleteTrackMediaItem(tr, it) end end

-- ------------------------------------------------------------------ whole-arrangement push (one undo point)
-- undo = { created = {guid}, updated = {{track, chunks, mute, volume_env, had_volume_env, env_ext, fx}}, timeline = {...} }
local function undo_push(undo)
  local created, updated, missing = {}, {}, 0
  for _, g in ipairs(undo.created or {}) do
    local ok, tr = pcall(find_track, g)
    if ok then created[#created + 1] = tr else missing = missing + 1 end
  end
  for _, u in ipairs(undo.updated or {}) do
    local ok, tr = pcall(find_track, u.track)
    if ok then updated[#updated + 1] = { tr = tr, u = u } else missing = missing + 1 end
  end
  if missing > 0 and #created + #updated == 0 then
    error("NOT_IN_ACTIVE_PROJECT: open the project tab this push went to, then undo again")
  end
  if undo.timeline then restore_tempo(undo.timeline) end
  for _, tr in ipairs(created) do reaper.DeleteTrack(tr) end
  for _, x in ipairs(updated) do
    local tr, u = x.tr, x.u
    delete_all(tr, owned_items(tr))
    for _, ch in ipairs(u.chunks or {}) do
      local it = reaper.AddMediaItemToTrack(tr)
      reaper.SetItemStateChunk(it, ch, false)
    end
    reaper.SetMediaTrackInfo_Value(tr, "B_MUTE", u.mute or 0)
    local env = reaper.GetTrackEnvelopeByName(tr, "Volume")
    if env and u.volume_env then reaper.SetEnvelopeStateChunk(env, u.volume_env, false)
    elseif env and u.env_written then reaper.DeleteEnvelopePointRange(env, -1, 1e9) end
    reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_env_volume", u.env_ext or "", true)
    if u.fx then
      for k = reaper.TrackFX_GetCount(tr) - 1, 0, -1 do if reaper.TrackFX_GetFXGUID(tr, k) == u.fx then reaper.TrackFX_Delete(tr, k) end end
    end
  end
  if undo.timeline then restore_markers(undo.timeline) end
  reaper.TrackList_AdjustWindows(false)
  reaper.UpdateArrange()
  return { deleted_tracks = #created, restored_tracks = #updated, missing_tracks = missing }
end

function R.undo_push() return undo_push(A.undo or {}) end

local function same_tempo(points, sigs)
  -- true when the project already has exactly this tempo map (then nothing on the timeline is touched)
  local st = R.timeline_state().tempo
  local sig = {}
  for _, s in ipairs(sigs or {}) do sig[string.format("%.6f", s.qn)] = s end
  if #st ~= #(points or {}) then return false end
  for i, p in ipairs(points) do
    local s, m = sig[string.format("%.6f", p.qn)], st[i]
    sig[string.format("%.6f", p.qn)] = nil
    if math.abs(reaper.TimeMap2_timeToQN(0, m.t) - p.qn) > 1e-4 or math.abs(m.bpm - p.bpm) > 1e-4 or (m.lin or false) ~= (p.linear or false)
      or (s and (m.num ~= s.num or m.den ~= s.den)) then return false end
  end
  return next(sig) == nil
end

function R.push_arrangement()
  -- args.new_tab, args.tempo = {points=..., sigs=...}, args.regions = {...}, args.region_prefix, args.overwrite_edited,
  -- args.tracks = {{rmim_id, name, color, mute, instrument, clips={{id,name,start_qn,length_qn,notes={{p,s,d,v,c}},cc,pb,pc,at}}, envelopes={...}}}
  -- Tracks of an earlier push (same rmim_id) are updated in place: RMIM clips are replaced, everything else stays.
  -- All or nothing: any error restores the previous content before it is reported.
  for _, t in ipairs(A.tracks or {}) do
    if t.instrument and fx_forbidden(t.instrument) then error("FX_NOT_ALLOWED: " .. t.instrument .. " (third-party VST3 only)") end
  end
  if A.new_tab then
    reaper.Main_OnCommand(41929, 0)
    if reaper.CountTracks(0) > 0 then error("NEW_TAB_NOT_EMPTY") end
  end
  proj() -- expect_project_path guard
  local saved = A
  local found, dups, edited = {}, {}, {}
  if not A.new_tab then
    for i = 0, reaper.CountTracks(0) - 1 do
      local tr = reaper.GetTrack(0, i)
      local id = track_ext(tr, "rmim_id")
      if id ~= "" then
        if found[id] then dups[#dups + 1] = { rmim_id = id, guid = guid_of_track(tr) } else found[id] = tr end
      end
    end
    for _, t in ipairs(A.tracks or {}) do
      if t.rmim_id and found[t.rmim_id] then for _, x in ipairs(edited_on(found[t.rmim_id])) do edited[#edited + 1] = x end end
    end
    if #edited > 0 and not A.overwrite_edited then
      error("USER_EDITED: changed in REAPER since the last push, nothing was written: " .. table.concat(edited, "; ", 1, math.min(#edited, 8)))
    end
  end
  local undo = { created = {}, updated = {}, timeline = R.timeline_state() }
  local result = { tracks = {}, regions = {}, duplicates = dups, overwritten_edits = edited, undo = undo }

  local function apply()
    if saved.tempo and not same_tempo(saved.tempo.points, saved.tempo.sigs) then
      A = { points = saved.tempo.points, sigs = saved.tempo.sigs }
      R.set_tempo_map()
      A = saved
    end
    for _, t in ipairs(saved.tracks or {}) do
      local tr = t.rmim_id and found[t.rmim_id]
      local tinfo = { rmim_id = t.rmim_id, name = t.name, clips = {}, action = tr and "updated" or "created" }
      local u
      if tr then
        local env = reaper.GetTrackEnvelopeByName(tr, "Volume")
        u = { track = guid_of_track(tr), chunks = {}, mute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE"), env_ext = track_ext(tr, "rmim_env_volume") }
        if env then local _, ch = reaper.GetEnvelopeStateChunk(env, "", false); u.volume_env = ch end
        local old = owned_items(tr)
        for _, it in ipairs(old) do local _, ch = reaper.GetItemStateChunk(it, "", false); u.chunks[#u.chunks + 1] = ch end
        undo.updated[#undo.updated + 1] = u
        delete_all(tr, old)
      else
        local idx = reaper.CountTracks(0)
        reaper.InsertTrackAtIndex(idx, true)
        tr = reaper.GetTrack(0, idx)
        undo.created[#undo.created + 1] = guid_of_track(tr)
        reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", t.name, true)
        if t.color then reaper.SetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR", hex2rgb(t.color)) end
        if t.rmim_id then reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_id", t.rmim_id, true) end
      end
      if t.mute then reaper.SetMediaTrackInfo_Value(tr, "B_MUTE", 1) end
      local g = guid_of_track(tr)
      tinfo.guid = g
      if t.instrument then
        local fxi, nm = reaper.TrackFX_GetInstrument(tr), nil
        if fxi < 0 then
          fxi, nm = add_fx(tr, t.instrument, false, -1000)
          if fxi and u then u.fx = reaper.TrackFX_GetFXGUID(tr, fxi) end
        else
          nm = ({ reaper.TrackFX_GetFXName(tr, fxi, "") })[2]
        end
        tinfo.instrument = fxi and { index = fxi, guid = reaper.TrackFX_GetFXGUID(tr, fxi), name = nm } or { error = nm }
      end
      for _, c in ipairs(t.clips or {}) do
        A = { track = g, start_qn = c.start_qn, length_qn = c.length_qn, notes = c.notes, cc = c.cc, pb = c.pb, pc = c.pc, at = c.at,
              name = c.name, rmim_clip_id = c.id }
        local r = R.insert_clip()
        A = saved
        r.id = c.id
        tinfo.clips[#tinfo.clips + 1] = r
      end
      for _, e in ipairs(t.envelopes or {}) do
        if u then u.env_written = true end
        A = { track = g, target = e.target, points = e.points, clear = true, value_is_gain = e.value_is_gain }
        local ok, r = pcall(R.write_envelope)
        A = saved
        tinfo.envelopes = tinfo.envelopes or {}
        tinfo.envelopes[#tinfo.envelopes + 1] = ok and { name = r.envelope, points = #r.points } or { error = tostring(r) }
        local env = ok and e.target == "volume" and reaper.GetTrackEnvelopeByName(tr, "Volume")
        if env then reaper.GetSetMediaTrackInfo_String(tr, "P_EXT:rmim_env_volume", env_print(env), true) end
      end
      result.tracks[#result.tracks + 1] = tinfo
    end
    if saved.regions then
      A = { regions = saved.regions, clear_prefix = saved.region_prefix }
      result.regions = R.set_regions().added
      A = saved
    end
  end

  local ok, err = pcall(apply)
  A = saved
  if not ok then
    local undone, why = pcall(undo_push, undo)
    error(tostring(err) .. (undone and " (previous content restored)" or " (RESTORE FAILED: " .. tostring(why) .. ")"), 0)
  end
  reaper.TrackList_AdjustWindows(false)
  reaper.UpdateArrange()
  return result
end

-- ------------------------------------------------------------------ can the tracks be heard? (static check, no audio)
function R.track_health()
  -- every track with an rmim_id: notes, channels, instrument state, mute, volume, routing
  local out = {}
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local id = track_ext(tr, "rmim_id")
    if id ~= "" then
      local h = { rmim_id = id, guid = guid_of_track(tr), notes = 0, muted_items = 0, channels = {}, midi_sends = 0 }
      _, h.name = reaper.GetTrackName(tr)
      h.items = reaper.CountTrackMediaItems(tr)
      local seen = {}
      for k = 0, h.items - 1 do
        local it = reaper.GetTrackMediaItem(tr, k)
        local take = reaper.GetActiveTake(it)
        if (reaper.GetMediaItemInfo_Value(it, "B_MUTE") or 0) == 1 then h.muted_items = h.muted_items + 1
        elseif take and reaper.TakeIsMIDI(take) then
          local _, nn = reaper.MIDI_CountEvts(take)
          for n = 0, nn - 1 do
            local _, _, mute, _, _, ch = reaper.MIDI_GetNote(take, n)
            if not mute then
              h.notes = h.notes + 1
              if not seen[ch] then seen[ch] = true; h.channels[#h.channels + 1] = ch end
            end
          end
        end
      end
      table.sort(h.channels)
      h.mute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE") == 1
      h.volume = reaper.GetMediaTrackInfo_Value(tr, "D_VOL")
      h.main_send = reaper.GetMediaTrackInfo_Value(tr, "B_MAINSEND") ~= 0
      h.solo = reaper.GetMediaTrackInfo_Value(tr, "I_SOLO") ~= 0
      local up = reaper.GetParentTrack(tr)
      while up do
        if reaper.GetMediaTrackInfo_Value(up, "B_MUTE") == 1 then h.parent_mute = true end
        if reaper.GetMediaTrackInfo_Value(up, "I_SOLO") ~= 0 then h.solo = true end
        up = reaper.GetParentTrack(up)
      end
      h.sends = reaper.GetTrackNumSends(tr, 0)
      for s = 0, h.sends - 1 do
        local flags = math.floor(reaper.GetTrackSendInfo_Value(tr, 0, s, "I_MIDIFLAGS"))
        if flags & 31 ~= 31 and reaper.GetTrackSendInfo_Value(tr, 0, s, "B_MUTE") == 0 then h.midi_sends = h.midi_sends + 1 end
      end
      local fx = reaper.TrackFX_GetInstrument(tr)
      if fx >= 0 then
        local _, nm = reaper.TrackFX_GetFXName(tr, fx, "")
        h.instrument = { name = nm, enabled = reaper.TrackFX_GetEnabled(tr, fx), offline = reaper.TrackFX_GetOffline(tr, fx) }
      end
      out[#out + 1] = h
    end
  end
  return { tracks = out, any_solo = reaper.AnyTrackSolo(0) }
end

-- ------------------------------------------------------------------ compensation (rollback) helpers
function R.delete_tracks()
  local out, missing = {}, {}
  for _, g in ipairs(A.guids or {}) do
    local ok, tr = pcall(find_track, g)
    if ok and tr then reaper.DeleteTrack(tr); out[#out + 1] = g else missing[#missing + 1] = g end
  end
  if #out == 0 and #missing > 0 then error("NOT_IN_ACTIVE_PROJECT: none of these tracks is in the active project tab") end
  return { deleted = out, missing = missing }
end

function R.delete_clips()
  -- args.track, args.clip_ids = {...}
  local tr = find_track(A.track)
  local want = {}
  for _, c in ipairs(A.clip_ids or {}) do want[c] = true end
  local n = 0
  for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do
    local it = reaper.GetTrackMediaItem(tr, i)
    local _, cid = reaper.GetSetMediaItemInfo_String(it, "P_EXT:rmim_clip", "", false)
    if want[cid] then reaper.DeleteTrackMediaItem(tr, it); n = n + 1 end
  end
  return { deleted = n }
end

-- ------------------------------------------------------------------ arranger (REAPER analog of Cubase Arranger Track)
-- Parts = project regions whose numbers are listed in project ext state RMIM_ARR/parts (timeline order).
-- Chain = SWS Region Playlist "Arranger Chain 1" (+ copy in RMIM_ARR/chain as "num:count,...").
-- Part edits move ALL content of a part (items on every track, track/master envelope points, markers/regions).
local ARR = "RMIM_ARR"
local EPS = 1e-7

local function hexof(c)
  if not c or c == 0 then return nil end
  local r, g, b = reaper.ColorFromNative(c & 0xFFFFFF)
  return string.format("#%02X%02X%02X", r, g, b)
end

local function markers_all()
  local out = {}
  local _, nm, nr = reaper.CountProjectMarkers(0)
  for k = 0, nm + nr - 1 do
    local _, isrgn, pos, rend, name, num, color = reaper.EnumProjectMarkers3(0, k)
    out[#out + 1] = { isrgn = isrgn, pos = pos, rend = rend, name = name, num = num, color = color }
  end
  return out
end

local function ext_list(key)
  local _, s = reaper.GetProjExtState(0, ARR, key)
  local t = {}
  for x in (s or ""):gmatch("[^,]+") do t[#t + 1] = x end
  return t
end
local function ext_set(key, t) reaper.SetProjExtState(0, ARR, key, table.concat(t, ",")) end

local function part_regions()
  local want = {}
  for _, x in ipairs(ext_list("parts")) do want[tonumber(x)] = true end
  local out = {}
  for _, m in ipairs(markers_all()) do if m.isrgn and want[m.num] then out[#out + 1] = m end end
  table.sort(out, function(a, b) return a.pos < b.pos end)
  return out
end

local function bar_of(t)
  local _, meas = reaper.TimeMap2_timeToBeats(0, t)
  return math.floor(meas + 0.5) + 1
end

local function chain_get()
  local out = {}
  for _, x in ipairs(ext_list("chain")) do
    local n, c = x:match("^(%d+):(%-?%d+)$")
    if n then out[#out + 1] = { num = tonumber(n), count = tonumber(c) } end
  end
  return out
end
local function chain_set(ch)
  local t = {}
  for _, e in ipairs(ch) do t[#t + 1] = e.num .. ":" .. (e.count or 1) end
  ext_set("chain", t)
end

function R.arranger_list()
  local parts = {}
  for i, m in ipairs(part_regions()) do
    parts[#parts + 1] = { index = i, id = m.num, name = m.name, color = hexof(m.color), start = m.pos, ["end"] = m.rend,
                          start_qn = reaper.TimeMap2_timeToQN(0, m.pos), end_qn = reaper.TimeMap2_timeToQN(0, m.rend),
                          start_bar = bar_of(m.pos), end_bar = bar_of(m.rend) - 1 }
  end
  local _, chain_name = reaper.GetProjExtState(0, ARR, "chain_name")
  return { parts = parts, chain = chain_get(), chain_name = chain_name ~= "" and chain_name or nil,
           sws = reaper.APIExists("SNM_GetIntConfigVar") }
end

function R.arranger_set()
  -- args.parts = {{name, start_qn, end_qn, color}}, args.chain = {{part=<1-based index>, count=1}} (default: all once)
  for _, x in ipairs(ext_list("parts")) do reaper.DeleteProjectMarker(0, tonumber(x), true) end
  local nums = {}
  for _, p in ipairs(A.parts or {}) do
    local s, e = reaper.TimeMap2_QNToTime(0, p.start_qn), reaper.TimeMap2_QNToTime(0, p.end_qn)
    nums[#nums + 1] = reaper.AddProjectMarker2(0, true, s, e, p.name, -1, p.color and hex2rgb(p.color) or 0)
  end
  ext_set("parts", nums)
  local ch = {}
  if A.chain and #A.chain > 0 then
    for _, c in ipairs(A.chain) do
      if not nums[c.part] then error("BAD_CHAIN_PART: " .. tostring(c.part)) end
      ch[#ch + 1] = { num = nums[c.part], count = c.count or 1 }
    end
  else
    for _, n in ipairs(nums) do ch[#ch + 1] = { num = n, count = 1 } end
  end
  chain_set(ch)
  reaper.SetProjExtState(0, ARR, "chain_name", A.chain_name or "Arranger Chain 1")
  reaper.UpdateTimeline()
  return R.arranger_list()
end

function R.arranger_set_chain()
  -- args.chain = {{id=<region number>|part=<index>, count=1}}
  local parts = part_regions()
  local ch = {}
  for _, c in ipairs(A.chain or {}) do
    local num = c.id or (parts[c.part] and parts[c.part].num)
    if not num then error("BAD_CHAIN_PART: " .. tostring(c.part or c.id)) end
    ch[#ch + 1] = { num = num, count = c.count or 1 }
  end
  chain_set(ch)
  return R.arranger_list()
end

-- ---- structural helpers (constant tempo only) ----
local function all_tracks()
  local t = { reaper.GetMasterTrack(0) }
  for i = 0, reaper.CountTracks(0) - 1 do t[#t + 1] = reaper.GetTrack(0, i) end
  return t
end

local function each_env(fn)
  for _, tr in ipairs(all_tracks()) do
    for e = 0, reaper.CountTrackEnvelopes(tr) - 1 do fn(reaper.GetTrackEnvelope(tr, e)) end
  end
end

local function env_val(env, t)
  local _, v = reaper.Envelope_Evaluate(env, t, 48000, 1)
  return v
end

local function check_structural(ranges)
  for k = 0, reaper.CountTempoTimeSigMarkers(0) - 1 do
    local _, tpos = reaper.GetTempoTimeSigMarker(0, k)
    if tpos > EPS then error("TEMPO_MAP_NOT_CONSTANT: part edits need one tempo/meter at project start") end
  end
  each_env(function(env)
    for ai = 0, reaper.CountAutomationItems(env) - 1 do
      local p = reaper.GetSetAutomationItemInfo(env, ai, "D_POSITION", 0, false)
      local l = reaper.GetSetAutomationItemInfo(env, ai, "D_LENGTH", 0, false)
      for _, r in ipairs(ranges) do
        if p < r[2] - EPS and p + l > r[1] + EPS then error("AUTOMATION_ITEMS_IN_PART: not supported, glue them first") end
      end
    end
  end)
end

local function all_items()
  -- collected first: REAPER may re-sort a track's items while positions change
  local out = {}
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    for k = 0, reaper.CountTrackMediaItems(tr) - 1 do out[#out + 1] = { tr = tr, it = reaper.GetTrackMediaItem(tr, k) } end
  end
  return out
end

local function split_all(t)
  for _, e in ipairs(all_items()) do
    local pos, len = reaper.GetMediaItemInfo_Value(e.it, "D_POSITION"), reaper.GetMediaItemInfo_Value(e.it, "D_LENGTH")
    if pos < t - EPS and pos + len > t + EPS then reaper.SplitMediaItem(e.it, t) end
  end
end

local function items_in(a, b)
  local out = {}
  for _, e in ipairs(all_items()) do
    local pos = reaper.GetMediaItemInfo_Value(e.it, "D_POSITION")
    if pos >= a - EPS and pos < b - EPS then out[#out + 1] = { tr = e.tr, it = e.it, pos = pos } end
  end
  return out
end

local function shift_after(t, d)
  -- items, envelope points, automation items, markers/regions at or after t move by d; regions spanning t stretch
  for _, e in ipairs(all_items()) do
    local pos = reaper.GetMediaItemInfo_Value(e.it, "D_POSITION")
    if pos >= t - EPS then reaper.SetMediaItemInfo_Value(e.it, "D_POSITION", pos + d) end
  end
  each_env(function(env)
    for k = 0, reaper.CountEnvelopePoints(env) - 1 do
      local _, pt = reaper.GetEnvelopePoint(env, k)
      if pt >= t - EPS then reaper.SetEnvelopePoint(env, k, pt + d, nil, nil, nil, nil, true) end
    end
    reaper.Envelope_SortPoints(env)
    for ai = 0, reaper.CountAutomationItems(env) - 1 do
      local p = reaper.GetSetAutomationItemInfo(env, ai, "D_POSITION", 0, false)
      if p >= t - EPS then reaper.GetSetAutomationItemInfo(env, ai, "D_POSITION", p + d, true) end
    end
  end)
  for _, m in ipairs(markers_all()) do
    if m.pos >= t - EPS then
      reaper.SetProjectMarker3(0, m.num, m.isrgn, m.pos + d, m.isrgn and m.rend + d or 0, m.name, m.color)
    elseif m.isrgn and m.rend > t + EPS then
      reaper.SetProjectMarker3(0, m.num, true, m.pos, m.rend + d, m.name, m.color)
    end
  end
end

local function insert_gap(t, L, hold)
  split_all(t)
  local held = {}
  each_env(function(env) held[#held + 1] = { env, env_val(env, t) } end)
  for _, h in ipairs(held) do reaper.InsertEnvelopePoint(h[1], t, h[2], 0, 0, false, true); reaper.Envelope_SortPoints(h[1]) end
  shift_after(t, L)
  if hold then
    for _, h in ipairs(held) do reaper.InsertEnvelopePoint(h[1], t, h[2], 0, 0, false, true); reaper.Envelope_SortPoints(h[1]) end
  end
end

local function new_guids(chunk)
  return (chunk:gsub("{%x+%-%x+%-%x+%-%x+%-%x+}", function() return reaper.genGuid("") end))
end

local function copy_range(a, b, to)
  local n = 0
  for _, e in ipairs(items_in(a, b)) do
    local _, chunk = reaper.GetItemStateChunk(e.it, "", false)
    local _, cid = reaper.GetSetMediaItemInfo_String(e.it, "P_EXT:rmim_clip", "", false)
    local it = reaper.AddMediaItemToTrack(e.tr)
    reaper.SetItemStateChunk(it, new_guids(chunk), false)
    reaper.SetMediaItemInfo_Value(it, "D_POSITION", e.pos - a + to)
    if cid and cid ~= "" then reaper.GetSetMediaItemInfo_String(it, "P_EXT:rmim_clip", cid .. "@" .. string.format("%.3f", to), true) end
    n = n + 1
  end
  each_env(function(env)
    local pts = {}
    for k = 0, reaper.CountEnvelopePoints(env) - 1 do
      local _, pt, v, sh, ten = reaper.GetEnvelopePoint(env, k)
      if pt > a + EPS and pt < b - EPS then pts[#pts + 1] = { pt - a + to, v, sh, ten } end
    end
    pts[#pts + 1] = { to, env_val(env, a), 0, 0 }
    pts[#pts + 1] = { to + (b - a) - 1e-4, env_val(env, b - 1e-4), 0, 0 }
    for _, p in ipairs(pts) do reaper.InsertEnvelopePoint(env, p[1], p[2], p[3], p[4], false, true) end
    reaper.Envelope_SortPoints(env)
  end)
  return n
end

local function delete_range(a, b)
  split_all(a); split_all(b)
  local n = 0
  for _, e in ipairs(items_in(a, b)) do reaper.DeleteTrackMediaItem(e.tr, e.it); n = n + 1 end
  each_env(function(env)
    local va, vb = env_val(env, a - 1e-4), env_val(env, b)
    reaper.InsertEnvelopePoint(env, a - 1e-4, va, 0, 0, false, true)
    reaper.InsertEnvelopePoint(env, b, vb, 0, 0, false, true)
    reaper.Envelope_SortPoints(env)
    reaper.DeleteEnvelopePointRange(env, a - EPS, b - 1e-6)
  end)
  for _, m in ipairs(markers_all()) do
    if not m.isrgn and m.pos >= a - EPS and m.pos < b - EPS then reaper.DeleteProjectMarker(0, m.num, false)
    elseif m.isrgn and m.pos >= a - EPS and m.rend <= b + EPS then reaper.DeleteProjectMarker(0, m.num, true)
    elseif m.isrgn and m.pos < a - EPS and m.rend > a + EPS and m.rend <= b + EPS then reaper.SetProjectMarker3(0, m.num, true, m.pos, a, m.name, m.color)
    elseif m.isrgn and m.pos >= a - EPS and m.pos < b - EPS then reaper.SetProjectMarker3(0, m.num, true, b, m.rend, m.name, m.color) end
  end
  shift_after(b, -(b - a))
  return n
end

local function find_part(ref)
  for i, m in ipairs(part_regions()) do
    if m.num == ref or m.name == ref or (type(ref) == "string" and m.name:match("^" .. ref:gsub("%p", "%%%0") .. "%s")) then return m, i end
  end
  error("NO_PART: " .. tostring(ref))
end

local function dest_time(to)
  if to == nil or to == "end" then
    local ps = part_regions()
    return ps[#ps].rend
  end
  return (find_part(to)).pos
end

local function replace_part_num(old, new)
  local nums = {}
  for _, x in ipairs(ext_list("parts")) do
    local n = tonumber(x)
    if n == old then if new then nums[#nums + 1] = new end else nums[#nums + 1] = n end
  end
  ext_set("parts", nums)
  local ch = {}
  for _, e in ipairs(chain_get()) do
    if e.num == old then if new then ch[#ch + 1] = { num = new, count = e.count } end else ch[#ch + 1] = e end
  end
  chain_set(ch)
end

local function duplicate_part(src, to_t)
  local a, b = src.pos, src.rend
  local L = b - a
  insert_gap(to_t, L, false)
  if a >= to_t - EPS then a, b = a + L, b + L end
  split_all(a); split_all(b)
  local n = copy_range(a, b, to_t)
  local num = reaper.AddProjectMarker2(0, true, to_t, to_t + L, src.name, -1, src.color)
  local nums = ext_list("parts"); nums[#nums + 1] = num; ext_set("parts", nums)
  return num, n, a, b
end

function R.arranger_edit()
  -- args.edit = duplicate | delete | move | reorder ; args.part = id or name ("C" or "C Theme"); args.to = id/name/"end"
  -- args.order = {"A","C","B","D"} for reorder. One undo point (daemon block).
  reaper.PreventUIRefresh(1)
  local ok, res = pcall(function()
    local ps = part_regions()
    if #ps == 0 then error("NO_ARRANGER: run arranger_set first") end
    local ranges = {}
    for _, m in ipairs(ps) do ranges[#ranges + 1] = { m.pos, m.rend } end
    check_structural(ranges)
    local log = {}
    if A.edit == "duplicate" then
      local src = find_part(A.part)
      local num, n = duplicate_part(src, dest_time(A.to or "end"))
      log[#log + 1] = { edit = "duplicate", part = src.name, new_id = num, items = n }
    elseif A.edit == "delete" then
      local src = find_part(A.part)
      local num = src.num
      local n = delete_range(src.pos, src.rend)
      replace_part_num(num, nil)
      log[#log + 1] = { edit = "delete", part = src.name, items = n }
    elseif A.edit == "move" or A.edit == "reorder" then
      local moves = {}
      if A.edit == "move" then moves[1] = { A.part, A.to or "end" }
      else
        -- build the target order step by step: put order[i] before the part currently at position i
        for i, ref in ipairs(A.order or {}) do moves[#moves + 1] = { ref, i } end
      end
      for _, mv in ipairs(moves) do
        local src = find_part(mv[1])
        local to_t
        if type(mv[2]) == "number" then
          local cur = part_regions()
          if cur[mv[2]] and cur[mv[2]].num == src.num then to_t = nil else to_t = cur[mv[2]] and cur[mv[2]].pos end
        else to_t = dest_time(mv[2]) end
        if to_t and math.abs(to_t - src.pos) > EPS and math.abs(to_t - src.rend) > EPS then
          local old = src.num
          local num, n, a, b = duplicate_part(src, to_t)
          delete_range(a, b)
          replace_part_num(old, num)
          log[#log + 1] = { edit = "move", part = src.name, items = n }
        end
      end
    else
      error("BAD_EDIT: " .. tostring(A.edit))
    end
    return log
  end)
  reaper.PreventUIRefresh(-1)
  reaper.UpdateArrange(); reaper.UpdateTimeline()
  if not ok then error(res) end
  local out = R.arranger_list()
  out.log = res
  return out
end

-- ------------------------------------------------------------------ colours (tracks -> mixer strips, items by part)
local function rgb2hsl(r, g, b)
  r, g, b = r / 255, g / 255, b / 255
  local mx, mn = math.max(r, g, b), math.min(r, g, b)
  local l = (mx + mn) / 2
  if mx == mn then return 0, 0, l end
  local d = mx - mn
  local s = l > 0.5 and d / (2 - mx - mn) or d / (mx + mn)
  local h
  if mx == r then h = (g - b) / d + (g < b and 6 or 0) elseif mx == g then h = (b - r) / d + 2 else h = (r - g) / d + 4 end
  return h / 6, s, l
end
local function hue2rgb(p, q, t)
  if t < 0 then t = t + 1 end
  if t > 1 then t = t - 1 end
  if t < 1 / 6 then return p + (q - p) * 6 * t end
  if t < 1 / 2 then return q end
  if t < 2 / 3 then return p + (q - p) * (2 / 3 - t) * 6 end
  return p
end
local function shade_native(c, f)
  local r, g, b = reaper.ColorFromNative(c & 0xFFFFFF)
  local h, s, l = rgb2hsl(r, g, b)
  l = math.max(0.08, math.min(0.82, l * f))
  local q = l < 0.5 and l * (1 + s) or l + s - l * s
  local p = 2 * l - q
  local R_, G_, B_ = hue2rgb(p, q, h + 1 / 3), hue2rgb(p, q, h), hue2rgb(p, q, h - 1 / 3)
  return reaper.ColorToNative(math.floor(R_ * 255 + 0.5), math.floor(G_ * 255 + 0.5), math.floor(B_ * 255 + 0.5)) | 0x1000000
end

function R.colorize()
  -- args.tracks = {{track=<guid|rmim:id>, color="#RRGGBB"}}, args.item_shades = {1.0, 1.22, ...} per part (timeline order)
  -- args.items = true to colour items; returns a read-back for verification
  local out = { tracks = {}, items = 0, mismatches = {} }
  for _, t in ipairs(A.tracks or {}) do
    local tr = find_track(t.track)
    local want = hex2rgb(t.color)
    reaper.SetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR", want)
    local got = math.floor(reaper.GetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR"))
    out.tracks[#out.tracks + 1] = { track = guid_of_track(tr), color = hexof(got) }
    if got ~= want then out.mismatches[#out.mismatches + 1] = guid_of_track(tr) end
  end
  if A.items then
    local only -- args.item_tracks: limit cutting and shading to these tracks
    if A.item_tracks then only = {}; for _, g in ipairs(A.item_tracks) do only[g] = true end end
    local parts = part_regions()
    if A.split_midi ~= false and #parts > 1 then
      -- RMIM rule: MIDI items are cut at the arranger part boundaries (audio is left alone)
      local cuts = 0
      for _, m in ipairs(parts) do
        for _, t in ipairs({ m.pos, m.rend }) do
          for _, e in ipairs(all_items()) do
            local it = e.it
            local take = reaper.GetActiveTake(it)
            local pos, len = reaper.GetMediaItemInfo_Value(it, "D_POSITION"), reaper.GetMediaItemInfo_Value(it, "D_LENGTH")
            if (not only or only[guid_of_track(e.tr)]) and take and reaper.TakeIsMIDI(take) and pos < t - EPS and pos + len > t + EPS then
              reaper.SplitMediaItem(it, t); cuts = cuts + 1
            end
          end
        end
      end
      out.midi_cuts = cuts
    end
    local shades = A.item_shades or { 1.0 }
    for i = 0, reaper.CountTracks(0) - 1 do
      local tr = reaper.GetTrack(0, i)
      local tc = math.floor(reaper.GetMediaTrackInfo_Value(tr, "I_CUSTOMCOLOR"))
      if tc ~= 0 and (not only or only[guid_of_track(tr)]) then
        for k = 0, reaper.CountTrackMediaItems(tr) - 1 do
          local it = reaper.GetTrackMediaItem(tr, k)
          local pos = reaper.GetMediaItemInfo_Value(it, "D_POSITION")
          local pi = 1
          for j, m in ipairs(parts) do if pos >= m.pos - EPS and pos < m.rend - EPS then pi = j end end
          local f = shades[((pi - 1) % #shades) + 1]
          reaper.SetMediaItemInfo_Value(it, "I_CUSTOMCOLOR", shade_native(tc, f))
          out.items = out.items + 1
        end
      end
    end
  end
  reaper.UpdateArrange()
  reaper.TrackList_AdjustWindows(false)
  return out
end

-- ------------------------------------------------------------------ SWS
local function enum_actions(section, fn)
  if reaper.APIExists("CF_EnumerateActions") then
    local i = 0
    while true do
      local cmd, name = reaper.CF_EnumerateActions(section, i, "")
      if not cmd or cmd == 0 then break end
      if fn(cmd, name) then return end
      i = i + 1
    end
    return true
  elseif reaper.APIExists("kbd_enumerateActions") then
    local i = 0
    while true do
      local cmd, name = reaper.kbd_enumerateActions(section, i)
      if not cmd or cmd == 0 then break end
      if fn(cmd, name) then return end
      i = i + 1
    end
    return true
  end
  return false
end

function R.sws_info()
  -- SWS presence/version and actions whose names contain args.patterns (default: Region Playlist); nothing is invented
  local out = { sws = reaper.APIExists("SNM_GetIntConfigVar"), version = nil, actions = {} }
  if reaper.APIExists("CF_GetSWSVersion") then out.version = reaper.CF_GetSWSVersion("") end
  local pats = A.patterns or { "Region Playlist", "region playlist" }
  out.enumerated = enum_actions(0, function(cmd, name)
    for _, p in ipairs(pats) do
      if name:find(p, 1, true) then
        out.actions[#out.actions + 1] = { cmd = cmd, named = reaper.ReverseNamedCommandLookup(cmd), name = name }
        break
      end
    end
    return #out.actions >= (A.limit or 200)
  end)
  return out
end

function R.run_action_by_name()
  -- args.name = exact action name (Main section) as shown in the Actions list
  local found
  enum_actions(0, function(cmd, name) if name == A.name then found = cmd; return true end end)
  if not found then error("NO_ACTION: " .. tostring(A.name)) end
  reaper.Main_OnCommand(found, 0)
  return { ran = A.name, cmd = found, named = reaper.ReverseNamedCommandLookup(found) }
end

local function read_file(path)
  local f = io.open(path, "rb"); if not f then error("READ_FAIL: " .. path) end
  local s = f:read("*a"); f:close(); return s
end

local function playlist_block(name, chain, active)
  -- SWS keeps its playlists inside the project's <EXTENSIONS> block (checked in a project saved by SWS 2.14)
  local L = { "    <S&M_RGN_PLAYLIST \"" .. name .. "\"" .. (active and " 1" or "") }
  for _, e in ipairs(chain) do L[#L + 1] = "      " .. tostring(0x40000000 | e.num) .. " " .. tostring(e.count or 1) end
  L[#L + 1] = "    >"
  return L
end

local function insert_into_extensions(lines, block)
  for i, ln in ipairs(lines) do
    if ln == "  <EXTENSIONS" then
      for j = #block, 1, -1 do table.insert(lines, i + 1, block[j]) end
      return lines
    end
  end
  if lines[#lines] ~= ">" then error("UNEXPECTED_RPP_END") end
  table.remove(lines)
  lines[#lines + 1] = "  <EXTENSIONS"
  for _, l in ipairs(block) do lines[#lines + 1] = l end
  lines[#lines + 1] = "  >"
  lines[#lines + 1] = ">"
  return lines
end

local function strip_playlist(lines, name)
  local out, skip = {}, false
  for _, ln in ipairs(lines) do
    if not skip and ln:match("^%s*<S&M_RGN_PLAYLIST") and ln:find("\"" .. name .. "\"", 1, true) then skip = true
    elseif skip then if ln:match("^%s*>%s*$") then skip = false end
    else out[#out + 1] = ln end
  end
  return out
end

local function find_playlist(text, name)
  local lines, cur = {}, nil
  for ln in text:gmatch("[^\r\n]+") do
    if not cur and ln:match("^%s*<S&M_RGN_PLAYLIST") and ln:find("\"" .. name .. "\"", 1, true) then cur = {}
    elseif cur then
      if ln:match("^%s*>%s*$") then return cur end
      local id, c = ln:match("^%s*(%d+)%s+(%-?%d+)%s*$")
      if id then cur[#cur + 1] = { id = tonumber(id), count = tonumber(c) } end
    end
  end
  return nil
end

function R.sws_region_playlist()
  -- Writes the RMIM chain as SWS Region Playlist into the <EXTENSIONS> block of the saved RMIM project, reopens it so
  -- SWS reads it, saves, and compares the chunk SWS wrote back (a kept chunk = parsed by SWS). stage="verify" only
  -- saves and compares. (reaper.defer is not available inside reaper-daemon run_script.)
  if not reaper.APIExists("SNM_GetIntConfigVar") then error("NO_SWS") end
  if #ext_list("parts") == 0 then error("NO_ARRANGER: run arranger_set first (only RMIM arranger projects are edited)") end
  local _, fn = reaper.EnumProjects(-1, "")
  if not fn or fn == "" then error("PROJECT_NOT_SAVED: save the project first") end
  local name = A.name or "Arranger Chain 1"
  local chain = chain_get()
  if #chain == 0 then error("EMPTY_CHAIN") end
  local function verify()
    local back = find_playlist(read_file(fn), name) or {}
    local okv = #back == #chain
    for i, e in ipairs(chain) do
      if not back[i] or back[i].id ~= (0x40000000 | e.num) or back[i].count ~= (e.count or 1) then okv = false end
    end
    return okv, back
  end
  if A.stage == "verify" then
    reaper.Main_SaveProject(0, false)
    local okv, back = verify()
    return { playlist = name, items = #chain, verified = okv, read_back = back, project = fn }
  end
  reaper.Main_SaveProject(0, false)
  local text = read_file(fn)
  local nl = text:find("\r\n", 1, true) and "\r\n" or "\n"
  local lines = {}
  for ln in (text .. nl):gmatch("(.-)" .. nl) do lines[#lines + 1] = ln end
  while #lines > 0 and lines[#lines] == "" do table.remove(lines) end
  lines = strip_playlist(lines, name)
  lines = insert_into_extensions(lines, playlist_block(name, chain, true))
  local f = io.open(fn, "wb"); f:write(table.concat(lines, nl) .. nl); f:close()
  if A.reload == false then return { playlist = name, items = #chain, written = true, reload = "skipped", project = fn } end
  reaper.Main_openProject(fn)
  reaper.Main_SaveProject(0, false)
  local okv, back = verify()
  return { playlist = name, items = #chain, written = true, verified = okv, read_back = back, project = fn }
end

-- ------------------------------------------------------------------ dispatch
local op = A.op
if not op or op == "item_print" or not R[op] then error("UNKNOWN_OP: " .. tostring(op)) end
return R[op]()
