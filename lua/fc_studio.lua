-- FROZEN CATHEDRAL studio operations for REAPER (run through reaper-daemon run_script: path = this file, args = {op=...}).
-- Safety: every op except mark_scratch refuses to run unless the ACTIVE project carries the project ext-state
-- FC/role == args.role (set by mark_scratch on an unsaved tab, or by build_template on the template it creates).
-- The user's own projects never carry this marker, so they cannot be modified by these ops.

local A = args or {}
local R = {}

local function role_ok()
  local _, role = reaper.GetProjExtState(0, "FC", "role")
  if (A.role or "") == "" or role ~= A.role then
    local _, fn = reaper.EnumProjects(-1, "")
    error("FC_GUARD: active project '" .. tostring(fn) .. "' has FC/role='" .. tostring(role) .. "', expected '" .. tostring(A.role) .. "'")
  end
  if A.expect_path then
    local _, fn = reaper.EnumProjects(-1, "")
    if fn:lower() ~= A.expect_path:lower() then error("FC_GUARD: active project is '" .. fn .. "', expected '" .. A.expect_path .. "'") end
  end
  return 0
end

local function find_track_by_name(name)
  if name == "__MASTER__" then return reaper.GetMasterTrack(0), -1 end
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local _, n = reaper.GetTrackName(tr)
    if n == name then return tr, i end
  end
  return nil
end

local function fx_param_index(tr, fx, needle)
  needle = needle:lower()
  for k = 0, reaper.TrackFX_GetNumParams(tr, fx) - 1 do
    local _, pn = reaper.TrackFX_GetParamName(tr, fx, k, "")
    if pn:lower() == needle then return k, pn end
  end
  for k = 0, reaper.TrackFX_GetNumParams(tr, fx) - 1 do
    local _, pn = reaper.TrackFX_GetParamName(tr, fx, k, "")
    if pn:lower():find(needle, 1, true) then return k, pn end
  end
  return nil
end

-- set params by (case-insensitive) name; value = {v=normalized} or {d=display-target via binary search} or plain number (raw)
local function set_params(tr, fx, map)
  local rep = {}
  for name, val in pairs(map) do
    local k, pn = fx_param_index(tr, fx, name)
    if not k then rep[name] = "NOT_FOUND"
    else
      if type(val) == "table" and val.disp then
        -- binary search the normalized value whose displayed number reaches val.disp (display must be monotonic increasing)
        local lo, hi = 0.0, 1.0
        for _ = 1, 40 do
          local mid = (lo + hi) / 2
          reaper.TrackFX_SetParamNormalized(tr, fx, k, mid)
          local _, d = reaper.TrackFX_GetFormattedParamValue(tr, fx, k, "")
          local ns, suf = (d or ""):match("([-%d%.]+)%s*([kK]?)")
          local num = tonumber(ns or "") or -1e30
          if suf == "k" or suf == "K" then num = num * 1000 end
          if (d or ""):find("inf") then num = -1e30 end
          if num < val.disp then lo = mid else hi = mid end
        end
        reaper.TrackFX_SetParamNormalized(tr, fx, k, hi)
      elseif type(val) == "table" and val.v then
        reaper.TrackFX_SetParamNormalized(tr, fx, k, val.v)
      else
        reaper.TrackFX_SetParam(tr, fx, k, val)
      end
      local _, disp = reaper.TrackFX_GetFormattedParamValue(tr, fx, k, "")
      rep[name] = string.format("%d|%s|raw=%.6g|norm=%.4f|%s", k, pn, reaper.TrackFX_GetParam(tr, fx, k), reaper.TrackFX_GetParamNormalized(tr, fx, k), disp)
    end
  end
  return rep
end

