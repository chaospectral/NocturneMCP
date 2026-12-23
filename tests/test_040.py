import json,shutil
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from rmim.config import Config
from rmim.service_ext import RMIMServiceExt
from rmim.production import spectrum
from rmim.plugins.intelligence import capability_profile

class Fake:
    def __init__(self,home):
        self.rpp=home/'test.RPP'
        self.rpp.write_text('test')
        self.patch=.4
        self.deleted=[]
        self.items={}
        self.tracks=[dict(guid=r,name=r,items=0,mute=False,fx=[dict(name='Knifonium',enabled=True,guid='fx'+r)],volume=1,pan=0) for r in ['pad','lead']]
    def lua(self,op,**a):
        if op=='project_info':return dict(tracks=self.tracks,current_path=str(self.rpp),tempo_markers=[],markers=[],state_count=1)
        if op=='snapshot_copy':
            Path(a['path']).write_text('snapshot')
            return {'written':True}
        if op=='fx_params':return dict(count=1,preset='A',params=[dict(index=0,name='Attack',normalized=self.patch)])
        if op=='fx_state':return dict(chunk='fake')
        if op=='delete_clips':self.deleted.append(a['track']);return {}
        if op=='production_routing':return {'sends':[]}
        if op=='read_envelopes':return {'envelopes':[]}
        if op=='push_arrangement':
            for t in a['tracks']:
                self.tracks.append(dict(guid=t['rmim_id'],name=t['name'],items=1,mute=True,fx=[],volume=1,pan=0))
            return {'tracks':[dict(guid=t['rmim_id'],rmim_id=t['rmim_id']) for t in a['tracks']]}
        if op=='read_track_notes':return {'notes':[]}
        if op in ('insert_clip','write_envelope'):return {}
        raise RuntimeError(op)

@pytest.fixture
def svc(tmp_path):
    s=RMIMServiceExt(Config(home=str(tmp_path)),Fake(tmp_path))
    s.project_create('Test')
    def render(g,label,plan):
        p=tmp_path/(label+'.wav')
        sf.write(p,np.sin(np.arange(16000)*.1)*.2,16000)
        return dict(source_render=str(p),attack_s=.3,release_s=1,events_analyzed=15)
    s._render_profile=render
    return s

def test_palette(svc):
    s=svc
    roles=['pad','lead']
    assert not s.workflow_create_complete_composition('test','dark_ambient',roles=roles)['PALETTE_READY']
    for r in roles:s.palette_probe(r,r,'fx'+r)
    assert not s.palette_status(roles)['PALETTE_READY']
    assert s.palette_status(roles,[roles])['PALETTE_READY']
    s.bridge.patch=.8
    assert not s.palette_status(roles,[roles])['PALETTE_READY']
    s.bridge.patch=.4
    result=s.workflow_create_complete_composition('test','dark_ambient',bars=16,roles=roles,reviewed_pairs=[roles])
    assert result['PALETTE_READY'] and set(s._timbres_by_role())==set(roles)
    path=str(s.bridge.rpp)
    with pytest.raises(ValueError):s.palette_write('wrong', [roles])
    out=s.palette_write(path,[roles])
    assert out['CUBASE_LOCK'] and Path(out['snapshot']).exists()
    assert not out['midi']['passed']
    assert s.production_capture(path)['captured_tracks']==len(s.bridge.tracks)
    x=s.cubase_export_project()
    j=json.loads((Path(x['root'])/'13_Cubase_Import/Editable_Production.json').read_text())
    assert j['live_capture']['tracks']['lead']['chain'][0]['scan']['params'][0]['normalized']==.4
    assert x['CUBASE_LOCK'] and not x['native_restore_verified']
    s.project.title='changed'
    x=s.cubase_export_project()
    assert not json.loads((Path(x['root'])/'13_Cubase_Import/Editable_Production.json').read_text())['live_capture']

def test_failed_probe(svc):
    svc._render_profile=lambda *a:1/0
    with pytest.raises(ZeroDivisionError):svc.palette_probe('pad','pad','fxpad')
    assert svc.bridge.deleted==['pad']
    assert not svc.palette_status(['pad'])['PALETTE_READY']

def test_silence(tmp_path):
    sf.write(tmp_path/'s.wav',np.zeros(10000),16000)
    with pytest.raises(ValueError):spectrum(tmp_path/'s.wav')

def test_gie(svc):
    assert svc.gie_capabilities()['per_track_guitar_mapping']
    folder=svc.cfg.ws/'gie'
    folder.mkdir()
    shutil.copy(Path(__file__).parents[1]/'examples/mixed_instruments_demo.json',folder/'demo.json')
    assert svc.gie_generate('demo.json','t')['CUBASE_LOCK']
    assert svc.gie_verify_package('t')['hashes_ok']
    with pytest.raises(ValueError):svc.gie_verify_package('../escape')

@pytest.mark.parametrize('name',['Knifonium','Soundbox','VPS Avenger 2'])
def test_adapters(svc,name):
    assert capability_profile(name,{'params':[]})['adapter']
    assert svc.mastering_create_preview('x')['blocked']
    with pytest.raises(ValueError):svc.plugin_load('test','VST: ReaEQ (Cockos)')

def test_routing():
    from test_lua_arranger import Lua
    lua=Lua()
    lua.L.execute("""
    function reaper.GetTrackNumSends(tr,cat) return 1 end
    function reaper.GetParentTrack(tr) return nil end
    function reaper.GetMediaTrackInfo_Value(tr,k) return 1 end
    function reaper.GetTrackSendInfo_Value(tr,cat,i,k)
      if k=='P_DESTTRACK' then return reaper.GetTrack(0,1) end
      if k=='D_VOL' then return 0.32 end
      return 0
    end""")
    guid=lua.L.eval('reaper.GetTrackGUID(reaper.GetTrack(0,0))')
    r=lua.op('production_routing',track=guid)
    assert r.main_send and r.sends[1].gain==.32
    assert r.sends[1].destination==lua.L.eval('reaper.GetTrackGUID(reaper.GetTrack(0,1))')

def test_plugin_filter(svc):
    from rmim.plugins.intelligence import parse_installed
    svc.plugin_scan=lambda:dict(plugins=[parse_installed("VST3i: Test (Example) || Test.vst3")])
    svc._require_vst3("VST3i: Test (Example)")
    with pytest.raises(ValueError):svc._require_vst3("VST: Test (Example)")
