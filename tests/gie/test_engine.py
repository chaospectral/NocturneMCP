import unittest,tempfile,json,struct,wave,math
from pathlib import Path
from nocturne.gie.core import *
from nocturne.gie.midi import write,read_notes
from nocturne.gie.export import make_package,verify_package
from nocturne.gie.audio import analyze
class Engine(unittest.TestCase):
 def short(self,genre='symphonic-black',bpm=160,tuning='E-standard'):
    t=TUNINGS[tuning];return {'genre':genre,'bpm':bpm,'tuning':tuning,'sections':[dict(name='A',bars=2,pattern='riff',root=t[0],scale='phrygian'),dict(name='B',bars=2,pattern='solo',root=t[0],scale='harmonic-minor')]}
 def test_matrix(self):
    for g in GENRES:
     for t in TUNINGS:
      for bpm in (60,160,240):
       c,tracks,markers=generate(self.short(g,bpm,t))
       l,r=tracks['Rhythm L']['notes'],tracks['Rhythm R']['notes']
       self.assertEqual([n['pitch'] for n in l],[n['pitch'] for n in r])
       self.assertNotEqual(l,r)
       for name,tr in tracks.items():
        for n in tr['notes']:self.assertTrue(0<=n['tick']<c['bars']*BAR and n['tick']+n['duration']<=c['bars']*BAR)
       self.assertTrue(tracks['BASS MIDI GUIDE']['muted'] and tracks['VOCAL MIDI GUIDE']['muted'])
       self.assertIn('tap',{n['art'] for n in tracks['Lead Tapping Solo']['notes']})
       validate_drum(tracks['EZdrummer 3']['notes'],bpm)
 def test_power_and_tapping(self):
    c,t,_=generate(self.short('death'))
    l=t['Rhythm L']['notes'];self.assertTrue(any(a['tick']==b['tick'] and a['string']!=b['string'] for a,b in zip(l,l[1:])))
    for n in t['Lead Tapping Solo']['notes']:
     if n['art']=='tap': self.assertEqual(n['hand'],'RH')
    self.assertTrue({'tap','hammer_on','pull_off'} <= {n['art'] for n in t['Lead Tapping Solo']['notes']})
 def test_confirmed_gate(self):
    c=self.short()
    with self.assertRaises(ValueError): generate(c,False)
    # Fictional mapping is test fixture only, never a library preset.
    c['palette']={'ready':True,'evidence':'TEST FIXTURE','guitar':'TEST','drums':'TEST','preview_or_kemper':'TEST'}
    c['guitar_map']={'confirmed':True,'source':'TEST FIXTURE','articulations':{a:{'kind':'keyswitch','note':i,'latching':True} for i,a in enumerate(('picked','tap','hammer_on','pull_off','palm_mute'))}}
    c['drum_map']={'confirmed':True,'source':'TEST FIXTURE','notes':GM_PREVIEW}
    _,t,_=generate(c,False);self.assertTrue(any(n['art']=='keyswitch' for n in t['Lead Tapping Solo']['midi_notes']))
    c['guitar_map']['articulations'].pop('tap')
    with self.assertRaisesRegex(ValueError,'tap'): generate(c,False)
 def test_roundtrip_and_hash(self):
    with tempfile.TemporaryDirectory() as tmp:
     p=Path(tmp)/'d';make_package(self.short(),p);self.assertTrue(verify_package(p)['hashes_ok'])
     ns,end=read_notes(p/'Lead_Tapping_Solo.mid');self.assertGreater(len(ns),0);self.assertEqual(end,4*BAR)
     (p/'events.json').write_text('tampered');self.assertFalse(verify_package(p)['hashes_ok'])
     with self.assertRaises(FileExistsError):make_package(self.short(),p)
 def test_grooves(self):
    with tempfile.TemporaryDirectory() as tmp:
     p=Path(tmp);sample=[event(0,60,36,104),event(480,70,38,88),event(720,50,42,65)]
     (p/'groove.mid').write_bytes(write([('Groove',sample,[],9)],160,1))
     c=self.short();c['drum_mode']='groove'
     for s in c['sections']:s.update(groove_file='groove.mid',groove_bars=1)
     _,t,_=generate(c,True,p)
     d=t['EZdrummer 3']['notes'];self.assertEqual(len(d),12);self.assertEqual(d[3]['tick'],BAR);self.assertEqual(d[1]['velocity'],88)
     c['sections'][0]['groove_file']='../bad.mid'
     with self.assertRaises(ValueError):generate(c,True,p)
 def test_pcm(self):
    with tempfile.TemporaryDirectory() as tmp:
     p=Path(tmp)/'x.wav'
     with wave.open(str(p),'wb') as w:
      w.setparams((1,2,8000,0,'NONE','not compressed'))
      w.writeframes(struct.pack('<8000h',*[round(16000*math.sin(2*math.pi*440*i/8000)) for i in range(8000)]))
     a=analyze(p);self.assertAlmostEqual(a['duration_s'],1);self.assertAlmostEqual(a['peak_dbfs'][0],-6.23,places=1);self.assertEqual(a['clip_samples'],[0])
if __name__=='__main__':unittest.main()
