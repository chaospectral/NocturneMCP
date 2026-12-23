"""Measured palette and integrated guitar tools. Explicit REAPER probes and palette writes."""
from pathlib import Path
from itertools import combinations
import hashlib, json, uuid
from .registry import op
from .audio.timbre import constraints

def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,default=str).encode()).hexdigest()

def spectrum(path):
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(path) as f:
        if f.samplerate<8000 or f.channels>8 or f.frames>f.samplerate*900:
            raise ValueError("Unsupported test length, channel count or sample rate")
        freq=np.fft.rfftfreq(4096,1/f.samplerate)
        edges=[0,40,80,160,320,640,1280,2560,5120,10240,1e6]
        power=np.zeros(len(freq))
        total=0.
        sha=hashlib.sha256()
        for block in f.blocks(blocksize=4096,fill_value=0,always_2d=True):
            sha.update(block.tobytes())
            total+=float((block**2).sum())
            power+=np.abs(np.fft.rfft(block*np.hanning(4096)[:,None],axis=0)).__pow__(2).mean(axis=1)
        if not np.isfinite(total) or not f.frames or total/(f.frames*f.channels)<1e-10 or not power.sum():
            raise ValueError("Silent or invalid audio")
        return sha.hexdigest(),np.histogram(freq,bins=edges,weights=power)[0]/power.sum()

def interaction(vectors):
    import numpy as np
    result=[]
    for a,b in combinations(vectors,2):
        both=np.minimum(vectors[a],vectors[b])
        i=int(both.argmax())
        result.append(dict(roles=[a,b],overlap=round(float(both.sum()),4),
          dominant_shared_band=['<40','40-80','80-160','160-320','320-640','640-1280','1280-2560','2560-5120','5120-10240','>10240'][i],
          review=bool(both.sum()>=.72)))
    return result

from .ezdrummer import EZDrums

