import pytest
import numpy as np
import soundfile as sf
from types import SimpleNamespace
from rmim.ezdrummer import groove,KINDS,CANDIDATES,test_plan as drum_plan
from rmim.service_ext import RMIMServiceExt
from rmim.compose.arrangement import compose_piece
from rmim.midi.smf import read_smf
from rmim.audio.timbre import profile_from_render
from rmim.plugins.intelligence import parse_installed

def service(tmp_path):
    s=object.__new__(RMIMServiceExt)
    s.cfg=SimpleNamespace(ws=tmp_path)
    return s

@pytest.mark.parametrize('kind',KINDS)
def test_grooves(kind,tmp_path):
    s=service(tmp_path)
    result=s.ezdrummer_midi(kind=kind,bars=8,channel=3,density=.75)
    assert result['midi_verified'] and not result['audio_verified']
    hits=read_smf(result['path'])['tracks'][1]['notes']
    assert all(n['channel']==2 and n['start']+n['duration']<=32 for n in hits)
    assert len({(n['start'],n['pitch']) for n in hits})==len(hits)
    assert groove(CANDIDATES,4,kind,0,1)==[]

def test_map(tmp_path):
    s=service(tmp_path)
    for bad in [{},{'kick':None},{'snare':34,'ride':34},{'kick':128},{'test':55}]:
        with pytest.raises(ValueError):s.ezdrummer_midi(notes=bad)
    with pytest.raises(ValueError):s.ezdrummer_probe('a','b','kit',{'kick':36},'manual')
    assert s.ezdrummer_midi(notes={'kick':48})['hits']==4
    s.plugin_scan=lambda **kw:dict(plugins=[parse_installed('VST3i: EZdrummer 3 (Toontrack) || test')])
    assert len(s.ezdrummer_scan()['candidates'])==1

def test_composition():
    mapping=dict(kick=61,snare=75,hat_closed=87)
    p=compose_piece(style='darkwave',roles=['pad','rhythm'],sections=[dict(bars=4,intensity=.8,ezd_kind='off'),dict(bars=4,intensity=.8)],
        timbres={'rhythm':dict(ezdrummer=dict(kit='Test',notes=mapping,channel=3))})
    tr=next(t for t in p.tracks if t.role=='rhythm')
    assert len(tr.clips)==1 and tr.clips[0].start==16
    assert {n.pitch for n in tr.clips[0].notes}==set(mapping.values())
    assert all(n.channel==2 for n in tr.clips[0].notes)

def test_audio_fixture(tmp_path):
    s=service(tmp_path)
    plan=drum_plan({'kick':36},10,80,1)
    path=tmp_path/'test.wav'
    sr=44100
    x=np.zeros(round(sr*plan['length_s']))
    for e in plan['events']:
        a=round(e['start_s']*sr)
        t=np.arange(10000)/sr
        x[a:a+len(t)]=np.sin(2*np.pi*83*t)*np.exp(-24*t)*e['velocity']/128
    sf.write(path,x,sr)
    calls=[]
    def lua(op,**kw):
        calls.append(op)
        return dict(deleted=1)
    s.bridge=SimpleNamespace(lua=lua)
    s._render_profile=lambda *args:profile_from_render(str(path),plan)
    prof=s._measure_hits('test','probe',plan,{'kit':'fixture'})
    assert len(prof['hit_peaks_dbfs']['kick'])==4
    assert calls==['insert_clip','delete_clips']
    s._render_profile=lambda *args:dict(silent=True)
    with pytest.raises(ValueError,match='Silent'):s._measure_hits('t','probe',plan,{})
    assert calls[-1]=='delete_clips'
