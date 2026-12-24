import pytest
from types import SimpleNamespace
from nocturne.ezdrummer import groove,KINDS,CANDIDATES
from nocturne.service_ext import NocturneServiceExt
from nocturne.compose.arrangement import compose_piece
from nocturne.midi.smf import read_smf

def service(tmp_path):
    s=object.__new__(NocturneServiceExt)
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
    with pytest.raises(ValueError):s.ezdrummer_probe('a','b','kit','manual')
    assert s.ezdrummer_midi(notes={'kick':48})['hits']==4
    s.plugin_scan=lambda q,kind:dict(plugins=[dict(name='EZdrummer 3',vendor='Toontrack',version='3.0')])
    assert s.ezdrummer_scan()['candidates'][0]['name']=='EZdrummer 3'

def test_composition():
    mapping=dict(kick=61,snare=75,hat_closed=87)
    p=compose_piece(style='darkwave',roles=['pad','rhythm'],sections=[dict(bars=4,intensity=.8,ezd_kind='off'),dict(bars=4,intensity=.8)],
        timbres={'rhythm':dict(ezdrummer=dict(kit='Test',notes=mapping,channel=3))})
    tr=next(t for t in p.tracks if t.role=='rhythm')
    assert len(tr.clips)==1 and tr.clips[0].start==16
    assert {n.pitch for n in tr.clips[0].notes}==set(mapping.values())
    assert all(n.channel==2 for n in tr.clips[0].notes)