local function all_params(tr, fx)
  local out = {}
  for k = 0, reaper.TrackFX_GetNumParams(tr, fx) - 1 do
    local _, pn = reaper.TrackFX_GetParamName(tr, fx, k, "")
    local _, disp = reaper.TrackFX_GetFormattedParamValue(tr, fx, k, "")
    local v, mn, mx = reaper.TrackFX_GetParam(tr, fx, k)
    out[#out + 1] = string.format("%d|%s|raw=%.6g|min=%.6g|max=%.6g|norm=%.4f|%s", k, pn, v, mn, mx, reaper.TrackFX_GetParamNormalized(tr, fx, k), disp)
  end
  return out
end

function R.mark_scratch()
  local _, fn = reaper.EnumProjects(-1, "")
  if fn ~= "" then error("FC_GUARD: refusing to mark a saved project as scratch: " .. fn) end
  reaper.SetProjExtState(0, "FC", "role", A.role)
  return { marked = A.role }
end

function R.open_in_new_tab()
  if not (A.path or ""):match("^D:\\Tools\\RMIM\\studio\\") then error("FC_GUARD: only studio projects") end
  reaper.Main_OnCommand(41929, 0)
  reaper.Main_openProject("noprompt:" .. A.path)
  local _, fn = reaper.EnumProjects(-1, "")
  local _, role = reaper.GetProjExtState(0, "FC", "role")
  return { opened = fn, role = role, tracks = reaper.CountTracks(0) }
end

function R.new_tab()
  reaper.Main_OnCommand(41929, 0)
  reaper.SetProjExtState(0, "FC", "role", A.role)
  return { marked = A.role }
end

function R.clear_tracks()
  role_ok()
  local n = 0
  for i = reaper.CountTracks(0) - 1, 0, -1 do reaper.DeleteTrack(reaper.GetTrack(0, i)); n = n + 1 end
  return { deleted = n }
end

function R.install_files()
  -- copy {src=..., dst_rel=...} pairs into REAPER resource path (only below Effects\RMIM or TrackTemplates\FROZEN_CATHEDRAL or FXChains\FROZEN_CATHEDRAL)
  local res = reaper.GetResourcePath()
  local done = {}
  for _, f in ipairs(A.files or {}) do
    local rel = f.dst_rel:gsub("/", "\\")
    if not (rel:match("^Effects\\RMIM\\") or rel:match("^TrackTemplates\\FROZEN_CATHEDRAL\\") or rel:match("^FXChains\\FROZEN_CATHEDRAL\\") or rel:match("^ProjectTemplates\\FROZEN_CATHEDRAL\\")) then
      error("FC_GUARD: install target not allowed: " .. rel)
    end
    local h = io.open(f.src, "rb"); if not h then error("NO_SRC: " .. f.src) end
    local data = h:read("*a"); h:close()
    local dst = res .. "\\" .. rel
    reaper.RecursiveCreateDirectory(dst:match("^(.*)\\[^\\]+$"), 0)
    local o = io.open(dst, "wb"); o:write(data); o:close()
    done[#done + 1] = { dst = dst, bytes = #data }
  end
  return { installed = done }
end

function R.set_project()
  role_ok()
  if A.bpm then reaper.SetCurrentBPM(0, A.bpm, false) end
  if A.srate then
    reaper.GetSetProjectInfo(0, "PROJECT_SRATE", A.srate, true)
    reaper.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 1, true)
  end
  local bpm = reaper.Master_GetTempo()
  return { bpm = bpm, srate = reaper.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false) }
end

local function add_track(name, idx, color)
  idx = idx or reaper.CountTracks(0)
  reaper.InsertTrackAtIndex(idx, true)
  local tr = reaper.GetTrack(0, idx)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", name, true)
  if color then reaper.SetTrackColor(tr, reaper.ColorToNative(color[1], color[2], color[3])) end
  return tr
end

