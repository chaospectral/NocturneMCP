"""Safe fresh package output, hash manifest and text bridge to REAPER."""
import json,hashlib,re
from pathlib import Path
from .core import generate,require
from .midi import write,PPQ
from .expression import emit
def make_package(config,out,preview=True,base_dir=Path('.')):
    c,tracks,markers=generate(config,preview,base_dir)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    status='DIAGNOSTIC_ONLY' if preview else 'PLAN_WITH_USER_CONFIRMED_MAPS_DAW_UNVERIFIED'
    manifest={'status':status,'preview':preview,'bpm':c['bpm'],'bars':c['bars'],'ppq':PPQ,'meter':'4/4','genre':c['genre'],'tuning':c['tuning'],'seed':c['seed'],
              'markers':markers,'tracks':{},'palette':c.get('palette',{}),'guitar_map':c.get('guitar_map',{}),'drum_map':c.get('drum_map',{}),
              'limitations':['No DAW/audio or hardware verification','Guitar string/fret metadata is advisory unless a library actually supports string selection','MIDI guides muted by REAPER importer; in other DAWs manually mute','Reamp pending; no Cubase unlock','Constant tempo 4/4; no continuous pitch bend; confirmed per-note legato overlap optional','Groove-mode limb validation is not claimed'],
              'CUBASE_LOCK':True,'KEMPER_PENDING':True}
    payload=[];cubase_payload=[];tsv=[f'GIE1\t{c["bpm"]}\t{c["bars"]}\t{int(preview)}\t{PPQ}']
    for tick,name in markers:tsv.append(f'M\t{tick}\t{name}')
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
        tsv.append(f'T\t{name}\t{tr["role"]}\t{int(tr["muted"])}\t{tr["pan"]}\t{ch}')
        for n in tr['midi_notes']:tsv.append('N\t'+'\t'.join(str(n[k]) for k in ('tick','duration','pitch','velocity'))+'\t'+str(int(n['art']=='keyswitch')))
        for v in tr['cc']:tsv.append('C\t'+'\t'.join(str(v[k]) for k in ('tick','cc','value')))
    (out/'all_tracks.mid').write_bytes(write(payload,c['bpm'],c['bars'],markers))
    (out/'Cubase_Expression_Tracks.mid').write_bytes(write(cubase_payload,c['bpm'],c['bars'],markers))
    (out/'reaper_import.tsv').write_text('\n'.join(tsv)+'\n',encoding='utf-8')
    (out/'events.json').write_text(json.dumps({k:v['notes'] for k,v in tracks.items()},ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'config.json').write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
    manifest['sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in out.iterdir() if p.is_file()}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'path':str(out.resolve()),'status':status,'tracks':manifest['tracks'],'bars':c['bars'],'CUBASE_LOCK':True}
def verify_package(out):
    out=Path(out);m=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    errors=[]
    for name,h in m['sha256'].items():
        if Path(name).name!=name:errors.append('unsafe path');continue
        p=out/name
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:errors.append(name)
    return {'hashes_ok':not errors,'errors':errors,'DAW_VERIFIED':False,'CUBASE_LOCK':True}