class Production(EZDrums):
    def _live_state(self,track,fx):
        scan=self.plugin_get_parameters(track,fx)
        if not scan.get('params') or len(scan['params'])!=scan.get('count'):
            raise ValueError('No complete parameter scan')
        return digest([scan.get('preset'),[(x['index'],x['name'],round(x['normalized'],6),x.get('display') if scan.get('normalized_suspect') and x['index']<256 else None) for x in scan['params']]])

    @op('palette','Measure one role on a dedicated empty instrument track and save its state. No existing MIDI items allowed.',high_level=True,mutates_reaper=True)
    def palette_probe(self,role:str,track_guid:str,fx_guid:str,low:int=36,high:int=84,gap_s:float=10)->dict:
        return self._measure_role(role,track_guid,fx_guid,low,high,gap_s)

    def _measure_role(self,role,track_guid,fx_guid,low,high,gap_s,drum=None):
        p=self._p()
        if not role.strip() or not 0<=low<high<=127 or high-low<12 or not 12<=(low+high)//2<=120 or not 1<=gap_s<=40:
            raise ValueError('Invalid role, pitch or gap')
        tr=next(t for t in self._b().lua('project_info')['tracks'] if t['guid']==track_guid)
        if tr['items'] or tr['mute'] or not any(x['guid']==fx_guid and x['enabled'] for x in tr['fx']):
            raise ValueError('Use a dedicated empty unmuted track with enabled instrument')
        if not drum and any(x['guid']==fx_guid and 'ezdrummer' in x.get('name','').lower() for x in tr['fx']):
            raise ValueError('Use ezdrummer_probe with a confirmed kit map')
        token='probe_'+uuid.uuid4().hex
        backup=self.cfg.ws/'backups'/(token+'.RPP')
        if not self._b().lua("snapshot_copy",path=str(backup)).get("written") or not backup.stat().st_size:raise ValueError('Snapshot failed')
        before=self._live_state(track_guid,fx_guid)
        saved=self.plugin_save_state(track_guid,fx_guid,token)
        prof=self._measure_hits(track_guid,token,*drum) if drum else self.sound_design_analyze_timbre(track_guid,role,token,[low,high],gap_s)
        if self._live_state(track_guid,fx_guid)!=before: raise ValueError('Patch changed during measurement')
        if prof.get('silent'):raise ValueError('Silent instrument')
        sha,_=spectrum(prof['source_render'])
        proof=dict(track=track_guid,fx=fx_guid,patch=before,pcm=sha,state=saved['saved'],
                   snapshot=hashlib.sha256(Path(saved['saved']).read_bytes()).hexdigest(),profile=prof)
        self.memory.remember(p.id,'palette',role,proof)
        if drum:
            self.memory.remember(p.id,'timbre_profile',role,prof)
        return dict(role=role,kit=prof.get('ezdrummer'),hit_peaks_dbfs=prof.get('hit_peaks_dbfs'),render=prof['source_render'],state=saved['saved'],constraints=prof['constraints'],
                    release_truncated=prof.get('release_exceeds_capture'))

    @op('palette','Compare measured role spectra and current live patches. Overlap is a review indicator, not a listening test.',high_level=True)
    def palette_status(self,roles:list[str],reviewed_pairs:list[list[str]]|None=None)->dict:
        if not roles or len(set(roles))!=len(roles):raise ValueError('Provide distinct required roles')
        records={x['key']:x['value'] for x in self.memory.recall(self._p().id,'palette')}
        errors={}; vectors={}; rules={}
        for role in roles:
            try:
                if role not in records: raise ValueError('Run palette_probe')
                x=records[role]; prof=x['profile']
                tr=next((t for t in self._b().lua('project_info')['tracks'] if t['guid']==x['track']),None)
                if not tr or tr['mute'] or not any(f['guid']==x['fx'] and f['enabled'] for f in tr['fx']):raise ValueError('Missing, muted or bypassed role')
                if prof.get('release_exceeds_capture'): raise ValueError('Repeat with longer gap_s')
                if not prof.get('events_analyzed'):raise ValueError('Missing measured events')
                if hashlib.sha256(Path(x['state']).read_bytes()).hexdigest()!=x['snapshot']:raise ValueError('Snapshot changed')
                sha,v=spectrum(prof['source_render'])
                if sha!=x['pcm'] or self._live_state(x['track'],x['fx'])!=x['patch']:raise ValueError('Audio or parameters changed')
                vectors[role]=v
                rules[role]=constraints(prof,self._p().tempo_map.bpm_at(0))
            except Exception as e:errors[role]=str(e)
        if not errors and len({records[r]['track'] for r in roles})!=len(roles):
            errors['bindings']='Use separate tracks per role'
        matrix=interaction(vectors)
        pending=[r['roles'] for r in matrix if r['review'] and not any(set(a)==set(r['roles']) for a in reviewed_pairs or [])]
        return dict(PALETTE_READY=not errors and not pending,errors=errors,interaction=matrix,
                    review_together=pending,constraints=rules,CUBASE_LOCK=True)

    @op('guitar','Integrated GIE capabilities and mapping templates. No hardware detection.',high_level=True)
    def gie_capabilities(self)->dict:
        from .gie.core import GENRES,TUNINGS
        from .gie.instruments import PROFILES
        return dict(version='0.2.0',genres=sorted(GENRES),tunings=TUNINGS,profiles={k:v for k,v in PROFILES.items() if k in ('hydra','odin2','odin2_keys','custom')},
                    per_track_guitar_mapping=True,meter='4/4',tempo='45-240 constant',CUBASE_LOCK=True)

    @op('guitar','Return observed Hydra and Odin II Swift and B keyswitch diagnostic maps. Audio validation is pending.',high_level=True)
    def gie_studio_maps(self)->dict:
        from .gie.instruments import studio_rules, odin_slide_profile
        return dict(odin_repick=dict(source='untitled(6).wav',attacks=16,ks=24,midi=64,bpm=80,velocity=94,step_ticks=90,gate_ticks=70,ppq=480,ks19_held_attacks=1,ks19_short_attacks=1,config='odin_repick_bars'),unison_test=dict(verified=False,octave_verified=True,tremolo_verified=False,mode='opt_in',source='untitled(5).wav',odin_calibration='Guitar1_B_SWIFT_OFF_DROP_OFF',instrument='odin2_keys',parameter='odin_note_shift',default=0,test=12,hydra=0,keyswitch_shift=0),odin2_slide_measurements=odin_slide_profile(),odin2_keys=studio_rules("odin2_keys"),odin2=studio_rules('odin2'),hydra=studio_rules('hydra'),
                    evidence='Hydra 3.5 Articulations and Odin II Guitar 1 INFO Swift ON/OFF, calibration B',
                    audio_verified=False,odin2_keyswitch_numbers_verified=False,reported_indicator_notes=[22,27],keys_demo="examples/Hydra_OdinII_042.json",
                    demo='examples/Hydra_OdinII_041.json',CUBASE_LOCK=True)

    def _gie_path(self,path):
        root=(self.cfg.ws/'gie').resolve()
        p=(root/path).resolve()
        if not p.is_relative_to(root) or not root.is_relative_to(self.cfg.ws.resolve()):raise ValueError('Outside workspace/gie')
        return p

    @op('guitar','Generate GIE MIDI, articulation CSV and Cubase expression guides. Paths under workspace/gie. Preview by default.',high_level=True)
    def gie_generate(self,config_path:str,output_dir:str,confirmed:bool=False)->dict:
        from .gie.export import make_package
        p=self._gie_path(config_path)
        if p.stat().st_size>1000000:raise ValueError('Oversized config')
        return make_package(json.loads(p.read_text(encoding='utf-8-sig')),self._gie_path(output_dir),not confirmed,p.parent)

    @op('guitar','Verify GIE output hashes, not DAW playback.',high_level=True)
    def gie_verify_package(self,output_dir:str)->dict:
        from .gie.export import verify_package
        return verify_package(self._gie_path(output_dir))

    @op('guitar','Measure PCM WAV within workspace/gie.')
    def gie_analyze_wav(self,wav_path:str)->dict:
        from .gie.audio import analyze
        return analyze(self._gie_path(wav_path))

    @op('production','Write the measured composition to the same empty REAPER palette tracks after snapshot. Requires a saved dedicated RPP, matching tempo and no previous items.',high_level=True,mutates_reaper=True)
    def palette_write(self,expected_rpp:str,reviewed_pairs:list[list[str]]|None=None)->dict:
        from .reaper.sync import build_push_args,verify_project_midi
        from .compose import cubase_rules
        p=self._p()
        bindings={x['key']:x['value'] for x in self.memory.recall(p.id,'palette')}
        roles=[t.role for t in p.tracks if t.role not in ('harmony_guide',cubase_rules.CHORDS_ROLE)]
        if 'rhythm' in roles:
            kit=bindings.get('rhythm',{}).get('profile',{}).get('ezdrummer')
            if kit:
                for tr in p.tracks:
                    if tr.role=='rhythm' and any(n.pitch not in kit['notes'].values() or n.channel!=kit['channel']-1 for c in tr.clips for n in c.notes):
                        raise ValueError('Rhythm events outside confirmed kit map/channel')
        status=self.palette_status(roles,reviewed_pairs)
        if not status['PALETTE_READY']:return status
        b=self._b()
        ctx=b.lua('project_info')
        targets={bindings[r]['track'] for r in roles}
        if not expected_rpp or ctx['current_path']!=expected_rpp or not Path(expected_rpp).is_file():
            raise ValueError('Save a separate palette RPP first and supply its exact current_path')
        if len(targets)!=len(roles) or targets!={t['guid'] for t in ctx['tracks']} or any(t['items'] for t in ctx['tracks']) or ctx['markers']:
            raise ValueError('Use only dedicated empty palette tracks in a separate RPP without markers')
        if any(b.lua('read_envelopes',track=g).get('envelopes') for g in targets):
            raise ValueError('Existing envelopes: refusing overwrite')
        if abs(ctx.get('base_bpm',p.tempo_map.bpm_at(0))-p.tempo_map.bpm_at(0))>.001:raise ValueError('Set the project tempo first')
        if len(ctx['tempo_markers'])>1 or len(p.tempo_map.points)!=1 or len(p.tempo_map.time_sigs)!=1:
            raise ValueError('Only a constant tempo palette is supported')
        backup=self.cfg.ws/'backups'/('palette_'+uuid.uuid4().hex+'.RPP')
        if not b.lua('snapshot_copy',path=str(backup)).get('written') or not backup.stat().st_size:
            raise ValueError('Snapshot failed')
        if p.harmony and p.blocks:cubase_rules.apply_all(p)
        args=build_push_args(p,new_tab=False,region_prefix='RMIM: ')
        tracks={t.id:t for t in p.tracks}
        jobs=args['tracks']
        args['tracks']=[j for j in jobs if tracks[j['rmim_id']].role not in roles]
        for j in args['tracks']:j['mute']=True
        if b.lua('project_info')['current_path']!=expected_rpp:raise ValueError('Project changed')
        saved=b.lua('push_arrangement',expect_project_path=expected_rpp,**args)
        undo=saved.pop('undo',None)
        for item in saved['tracks']:tracks[item['rmim_id']].reaper_guid=item['guid']
        done=[]
        try:
            for j in jobs:
                t=tracks[j['rmim_id']]
                if t.role not in roles:continue
                g=t.reaper_guid=bindings[t.role]['track']
                for c in j['clips']:
                    done.append((g,'delete_clips',dict(clip_ids=[c['id']])))
                    b.lua('insert_clip',expect_project_path=expected_rpp,track=g,rmim_clip_id=c['id'],**{k:v for k,v in c.items() if k!='id'})
                for e in j['envelopes']:
                    done.append((g,'write_envelope',dict(target=e['target'],points=[],clear=True)))
                    b.lua('write_envelope',expect_project_path=expected_rpp,track=g,clear=False,**e)
        except Exception as e:
            # the palette was empty before: take back every item and envelope, then the chords track
            left=[]
            for g,name,kw in reversed(done):
                try:b.lua(name,expect_project_path=expected_rpp,track=g,**kw)
                except Exception as x:left.append(str(x))
            try:b.lua('undo_push',undo=undo)
            except Exception as x:left.append(str(x))
            raise RuntimeError(f'palette_write failed: {e}. '+(f'Not fully undone: {left}; snapshot: {backup}' if left else 'Palette restored to empty')) from e
        self._save()
        return dict(snapshot=str(backup),midi=verify_project_midi(b,p).as_dict(),CUBASE_LOCK=True,
                    next='Check automation, mix and save RPP before export')

    @op('production','Read live FX order, parameters, bypass, raw envelopes and levels for bound project tracks, for editable transfer.',needs_reaper=True,high_level=True)
    def production_capture(self,expected_rpp:str)->dict:
        p=self._p()
        b=self._b()
        ctx=b.lua('project_info')
        if not expected_rpp or expected_rpp!=ctx['current_path']:raise ValueError('RPP mismatch')
        lookup={t.reaper_guid:t.id for t in p.tracks if t.reaper_guid}
        data={}
        for t in ctx['tracks']:
            g=t['guid']
            chain=[]
            for fx in t['fx']:
                scan=self.plugin_get_parameters(g,fx['guid'])
                chain.append(dict(**fx,scan=scan,complete=len(scan['params'])==scan['count']))
            data[g]=dict(track_id=lookup.get(g),name=t['name'],volume=t['volume'],pan=t['pan'],mute=t['mute'],
                         chain=chain,routing=b.lua('production_routing',track=g,expect_project_path=expected_rpp),envelopes=b.lua('read_envelopes',track=g)['envelopes'])
        from .reaper.sync import verify_project_midi
        midi_check=verify_project_midi(b,p).as_dict()
        after=b.lua('project_info')
        if after['current_path']!=expected_rpp or after['state_count']!=ctx['state_count']:raise ValueError('Session changed during scan')
        if not lookup or not set(lookup)<=set(data):raise ValueError('No matching bound tracks')
        self.memory.remember(p.id,'production','live',dict(project=expected_rpp,state_count=ctx['state_count'],
            tracks=data,midi_check=midi_check,point_order=['QN','raw_value','shape_code','tension','seconds'],ir_hash=digest(p.model_dump(mode='json'))))
        return dict(captured_tracks=len(data),midi_check=midi_check,unbound=[g for g in data if g not in lookup],CUBASE_LOCK=True)
