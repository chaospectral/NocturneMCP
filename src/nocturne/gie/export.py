"""Fresh package folder with MIDI, tables and a hash manifest."""
import json,hashlib,re
from pathlib import Path
from .core import generate
from .midi import write,PPQ
from .expression import emit
def make_package(config,out,preview=True,base_dir=Path('.')):
    c,tracks,markers=generate(config,preview,base_dir)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    status='DIAGNOSTIC_ONLY' if preview else 'PLAN_WITH_USER_CONFIRMED_MAPS_DAW_UNVERIFIED'
    manifest={'status':status,'preview':preview,'bpm':c['bpm'],'bars':c['bars'],'ppq':PPQ,'meter':'4/4','genre':c['genre'],'tuning':c['tuning'],'seed':c['seed'],
              'markers':markers,'tracks':{},'palette':c.get('palette',{}),'guitar_map':c.get('guitar_map',{}),'drum_map':c.get('drum_map',{}),
              'limitations':['No DAW/audio or hardware verification','Guitar string/fret metadata is advisory unless a library actually supports string selection','Mute the two MIDI guides in Cubase by hand','Reamp pending','Constant tempo 4/4; no continuous pitch bend; confirmed per-note legato overlap optional','Groove-mode limb validation is not claimed'],
              'KEMPER_PENDING':True}
    payload=[];cubase_payload=[]
    for name,tr in tracks.items():
        slug=re.sub(r'[^A-Za-z0-9]+','_',name).strip('_')
        ch=9 if tr['role']=='drums' else tr.get('profile',{}).get('channel',0)
        payload.append((name,tr['midi_notes'],tr['cc'],ch))
        f=slug+'.mid';(out/f).write_bytes(write([payload[-1]],c['bpm'],c['bars'],markers))
        manifest['tracks'][name]={k:v for k,v in tr.items() if k not in ('notes','midi_notes','cc')}
        manifest['tracks'][name].update(file=f,events=len(tr['notes']),midi_notes=len(tr['midi_notes']))
        if tr['role']=='guitar':
            manifest['tracks'][name]['expression_map']=emit(out,slug,name,tr,c,markers,preview,base_dir)
            cubase_payload.append((name,[n for n in tr['midi_notes'] if n['art']!='keyswitch'],[],ch))
        else:cubase_payload.append(payload[-1])
    (out/'all_tracks.mid').write_bytes(write(payload,c['bpm'],c['bars'],markers))
    (out/'Cubase_Expression_Tracks.mid').write_bytes(write(cubase_payload,c['bpm'],c['bars'],markers))
    (out/'events.json').write_text(json.dumps({k:v['notes'] for k,v in tracks.items()},ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'config.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest['sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'path':str(out.resolve()),'status':status,'tracks':manifest['tracks'],'bars':c['bars']}
def verify_package(out):
    out=Path(out);m=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    errors=[]
    for name,h in m['sha256'].items():
        if Path(name).name!=name:errors.append('unsafe path');continue
        p=out/name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:errors.append(name)
    return {'hashes_ok':not errors,'errors':errors,'DAW_VERIFIED':False}