-- A.tracks = { {name, fx = { {add="JS:...", params={...}} ...}, nchan, mainsend_nch, sends = { {to=name, src_ch=2, nch=2, vol=1} }, color={r,g,b} } }
function R.build_tracks()
  role_ok()
  local rep = {}
  for _, t in ipairs(A.tracks or {}) do
    local tr = find_track_by_name(t.name) or add_track(t.name, nil, t.color)
    local tr_rep = { name = t.name, guid = reaper.GetTrackGUID(tr), fx = {} }
    if t.nchan then reaper.SetMediaTrackInfo_Value(tr, "I_NCHAN", t.nchan) end
    if t.mainsend_nch then reaper.SetMediaTrackInfo_Value(tr, "C_MAINSEND_NCH", t.mainsend_nch) end
    if t.mainsend == false then reaper.SetMediaTrackInfo_Value(tr, "B_MAINSEND", 0) end
    if t.reset_fx then
      for k = reaper.TrackFX_GetCount(tr) - 1, 0, -1 do reaper.TrackFX_Delete(tr, k) end
    end
    if t.pan then reaper.SetMediaTrackInfo_Value(tr, "D_PAN", t.pan) end
    if t.mute ~= nil then reaper.SetMediaTrackInfo_Value(tr, "B_MUTE", t.mute and 1 or 0) end
    if t.vol_db then reaper.SetMediaTrackInfo_Value(tr, "D_VOL", 10 ^ (t.vol_db / 20)) end
    if t.recinput then reaper.SetMediaTrackInfo_Value(tr, "I_RECINPUT", t.recinput) end
    if t.recarm ~= nil then reaper.SetMediaTrackInfo_Value(tr, "I_RECARM", t.recarm and 1 or 0) end
    for _, f in ipairs(t.fx or {}) do
      local fx = reaper.TrackFX_AddByName(tr, f.add, false, -1)
      local fr = { add = f.add, index = fx }
      if fx >= 0 then
        local _, nm = reaper.TrackFX_GetFXName(tr, fx, "")
        fr.name = nm; fr.nparams = reaper.TrackFX_GetNumParams(tr, fx)
        if f.params then fr.set = set_params(tr, fx, f.params) end
        if f.dump then fr.params = all_params(tr, fx) end
      end
      tr_rep.fx[#tr_rep.fx + 1] = fr
    end
    rep[#rep + 1] = tr_rep
  end
  -- sends after all tracks exist
  for _, t in ipairs(A.tracks or {}) do
    local tr = find_track_by_name(t.name)
    for _, s in ipairs(t.sends or {}) do
      local dst = find_track_by_name(s.to)
      if dst then
        local si = reaper.CreateTrackSend(tr, dst)
        -- I_SRCCHAN: index of first source channel; 2ch pair is default (no 1024 flag)
        reaper.SetTrackSendInfo_Value(tr, 0, si, "I_SRCCHAN", s.src_ch or 0)
        reaper.SetTrackSendInfo_Value(tr, 0, si, "I_DSTCHAN", 0)
        reaper.SetTrackSendInfo_Value(tr, 0, si, "D_VOL", s.vol or 1)
        reaper.SetTrackSendInfo_Value(tr, 0, si, "I_SENDMODE", s.mode or 0)
      end
    end
  end
  return { tracks = rep }
end

function R.delete_named()
  role_ok()
  local n = 0
  for _, name in ipairs(A.names or {}) do
    local tr = find_track_by_name(name)
    if tr then reaper.DeleteTrack(tr); n = n + 1 end
  end
  return { deleted = n }
end

function R.save_as()
  role_ok()
  if not (A.path or ""):match("^D:\\Tools\\RMIM\\studio\\") then error("FC_GUARD: save path must be under D:\\Tools\\RMIM\\studio") end
  local f = io.open(A.path, "r")
  if f then f:close(); if not A.allow_overwrite then error("FILE_EXISTS: " .. A.path) end end
  reaper.RecursiveCreateDirectory(A.path:match("^(.*)\\[^\\]+$"), 0)
  reaper.Main_SaveProjectEx(0, A.path, 0)
  local h = io.open(A.path, "rb"); local n = h and h:seek("end") or 0; if h then h:close() end
  local _, fn = reaper.EnumProjects(-1, "")
  return { saved = A.path, bytes = n, active_project_path = fn }
end

function R.save_track_template()
  -- writes the track's own state chunk (REAPER's native .RTrackTemplate content) to A.paths; verifies by re-inserting
  role_ok()
  local tr = find_track_by_name(A.track); if not tr then error("NO_TRACK " .. A.track) end
  local _, ch = reaper.GetTrackStateChunk(tr, "", false)
  local out = {}
  for _, path in ipairs(A.paths or {}) do
    if not (path:match("^D:\\Tools\\RMIM\\studio\\") or path:find(reaper.GetResourcePath() .. "\\TrackTemplates\\FROZEN_CATHEDRAL\\", 1, true) == 1) then
      error("FC_GUARD: template path not allowed: " .. path)
    end
    reaper.RecursiveCreateDirectory(path:match("^(.*)\\[^\\]+$"), 0)
    local f = io.open(path, "wb"); f:write(ch); f:close()
    out[#out + 1] = { path = path, bytes = #ch }
  end
  local nfx = reaper.TrackFX_GetCount(tr)
  -- verify: insert the first file as a template and compare FX names, then remove the inserted track
  local before = reaper.CountTracks(0)
  reaper.Main_openProject(A.paths[1])
  local after = reaper.CountTracks(0)
  local ver = { inserted = after - before }
  if after > before then
    local nt = reaper.GetTrack(0, after - 1)
    ver.fx = {}
    for k = 0, reaper.TrackFX_GetCount(nt) - 1 do local _, n = reaper.TrackFX_GetFXName(nt, k, ""); ver.fx[#ver.fx + 1] = n end
    ver.fx_count_match = (#ver.fx == nfx)
    reaper.DeleteTrack(nt)
  end
  return { written = out, verify = ver }
end

function R.insert_template()
  role_ok()
  local before = reaper.CountTracks(0)
  reaper.Main_openProject(A.path)
  local after = reaper.CountTracks(0)
  if after <= before then error("TEMPLATE_NOT_INSERTED") end
  local tr = reaper.GetTrack(0, after - 1)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", A.name, true)
  for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do reaper.DeleteTrackMediaItem(tr, reaper.GetTrackMediaItem(tr, i)) end
  -- template sends pointed at the lab's returns; drop them, build_tracks re-creates sends by name
  for i = reaper.GetTrackNumSends(tr, 0) - 1, 0, -1 do reaper.RemoveTrackSend(tr, 0, i) end
  if A.pan then reaper.SetMediaTrackInfo_Value(tr, "D_PAN", A.pan) end
  local fx = {}
  for k = 0, reaper.TrackFX_GetCount(tr) - 1 do local _, n = reaper.TrackFX_GetFXName(tr, k, ""); fx[#fx + 1] = n end
  return { name = A.name, fx = fx }
end

function R.set_sends()
  -- A.items = { {from=name, to=name, vol=x} } ; sets the volume of existing sends (no new sends)
  role_ok()
  local rep = {}
  for _, it in ipairs(A.items or {}) do
    local tr = find_track_by_name(it.from); local dst = find_track_by_name(it.to)
    local done = false
    if tr and dst then
      for i = 0, reaper.GetTrackNumSends(tr, 0) - 1 do
        if reaper.GetTrackSendInfo_Value(tr, 0, i, "P_DESTTRACK") == dst then
          reaper.SetTrackSendInfo_Value(tr, 0, i, "D_VOL", it.vol); done = true
        end
      end
    end
    rep[#rep + 1] = it.from .. " -> " .. it.to .. (done and " ok" or " NOT_FOUND")
  end
  return rep
end

function R.rename_track()
  role_ok()
  local tr = find_track_by_name(A.from); if not tr then error("NO_TRACK " .. A.from) end
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", A.to, true)
  return { renamed = A.to }
end

function R.master_fx()
  role_ok()
  local tr = reaper.GetMasterTrack(0)
  local rep = {}
  for _, f in ipairs(A.fx or {}) do
    local fx = reaper.TrackFX_AddByName(tr, f.add, false, f.pos and (-1000 - f.pos) or -1)
    rep[#rep + 1] = { add = f.add, index = fx, set = (fx >= 0 and f.params) and set_params(tr, fx, f.params) or nil }
  end
  if A.vol_db then reaper.SetMediaTrackInfo_Value(tr, "D_VOL", 10 ^ (A.vol_db / 20)) end
  local names = {}
  for k = 0, reaper.TrackFX_GetCount(tr) - 1 do local _, n = reaper.TrackFX_GetFXName(tr, k, ""); names[#names + 1] = n end
  return { added = rep, master_fx = names }
end

function R.remove_fx()
  -- A.items = { {track=name or "__MASTER__", match={"ReaEQ","JS:"}} } : deletes FX whose name contains any pattern (plain find)
  role_ok()
  local rep = {}
  for _, it in ipairs(A.items or {}) do
    local tr = (it.track == "__MASTER__") and reaper.GetMasterTrack(0) or find_track_by_name(it.track)
    if tr then
      for k = reaper.TrackFX_GetCount(tr) - 1, 0, -1 do
        local _, n = reaper.TrackFX_GetFXName(tr, k, "")
        for _, pat in ipairs(it.match) do
          if n:find(pat, 1, true) then reaper.TrackFX_Delete(tr, k); rep[#rep + 1] = it.track .. ": removed " .. n; break end
        end
      end
      local left = {}
      for k = 0, reaper.TrackFX_GetCount(tr) - 1 do local _, n = reaper.TrackFX_GetFXName(tr, k, ""); left[#left + 1] = n end
      rep[#rep + 1] = it.track .. ": now [" .. table.concat(left, ", ") .. "]"
    else rep[#rep + 1] = it.track .. ": NO_TRACK" end
  end
  return rep
end

function R.fx_show()
  role_ok()
  local tr = find_track_by_name(A.track); if not tr then error("NO_TRACK " .. A.track) end
  reaper.TrackFX_Show(tr, A.fx or 0, A.flag or 3)
  return { shown = true }
end

function R.fx_dump()
  role_ok()
  local tr = find_track_by_name(A.track); if not tr then error("NO_TRACK " .. A.track) end
  local out = {}
  for fx = 0, reaper.TrackFX_GetCount(tr) - 1 do
    local _, nm = reaper.TrackFX_GetFXName(tr, fx, "")
    out[#out + 1] = { fx = fx, name = nm, params = all_params(tr, fx) }
  end
  return out
end

-- Read-only inventory: every track (name, vol dB, mute) and the names of its FX, plus master FX.
function R.fx_inventory()
  role_ok()
  local out = {}
  local function fxlist(tr)
    local t = {}
    for fx = 0, reaper.TrackFX_GetCount(tr) - 1 do
      local _, nm = reaper.TrackFX_GetFXName(tr, fx, "")
      t[#t + 1] = nm .. (reaper.TrackFX_GetEnabled(tr, fx) and "" or " [off]")
    end
    return table.concat(t, " || ")
  end
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local _, nm = reaper.GetTrackName(tr)
    local vol = reaper.GetMediaTrackInfo_Value(tr, "D_VOL")
    local mute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE")
    out[#out + 1] = string.format("%s | vol %.1f dB | mute %d | %s", nm, 20 * math.log(math.max(vol, 1e-9), 10), mute, fxlist(tr))
  end
  out[#out + 1] = "__MASTER__ | " .. fxlist(reaper.GetMasterTrack(0))
  return out
end

-- Read-only: installed FX names (REAPER's plugin cache), filtered by plain substrings (case-insensitive).
function R.list_installed_fx()
  local out, i = {}, 0
  while true do
    local ok, name, ident = reaper.EnumInstalledFX(i)
    if not ok then break end
    local low = (name .. " " .. (ident or "")):lower()
    local hit = not A.match or #A.match == 0
    for _, m in ipairs(A.match or {}) do if low:find(m:lower(), 1, true) then hit = true end end
    if hit then out[#out + 1] = name .. " | " .. (ident or "") end
    i = i + 1
  end
  return { total = i, matched = out }
end

-- Read the display string at several normalized values, then restore the original value.
-- A.probes = { {track=, fx=, name=, norms={...}} }
function R.probe_params()
  role_ok()
  local out = {}
  for _, p in ipairs(A.probes or {}) do
    local tr = find_track_by_name(p.track); if not tr then error("NO_TRACK " .. p.track) end
    local k = fx_param_index(tr, p.fx or 0, p.name)
    if not k then out[#out + 1] = p.track .. " / " .. p.name .. " : NOT_FOUND"
    else
      local orig = reaper.TrackFX_GetParamNormalized(tr, p.fx or 0, k)
      local ds = {}
      for _, n in ipairs(p.norms or {0, 0.25, 0.5, 0.75, 1}) do
        reaper.TrackFX_SetParamNormalized(tr, p.fx or 0, k, n)
        local _, d = reaper.TrackFX_GetFormattedParamValue(tr, p.fx or 0, k, "")
        ds[#ds + 1] = string.format("%.3f=%s", n, d)
      end
      reaper.TrackFX_SetParamNormalized(tr, p.fx or 0, k, orig)
      out[#out + 1] = p.track .. " / " .. p.name .. " : " .. table.concat(ds, "  ")
    end
  end
  return out
end

-- Plugin test bench: temporary track "__FC_TEST__" with a test WAV item and the given FX; master FX bypassed
-- during the render and restored; the temp track is deleted afterwards.
-- A.file, A.len_s, A.dir, A.cases = { {name=, fx={ {add=, params=} }} }
function R.test_bench()
  role_ok()
  local master = reaper.GetMasterTrack(0)
  local menab = {}
  for k = 0, reaper.TrackFX_GetCount(master) - 1 do menab[k] = reaper.TrackFX_GetEnabled(master, k); reaper.TrackFX_SetEnabled(master, k, false) end
  local mvol = reaper.GetMediaTrackInfo_Value(master, "D_VOL"); reaper.SetMediaTrackInfo_Value(master, "D_VOL", 1)
  local results = {}
  local ok, err = pcall(function()
    for _, c in ipairs(A.cases or {}) do
      reaper.InsertTrackAtIndex(reaper.CountTracks(0), false)
      local tr = reaper.GetTrack(0, reaper.CountTracks(0) - 1)
      reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "__FC_TEST__", true)
      local it = reaper.AddMediaItemToTrack(tr)
      local take = reaper.AddTakeToMediaItem(it)
      local src = reaper.PCM_Source_CreateFromFile(c.file or A.file)
      reaper.SetMediaItemTake_Source(take, src)
      reaper.SetMediaItemInfo_Value(it, "D_POSITION", 0); reaper.SetMediaItemInfo_Value(it, "D_LENGTH", A.len_s)
      local set = {}
      for _, f in ipairs(c.fx or {}) do
        local fx = reaper.TrackFX_AddByName(tr, f.add, false, -1)
        set[#set + 1] = (fx >= 0 and f.params) and set_params(tr, fx, f.params) or { index = fx }
      end
      local keepA = A
      A = { dir = keepA.dir, name = c.name, start_qn = 0, end_qn = reaper.TimeMap2_timeToQN(0, keepA.len_s), tail_s = 0, solo = { "__FC_TEST__" }, role = keepA.role, expect_path = keepA.expect_path }
      local rok, rres = pcall(R.render)
      A = keepA
      if not rok then reaper.DeleteTrack(tr); error(rres) end
      reaper.DeleteTrack(tr)
      results[#results + 1] = { name = c.name, set = set }
    end
  end)
  for k, e in pairs(menab) do reaper.TrackFX_SetEnabled(master, k, e) end
  reaper.SetMediaTrackInfo_Value(master, "D_VOL", mvol)
  if not ok then error(err) end
  return results
end

-- Duplicate a track (with its FX states) via REAPER's own action, rename it, optionally clear its items.
-- A.src, A.name, A.clear_items
function R.duplicate_track()
  role_ok()
  if find_track_by_name(A.name) then error("EXISTS " .. A.name) end
  local src, idx = find_track_by_name(A.src); if not src then error("NO_TRACK " .. A.src) end
  reaper.Main_OnCommand(40297, 0) -- unselect all tracks
  reaper.SetTrackSelected(src, true)
  reaper.Main_OnCommand(40062, 0) -- Track: Duplicate tracks
  local tr = reaper.GetTrack(0, idx + 1)
  reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", A.name, true)
  if A.clear_items then
    for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do reaper.DeleteTrackMediaItem(tr, reaper.GetTrackMediaItem(tr, i)) end
  end
  reaper.SetTrackSelected(tr, false)
  local fx = {}
  for k = 0, reaper.TrackFX_GetCount(tr) - 1 do local _, n = reaper.TrackFX_GetFXName(tr, k, ""); fx[#fx + 1] = n end
  return { name = A.name, index = idx + 1, fx = fx, sends = reaper.GetTrackNumSends(tr, 0) }
end

-- Read-only: all MIDI items of all tracks as notes/CC/pitchbend in project quarter notes.
function R.export_midi()
  role_ok()
  local out = {}
  for i = 0, reaper.CountTracks(0) - 1 do
    local tr = reaper.GetTrack(0, i)
    local _, tname = reaper.GetTrackName(tr)
    local trk = { name = tname, index = i, items = {} }
    for j = 0, reaper.CountTrackMediaItems(tr) - 1 do
      local it = reaper.GetTrackMediaItem(tr, j)
      local take = reaper.GetActiveTake(it)
      if take and reaper.TakeIsMIDI(take) then
        local notes, ccs, pbs = {}, {}, {}
        local _, nn, nc = reaper.MIDI_CountEvts(take)
        for k = 0, nn - 1 do
          local _, _, muted, sp, ep, ch, p, v = reaper.MIDI_GetNote(take, k)
          if not muted then
            notes[#notes + 1] = string.format("%.6f,%.6f,%d,%d,%d", reaper.MIDI_GetProjQNFromPPQPos(take, sp), reaper.MIDI_GetProjQNFromPPQPos(take, ep), p, v, ch)
          end
        end
        for k = 0, nc - 1 do
          local _, _, muted, pp, msg, ch, m2, m3 = reaper.MIDI_GetCC(take, k)
          if not muted then
            local qn = reaper.MIDI_GetProjQNFromPPQPos(take, pp)
            if msg == 0xB0 then ccs[#ccs + 1] = string.format("%.6f,%d,%d,%d", qn, m2, m3, ch)
            elseif msg == 0xE0 then pbs[#pbs + 1] = string.format("%.6f,%d,%d", qn, m2 + m3 * 128, ch) end
          end
        end
        local _, iname = reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", "", false)
        trk.items[#trk.items + 1] = { name = iname, notes = table.concat(notes, ";"), cc = table.concat(ccs, ";"), pb = table.concat(pbs, ";"),
          start_qn = reaper.TimeMap2_timeToQN(0, reaper.GetMediaItemInfo_Value(it, "D_POSITION")) }
      end
    end
    out[#out + 1] = trk
  end
  local bpm, num, den = reaper.TimeMap_GetTimeSigAtTime(0, 0)
  return { tracks = out, tempo = bpm, ts_num = num, ts_den = den }
end

-- One-pass render of every track's output as its own stem (post-fader, pre-master) plus the master mix.
-- A.dir, A.end_qn, A.tail_s, A.master_bypass (bypass master FX and set master vol 0 dB for this render; restored)
function R.render_stems()
  role_ok()
  local p = 0
  local keys = { "RENDER_SETTINGS", "RENDER_BOUNDSFLAG", "RENDER_STARTPOS", "RENDER_ENDPOS", "RENDER_TAILFLAG", "RENDER_SRATE", "RENDER_CHANNELS" }
  local saved = {}
  for _, k in ipairs(keys) do saved[k] = reaper.GetSetProjectInfo(p, k, 0, false) end
  local _, sfile = reaper.GetSetProjectInfo_String(p, "RENDER_FILE", "", false)
  local _, spat = reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", "", false)
  local _, sfmt = reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", "", false)
  local master = reaper.GetMasterTrack(0)
  local menab, mvol = {}, reaper.GetMediaTrackInfo_Value(master, "D_VOL")
  if A.master_bypass then
    for k = 0, reaper.TrackFX_GetCount(master) - 1 do menab[k] = reaper.TrackFX_GetEnabled(master, k); reaper.TrackFX_SetEnabled(master, k, false) end
    reaper.SetMediaTrackInfo_Value(master, "D_VOL", 1)
  end
  local sel = {}
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    sel[i] = reaper.IsTrackSelected(tr)
    reaper.SetTrackSelected(tr, true)
  end
  reaper.GetSetProjectInfo(p, "RENDER_SETTINGS", 1, true) -- stems (selected tracks) + master mix
  reaper.GetSetProjectInfo(p, "RENDER_BOUNDSFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_STARTPOS", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_ENDPOS", reaper.TimeMap2_QNToTime(p, A.end_qn) + (A.tail_s or 0), true)
  reaper.GetSetProjectInfo(p, "RENDER_TAILFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_SRATE", 48000, true)
  reaper.GetSetProjectInfo(p, "RENDER_CHANNELS", 2, true)
  reaper.RecursiveCreateDirectory(A.dir, 0)
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", A.dir, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", A.pattern or "$tracknumber_$track", true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", "ZXZhdyAAAQ==", true)
  local t0 = reaper.time_precise()
  reaper.Main_OnCommand(42230, 0)
  local dt = reaper.time_precise() - t0
  for _, k in ipairs(keys) do reaper.GetSetProjectInfo(p, k, saved[k], true) end
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", sfile, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", spat, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", sfmt, true)
  for i, s in pairs(sel) do reaper.SetTrackSelected(reaper.GetTrack(p, i), s) end
  if A.master_bypass then
    for k, e in pairs(menab) do reaper.TrackFX_SetEnabled(master, k, e) end
    reaper.SetMediaTrackInfo_Value(master, "D_VOL", mvol)
  end
  return { render_s = dt, dir = A.dir }
end

function R.fx_set()
  role_ok()
  local tr = find_track_by_name(A.track); if not tr then error("NO_TRACK " .. A.track) end
  return set_params(tr, A.fx or 0, A.params or {})
end

-- A.track, A.item_name, A.start_qn, A.len_qn, A.notes = {{p, s, l, v, ch}}, A.cc = {{s, cc, val, ch}}, A.pb = {{s, val14, ch}} (qn positions relative to item start)
function R.midi_item()
  role_ok()
  local tr = find_track_by_name(A.track); if not tr then error("NO_TRACK " .. A.track) end
  if A.replace then
    for i = reaper.CountTrackMediaItems(tr) - 1, 0, -1 do reaper.DeleteTrackMediaItem(tr, reaper.GetTrackMediaItem(tr, i)) end
  end
  local s = reaper.TimeMap2_QNToTime(0, A.start_qn or 0)
  local e = reaper.TimeMap2_QNToTime(0, (A.start_qn or 0) + A.len_qn)
  local it = reaper.CreateNewMIDIItemInProj(tr, s, e, false)
  local take = reaper.GetActiveTake(it)
  if A.item_name then reaper.GetSetMediaItemTakeInfo_String(take, "P_NAME", A.item_name, true) end
  local function ppq(qn) return reaper.MIDI_GetPPQPosFromProjQN(take, (A.start_qn or 0) + qn) end
  for _, n in ipairs(A.notes or {}) do
    reaper.MIDI_InsertNote(take, false, false, ppq(n[2]), ppq(n[2] + n[3]), n[5] or 0, n[1], n[4], true)
  end
  for _, c in ipairs(A.cc or {}) do
    reaper.MIDI_InsertCC(take, false, false, ppq(c[1]), 0xB0, c[4] or 0, c[2], c[3])
  end
  for _, b in ipairs(A.pb or {}) do
    local v = math.max(0, math.min(16383, b[2]))
    reaper.MIDI_InsertCC(take, false, false, ppq(b[1]), 0xE0, b[3] or 0, v & 127, v >> 7)
  end
  reaper.MIDI_Sort(take)
  local _, nn, ncc = reaper.MIDI_CountEvts(take)
  return { notes = nn, ccs = ncc, start = s, ["end"] = e }
end

function R.render()
  -- master render (solo set via A.solo names, mutes via A.mute names); restores render settings, solo and mute
  role_ok()
  local p = 0
  local keys = { "RENDER_SETTINGS", "RENDER_BOUNDSFLAG", "RENDER_STARTPOS", "RENDER_ENDPOS", "RENDER_TAILFLAG", "RENDER_TAILMS", "RENDER_SRATE", "RENDER_CHANNELS" }
  local saved = {}
  for _, k in ipairs(keys) do saved[k] = reaper.GetSetProjectInfo(p, k, 0, false) end
  local _, sfile = reaper.GetSetProjectInfo_String(p, "RENDER_FILE", "", false)
  local _, spat = reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", "", false)
  local _, sfmt = reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", "", false)
  local st = {}
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    st[i] = { solo = reaper.GetMediaTrackInfo_Value(tr, "I_SOLO"), mute = reaper.GetMediaTrackInfo_Value(tr, "B_MUTE") }
  end
  local set = {}
  for _, n in ipairs(A.solo or {}) do set[n] = "solo" end
  for _, n in ipairs(A.mute or {}) do set[n] = "mute" end
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    local _, n = reaper.GetTrackName(tr)
    reaper.SetMediaTrackInfo_Value(tr, "I_SOLO", set[n] == "solo" and 2 or 0)
    reaper.SetMediaTrackInfo_Value(tr, "B_MUTE", set[n] == "mute" and 1 or 0)
  end
  local s = reaper.TimeMap2_QNToTime(p, A.start_qn or 0)
  local e = reaper.TimeMap2_QNToTime(p, A.end_qn)
  reaper.GetSetProjectInfo(p, "RENDER_SETTINGS", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_BOUNDSFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_STARTPOS", s, true)
  reaper.GetSetProjectInfo(p, "RENDER_ENDPOS", e + (A.tail_s or 0), true)
  reaper.GetSetProjectInfo(p, "RENDER_TAILFLAG", 0, true)
  reaper.GetSetProjectInfo(p, "RENDER_SRATE", A.srate or 48000, true)
  reaper.GetSetProjectInfo(p, "RENDER_CHANNELS", 2, true)
  reaper.RecursiveCreateDirectory(A.dir, 0)
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", A.dir, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", A.name, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", "ZXZhdyAAAQ==", true)
  local rcw = reaper.SNM_GetIntConfigVar and reaper.SNM_GetIntConfigVar("renderclosewhendone", -1) or -1
  if rcw >= 0 then reaper.SNM_SetIntConfigVar("renderclosewhendone", rcw | 1 | (1 << 21)) end
  local t0 = reaper.time_precise()
  reaper.Main_OnCommand(42230, 0)
  local dt = reaper.time_precise() - t0
  if rcw >= 0 then reaper.SNM_SetIntConfigVar("renderclosewhendone", rcw) end
  for _, k in ipairs(keys) do reaper.GetSetProjectInfo(p, k, saved[k], true) end
  reaper.GetSetProjectInfo_String(p, "RENDER_FILE", sfile, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_PATTERN", spat, true)
  reaper.GetSetProjectInfo_String(p, "RENDER_FORMAT", sfmt, true)
  for i = 0, reaper.CountTracks(p) - 1 do
    local tr = reaper.GetTrack(p, i)
    reaper.SetMediaTrackInfo_Value(tr, "I_SOLO", st[i].solo)
    reaper.SetMediaTrackInfo_Value(tr, "B_MUTE", st[i].mute)
  end
  local f = A.dir .. "\\" .. A.name .. ".wav"
  local h = io.open(f, "rb"); local size = 0
  if h then size = h:seek("end"); h:close() end
  return { file = f, bytes = size, render_s = dt, start = s, ["end"] = e + (A.tail_s or 0) }
end

-- A.steps = { {op=..., ...}, ... } : run several ops in one call (one undo block)
function R.batch()
  local out = {}
  local base = A
  for i, step in ipairs(base.steps or {}) do
    A = step
    A.role = A.role or base.role
    A.expect_path = A.expect_path or base.expect_path
    local ok, res = pcall(R[step.op])
    out[i] = { op = step.op, ok = ok, result = res }
    if not ok and not base.continue_on_error then break end
  end
  A = base
  return out
end

local op = A.op
if not op or not R[op] then error("UNKNOWN_OP: " .. tostring(op)) end
return R[op]()
