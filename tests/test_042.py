import json
from pathlib import Path
import pytest
from nocturne.gie.core import generate,compile_guitar,event
from nocturne.gie.instruments import studio_rules
from nocturne.service_ext import NocturneServiceExt

def sample():
    return json.loads((Path(__file__).parents[1]/'examples/Hydra_OdinII_042.json').read_text())

def test_mapping():
    m=NocturneServiceExt.gie_studio_maps(None)
    assert m['reported_indicator_notes']==[22,27] and not m['audio_verified']
    r=m['odin2_keys']
    assert r['tap']['note']==22 and r['palm_mute']['note']==27
    assert sorted(x['note'] for x in r.values())==list(range(19,36))
    assert m['odin2']['picked']['min']==35
    assert m['hydra']['tap']['note']==20

def test_hold():
    rules=studio_rules('odin2_keys')
    notes,_=compile_guitar([event(i*120,90,52,100,a) for i,a in enumerate(rules)],rules,False)
    for i in range(17):
        k,n=notes[2*i:2*i+2]
        assert k['pitch']==19+i and n['pitch']==52
        assert k['tick']==n['tick'] and k['duration']==n['duration']==90

def test_demo():
    tr=generate(sample())[1]
    def switches(n):return {x['pitch'] for x in tr[n]['midi_notes'] if x['art']=='keyswitch'}
    assert switches('Rhythm R')=={22,24,27}
    assert switches('Rhythm L')=={12,13}

def test_collision():
    c=sample()
    c.update(tuning='B-standard-7')
    c['sections'][0]['root']=35
    with pytest.raises(ValueError,match='switch bank'):generate(c)
