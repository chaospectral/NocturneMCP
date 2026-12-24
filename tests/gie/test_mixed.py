import json,tempfile,unittest
from pathlib import Path
from nocturne.gie.core import generate,compile_guitar,event,GM_PREVIEW
from nocturne.gie.midi import read_notes
from nocturne.gie.export import make_package,verify_package
class Mixed(unittest.TestCase):
 def cfg(self):
    c=json.loads((Path(__file__).parents[2]/'examples/mixed_instruments_demo.json').read_text())
    c['sections']=[dict(name='A',bars=1,pattern='riff',root=40,scale='phrygian'),dict(name='B',bars=1,pattern='solo',root=47,scale='harmonic-minor')]
    return c
 def confirmed(self):
    c=self.cfg()
    c['palette']={'ready':True,'evidence':'UNIT TEST ONLY','guitar':'fixture','drums':'fixture','preview_or_kemper':'fixture'}
    c['drum_map']={'confirmed':True,'source':'fixture','notes':GM_PREVIEW}
    for i,(name,x) in enumerate(c['guitar_tracks'].items()):
        x.update(version='test',preset='test',tuning_confirmed=True)
        x['guitar_map']={'instrument':x['instrument'],'confirmed':True,'source':'test fixture not actual keys','articulations':{a:{'kind':'keyswitch','note':i*6+j,'latching':True} for j,a in enumerate(('picked','palm_mute','tap','hammer_on','pull_off'))}}
    return c
 def test_profiles_and_pitch(self):
    _,t,_=generate(self.cfg())
    l,r=t['Rhythm L'],t['Rhythm R'];self.assertEqual(l['profile']['instrument'],'hydra');self.assertEqual(r['profile']['instrument'],'odin3')
    self.assertEqual([n['pitch'] for n in l['notes']],[n['pitch'] for n in r['notes']])
    self.assertNotEqual(l['notes'],r['notes']);self.assertEqual(len(t['Lead Tapping Solo']['profile']['tuning']),9)
 def test_independent_maps(self):
    c=self.confirmed();_,t,_=generate(c,False)
    switch=lambda tr:{n['pitch'] for n in tr['midi_notes'] if n['art']=='keyswitch'}
    self.assertEqual(switch(t['Rhythm L']),{0});self.assertEqual(switch(t['Rhythm R']),{6})
    c['guitar_tracks']['Rhythm R']['guitar_map']['instrument']='hydra'
    with self.assertRaisesRegex(ValueError,'mismatch'):generate(c,False)
 def test_overlap_retrigger(self):
    a=[event(0,110,60,90,'picked',string=1),event(120,110,63,90,'hammer_on',string=1),event(240,110,60,90,'pull_off',string=1)]
    m={'picked':{'kind':'keyswitch','note':1,'latching':True,'velocity_band':[64,126]},'hammer_on':{'kind':'keyswitch','note':6,'latching':True,'retrigger':True,'auto_reset':True,'overlap_ticks':10,'allow_during_previous':True},'pull_off':{'kind':'keyswitch','note':6,'latching':True,'retrigger':True,'auto_reset':True,'overlap_ticks':10,'allow_during_previous':True}}
    ns,_=compile_guitar(a,m,False)
    mus=[n for n in ns if n['art']!='keyswitch'];self.assertEqual(mus[0]['duration'],130);self.assertEqual(mus[1]['duration'],130)
    self.assertEqual(len([n for n in ns if n['art']=='keyswitch' and n['pitch']==6]),2)
 def test_export_native_and_clean(self):
    c=self.confirmed()
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        # opaque fixture, not valid Cubase map and not claimed native verification
        (p/'my.expressionmap').write_text('<TEST_FIXTURE/>')
        c['guitar_tracks']['Rhythm L']['native_expressionmap']='my.expressionmap'
        make_package(c,p/'result',False,p)
        o=p/'result';raw,_=read_notes(o/'Rhythm_L.mid');clean,_=read_notes(o/'Rhythm_L_Cubase_Expression.mid')
        self.assertGreater(len(raw),len(clean))
        self.assertTrue(all(n['pitch']>=40 for n in clean))
        self.assertEqual((o/'Rhythm_L_UserExport.expressionmap').read_bytes(),(p/'my.expressionmap').read_bytes())
        self.assertTrue(verify_package(o)['hashes_ok'])
        self.assertIn('articulation',(o/'Rhythm_L_Articulations.csv').read_text(encoding='utf-8-sig'))
 def test_override(self):
    c=self.cfg();c['guitar_tracks']['Rhythm R']['articulation_overrides']=[{'bar':1,'step':0,'articulation':'palm_mute_half'}]
    _,t,_=generate(c);self.assertEqual(t['Rhythm R']['notes'][0]['art'],'palm_mute_half');self.assertEqual(t['Rhythm L']['notes'][0]['art'],'picked')
if __name__=='__main__':unittest.main()
