from nocturne.gie.core import generate,compile_guitar,event
from nocturne.gie.instruments import studio_rules
from pathlib import Path
import pytest,json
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
