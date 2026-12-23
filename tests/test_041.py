from rmim.service_ext import RMIMServiceExt
from rmim.gie.core import generate,compile_guitar,event
from rmim.gie.instruments import studio_rules
from pathlib import Path
import pytest,json
class TestBridge:
    def __init__(self):self.pages=[]
    def lua(self,op,first,limit,**kw):
        assert op=='fx_params'
        self.pages.append(first)
        return dict(count=4148,params=[dict(index=i,name='p'+str(i),normalized=0,display=str(i)) for i in range(first,min(first+limit,4148))])
def test_paging():
    s=object.__new__(RMIMServiceExt)
    s.bridge=TestBridge()
    r=s.plugin_get_parameters('t','f')
    assert r['complete'] and len(r['params'])==4148 and r['normalized_suspect']
    assert s.bridge.pages==list(range(0,4148,512))
    assert len(s.plugin_get_parameters('t','f',4096,52)['params'])==52
    with pytest.raises(ValueError):s.plugin_set_parameters('t','f',[])
def test_swift():
    for a,l,h in [('picked',35,125),('palm_mute',10,34),('natural_harmonic',126,127),('chug_scrape',1,9)]:
        notes,_=compile_guitar([event(i*120,90,48,i,a) for i in range(1,128)],studio_rules('odin2'),False)
        assert {x['velocity'] for x in notes}==set(range(l,h+1))
def test_studio():
    c=json.loads((Path(__file__).parents[1]/'examples/Hydra_OdinII_041.json').read_text())
    _,tr,_=generate(c)
    assert {x['pitch'] for x in tr['Rhythm L']['midi_notes'] if x['art']=='keyswitch'}=={12,13}
    r=tr['Rhythm R']['midi_notes']
    assert {x['art'] for x in r}=={'picked','palm_mute'}
    assert all(10<=x['velocity']<=34 if x['art']=='palm_mute' else 35<=x['velocity']<=125 for x in r)
    c['guitar_tracks']['Rhythm R']['articulation_overrides']=[{'bar':1,'step':1,'articulation':'tap'}]
    with pytest.raises(ValueError):generate(c)
