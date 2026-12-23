-- Extension of reaper_mock.lua for push_arrangement / rollback / health tests: real MIDI events, FX, tempo markers, envelopes.
-- 120 bpm constant for time conversion (tempo markers are stored, not applied).
local M = MOCK_state()
local PPQ, SPB = 960, 0.5
M.tempo, M.fail_insert_at, M.inserted = {}, nil, 0
M.installed = {
  ["VST3i: Falcon (UVI)"] = "VST3i", ["VST3i: Omnisphere (Spectrasonics)"] = "VST3i", ["VST3i: Vital (Vital Audio)"] = "VST3i",
  ["VSTi: ReaSynth (Cockos)"] = "VSTi", ["VST: ReaEQ (Cockos)"] = "VST", ["JS: RMIM/RMIM_ScaleMapper"] = "JS",
  ["VSTi: Falcon (UVI)"] = "VSTi" }
local chunks = {}
local function copy(t) if type(t) ~= "table" then return t end local o = {} for k, v in pairs(t) do o[k] = copy(v) end return o end
local function guid() M.guidn = M.guidn + 1; return string.format("{%08X-0000-0000-0000-%012X}", M.guidn, M.guidn) end

function reaper.Main_OnCommand(cmd)
  if cmd == 41929 then M.tracks, M.markers, M.ext, M.tempo, M.path = {}, {}, {}, {}, "" end
  if cmd == 40406 then local tr = M.sel; tr.envs[#tr.envs + 1] = { name = "Volume", pts = {} } end
end
function reaper.SetOnlyTrackSelected(tr) M.sel = tr end
function reaper.InsertTrackAtIndex(i)
  table.insert(M.tracks, i + 1, { name = "", items = {}, envs = {}, color = 0, guid = guid(), fx = {}, val = { D_VOL = 1, B_MAINSEND = 1 } })
end
function reaper.DeleteTrack(tr) for i, x in ipairs(M.tracks) do if x == tr then table.remove(M.tracks, i) return end end end
function reaper.GetSetMediaTrackInfo_String(tr, k, v, set)
  if k == "P_NAME" then if set then tr.name = v end return true, tr.name end
  if set then tr[k] = v end
  return true, tr[k] or ""
end
function reaper.SetMediaTrackInfo_Value(tr, k, v) if k == "I_CUSTOMCOLOR" then tr.color = v else tr.val = tr.val or {}; tr.val[k] = v end return true end
function reaper.GetMediaTrackInfo_Value(tr, k)
  if k == "I_CUSTOMCOLOR" then return tr.color end
  return (tr.val or {})[k] or ((k == "D_VOL" or k == "B_MAINSEND") and 1 or 0)
end
function reaper.GetParentTrack(tr) return tr.parent end
function reaper.GetTrackNumSends(tr) return #(tr.sends or {}) end
function reaper.GetTrackSendInfo_Value(tr, _, i, k) local s = tr.sends[i + 1]; if k == "P_DESTTRACK" then return s.dest end return s[k] or 0 end
function reaper.AnyTrackSolo() for _, t in ipairs(M.tracks) do if (t.val or {}).I_SOLO and t.val.I_SOLO ~= 0 then return true end end return false end

-- FX: an exact name wins; otherwise a substring match like REAPER's fuzzy search
function reaper.TrackFX_AddByName(tr, name)
  local hit = M.installed[name] and name
  if not hit then
    local names = {}
    for n in pairs(M.installed) do names[#names + 1] = n end
    table.sort(names, function(a, b) return a > b end)
    for _, n in ipairs(names) do if n:lower():find(name:lower(), 1, true) then hit = n break end end
  end
  if not hit then return -1 end
  tr.fx = tr.fx or {}
  tr.fx[#tr.fx + 1] = { name = hit, type = M.installed[hit], guid = guid(), enabled = true, offline = false }
  return #tr.fx - 1
end
function reaper.TrackFX_Delete(tr, i) table.remove(tr.fx, i + 1); return true end
function reaper.TrackFX_GetCount(tr) return #(tr.fx or {}) end
function reaper.TrackFX_GetFXName(tr, i) return true, tr.fx[i + 1].name end
function reaper.TrackFX_GetFXGUID(tr, i) return tr.fx[i + 1] and tr.fx[i + 1].guid end
function reaper.TrackFX_GetEnabled(tr, i) return tr.fx[i + 1].enabled end
function reaper.TrackFX_GetOffline(tr, i) return tr.fx[i + 1].offline end
function reaper.TrackFX_GetNumParams() return 8 end
function reaper.TrackFX_GetNamedConfigParm(tr, i, k) if k == "fx_type" then return true, tr.fx[i + 1].type end return false, "" end
function reaper.TrackFX_GetInstrument(tr) for i, f in ipairs(tr.fx or {}) do if f.type:sub(-1) == "i" then return i - 1 end end return -1 end

-- tempo
function reaper.CountTempoTimeSigMarkers() return #M.tempo end
function reaper.GetTempoTimeSigMarker(_, k) local t = M.tempo[k + 1]; return true, t.t, 0, 0, t.bpm, t.num, t.den, t.lin end
function reaper.DeleteTempoTimeSigMarker(_, k) table.remove(M.tempo, k + 1); return true end
function reaper.SetTempoTimeSigMarker(_, _, t, _, _, bpm, num, den, lin)
  M.tempo[#M.tempo + 1] = { t = t, bpm = bpm, num = num, den = den, lin = lin }
  table.sort(M.tempo, function(a, b) return a.t < b.t end); return true
end
function reaper.SetCurrentBPM() end
function reaper.AddProjectMarker2(_, isrgn, pos, rend, name, want, color)
  local used, n = {}, 1
  for _, m in ipairs(M.markers) do if m.isrgn == isrgn then used[m.num] = true end end
  if want and want > 0 and not used[want] then n = want else while used[n] do n = n + 1 end end
  M.markers[#M.markers + 1] = { isrgn = isrgn, pos = pos, rend = isrgn and rend or 0, name = name, num = n, color = color }
  table.sort(M.markers, function(a, b) return a.pos < b.pos end); return n
end

-- MIDI items
local base_info = reaper.GetSetMediaItemInfo_String
function reaper.GetSetMediaItemInfo_String(it, k, v, set)
  if k == "GUID" then return true, it.guid end
  return base_info(it, k, v, set)
end
function reaper.CreateNewMIDIItemInProj(tr, t0, t1)
  M.inserted = M.inserted + 1
  if M.fail_insert_at and M.inserted >= M.fail_insert_at then return nil end
  local it = MOCK_add_item(tr, t0, t1 - t0, {})
  it.ev, it.cc = {}, {}
  return it
end
function reaper.GetSetMediaItemTakeInfo_String(it, _, v, set) if set then it.name = v end return true, it.name or "" end
function reaper.MIDI_GetPPQPosFromProjQN(it, q) return (q - it.pos / SPB) * PPQ end
function reaper.MIDI_GetProjQNFromPPQPos(it, t) return it.pos / SPB + t / PPQ end
function reaper.MIDI_InsertNote(it, _, mute, s, e, ch, pitch, vel) it.ev[#it.ev + 1] = { s = s, e = e, ch = ch, p = pitch, v = vel, m = mute }; return true end
function reaper.MIDI_InsertCC(it, _, mute, t, msg, ch, a, b) it.cc[#it.cc + 1] = { t = t, msg = msg, ch = ch, a = a, b = b, m = mute }; return true end
function reaper.MIDI_Sort() end
function reaper.MIDI_CountEvts(it) return true, #(it.ev or {}), #(it.cc or {}), 0 end
function reaper.MIDI_GetNote(it, k) local n = it.ev[k + 1]; return true, false, n.m, n.s, n.e, n.ch, n.p, n.v end
function reaper.MIDI_GetCC(it, k) local c = it.cc[k + 1]; return true, false, c.m, c.t, c.msg, c.ch, c.a, c.b end
function reaper.GetItemStateChunk(it) chunks[#chunks + 1] = copy(it); return true, "CHUNK " .. #chunks end
function reaper.SetItemStateChunk(it, ch)
  local src = copy(chunks[tonumber(ch:match("(%d+)"))])
  for k in pairs(it) do it[k] = nil end
  for k, v in pairs(src) do it[k] = v end
  return true
end

-- envelopes
function reaper.GetTrackEnvelopeByName(tr, name) for _, e in ipairs(tr.envs) do if e.name == name then return e end end return nil end
function reaper.GetEnvelopeName(e) return true, e.name end
function reaper.GetEnvelopeScalingMode() return 0 end
function reaper.ScaleToEnvelopeMode(_, v) return v end
function reaper.GetEnvelopeStateChunk(e) chunks[#chunks + 1] = copy(e); return true, "CHUNK " .. #chunks end
function reaper.SetEnvelopeStateChunk(e, ch) e.pts = copy(chunks[tonumber(ch:match("(%d+)"))].pts); return true end
