"""Kit-specific percussion for the normal Nocturne composition path. No GIE dependency."""
import math, random, uuid
from pathlib import Path
from .registry import op
from .ir.model import Project, Track, Clip, NoteEv, TempoPoint, TempoMap
from .midi.smf import export_project, read_smf, compare_notes

CANDIDATES=dict(kick=36,snare=38,hat_closed=42,hat_open=46,tom_low=45,tom_high=50,ride=51,crash=49,rim=37)
STYLES={'dark_ambient':'sparse','ritual_ambient':'ritual','dark_berlin_school':'pulse',
        'dark_synthwave':'synthwave','darkwave':'darkwave','ethereal_darkwave':'darkwave',
        'dungeon_synth':'ritual','dark_cinematic':'cinematic'}
KINDS=sorted(set(STYLES.values()))

def check_map(notes):
    if not isinstance(notes,dict) or not notes or set(notes)-set(CANDIDATES):
        raise ValueError('Specify a nonempty subset of '+str(list(CANDIDATES)))
    if not all(type(n)==int and 0<=n<=127 for n in notes.values()) or len(set(notes.values()))!=len(notes):
        raise ValueError('Use distinct MIDI numbers 0..127')
    return notes

def groove(notes,bars,kind,density,seed,fill=True,channel=10,meter=4):
    check_map(notes)
    if kind not in KINDS or not 1<=bars<=512 or not 0<=density<=1 or not 1<=channel<=16 or meter not in (3,4):
        raise ValueError('Check kind, bars 1..512, density 0..1, channel 1..16 and meter 3/4 or 4/4')
    rng=random.Random(seed)
    events=[]
    if density==0:return events
    for i in range(bars):
        total=meter*4
        hands=set()
        def hit(role,step,v):
            if role not in notes or step>=total:return
            if role!='kick':
                if step in hands:return
                hands.add(step)
            onset=i*meter+step/4
            if step%4:onset+=rng.uniform(-.012,.012)
            events.append(dict(pitch=notes[role],channel=channel-1,start=round(onset,6),duration=.105,
                               velocity=max(1,min(127,round(v*(.62+.45*density))+rng.randint(-4,4)))))
        end=fill and bars>1 and i==bars-1 and density>=.45
        def drum(*names):return next((n for n in names if n in notes),None)
        low=drum('tom_low','kick','snare')
        high=drum('tom_high','rim','snare','tom_low')
        if end:
            hit(high,total-4,76)
            if density>.7:hit(high,total-3,57)
            hit(low,total-2,89)
        if kind=='sparse':
            if i%2==0 or density>.7:hit(low,0,65)
            if i%4==3 and density>.35:hit(high,total-6,46)
        elif kind in ('ritual','cinematic'):
            hit('kick',0,86)
            hit(low,0,87)
            if i%2 or density>.55:hit(high,6,63)
            if density>.35:hit(low,total-4,79)
            if i%4==2:hit(high,total-2,54)
            if kind=='cinematic' and density>.65:hit('crash',4,73)
        else:
            hit('kick',0,96)
            if kind=='synthwave':
                for k in range(4,total,4):hit('kick',k,87)
            elif kind=='darkwave':
                hit('kick',8 if i%2==0 else 6,89)
                if i%4==2:hit('kick',total-2,72)
            elif i%2:hit('kick',total-6,78)
            if kind!='pulse':
                for k in range(4,total,8):hit(drum('snare','rim'),k,93)
                if i%2 and density>.6:hit('snare',3,39)
            elif density>.45:hit(drum('rim','tom_high','snare'),total-4,64)
            for k in range(0,total,2):
                if density<.4 and k%4==0:continue
                cym=drum('ride','hat_closed') if i%8>=6 else drum('hat_closed','ride')
                if k==total-2 and i%4==3 and 'hat_open' in notes:cym='hat_open'
                hit(cym,k,49 if k%4 else 68)
    return sorted(events,key=lambda e:(e['start'],e['pitch']))

def test_plan(notes,channel,bpm,gap):
    check_map(notes)
    if not 1<=channel<=16 or not 1<=gap<=20 or not 20<=bpm<=320:raise ValueError('Check channel, tempo or gap')
    events=[];hits=[];t=.5
    for role,pitch in notes.items():
        for velocity in (40,80,100,120):
            events.append(dict(kind='single',pitches=[pitch],role=role,start_s=t,off_s=t+.12,window_end_s=t+gap+.12,velocity=velocity))
            hits.append(dict(pitch=pitch,start=t*bpm/60,duration=.12*bpm/60,velocity=velocity,channel=channel-1))
            t+=gap+.12
    return dict(length_s=t,tempo_bpm=bpm,events=events,notes=hits)

def midi_file(root,hits,bpm,channel,label,bars=None):
    if not hits:raise ValueError('No playable hits. Check routing, map or density.')
    name=label+'_'+uuid.uuid4().hex
    p=Project(title=name,tempo_map=TempoMap(points=[TempoPoint(beat=0,bpm=bpm)]))
    clip=Clip(name=label,length=max(n['start']+n['duration'] for n in hits),notes=[NoteEv(**n) for n in hits])
    p.tracks=[Track(name=label,role='rhythm',clips=[clip],midi_channel=channel-1)]
    path=Path(root)/'exports'/'Tests'/f'{name}.mid'
    export_project(p,path)
    if bars is not None:
        import mido
        smf=mido.MidiFile(path)
        for track in smf.tracks:
            length=4*bars*smf.ticks_per_beat
            if track[-1].type!='end_of_track' or sum(e.time for e in track)>length:raise ValueError('Invalid MIDI length')
            track[-1].time+=length-sum(e.time for e in track)
        smf.save(path)
    actual=read_smf(path)['tracks'][1]
    result=compare_notes(clip.notes,actual['notes'])
    if not result['exact'] or actual.get('hanging_notes'):raise ValueError('MIDI readback failed')
    return dict(path=str(path),hits=len(hits),midi_verified=True,audio_verified=False)

def hit_peaks(path, plan):
    """Peak of every test hit in dBFS; a silent hit means that the kit has nothing on this key."""
    import soundfile as sf
    import numpy as np
    peaks={}
    with sf.SoundFile(path) as f:
        for e in plan['events']:
            f.seek(min(f.frames,round(f.samplerate*e['start_s'])))
            win=f.read(round(.25*f.samplerate))
            if not len(win):raise ValueError('Truncated audio')
            level=float(np.max(abs(win)))
            if not math.isfinite(level) or level<1e-5:raise ValueError('Silent/invalid hit '+e['role'])
            peaks.setdefault(e['role'],[]).append(round(20*math.log10(level),2))
    return peaks

class EZDrums:
    @op('drums','Is EZdrummer installed in Cubase? Searches its plug-in list. Never loads or assumes a kit.',needs_cubase=True,high_level=True)
    def ezdrummer_scan(self)->dict:
        rows=self.plugin_scan('ezdrummer','instrument')['plugins']
        return dict(candidates=[{k:x[k] for k in ('name','vendor','version')} for x in rows],version_and_kit_verified=False,styles=STYLES,
                    next='The user opens EZdrummer on an instrument track and names the kit. Then ezdrummer_midi (test) and ezdrummer_probe.')

    @op('drums','Make an editable MIDI file: a test of single hits (kind=test, for ezdrummer_probe) or a groove. The default notes are General MIDI guesses. bpm = tempo of the Cubase project. Nothing changes in Cubase.',high_level=True)
    def ezdrummer_midi(self,kind:str='test',notes:dict|None=None,bars:int=8,bpm:float=80,density:float=.55,seed:int=1,channel:int=10,gap_s:float=5)->dict:
        dm=check_map(CANDIDATES.copy() if notes is None else notes)
        if not 20<=bpm<=320:raise ValueError('BPM outside 20..320')
        if kind=='test':
            return dict(**self._test_save('EZD3_test',test_plan(dm,channel,bpm,gap_s),bpm,channel,role='rhythm',notes=dm),
                        notes=dm,channel=channel,kind=kind,kit_confirmed=False,available=['test']+KINDS,order=list(dm))
        hits=groove(dm,bars,kind,density,seed,True,channel)
        return dict(**midi_file(self.cfg.ws,hits,bpm,channel,'EZD3_'+kind,bars),notes=dm,channel=channel,kind=kind,kit_confirmed=False,available=['test']+KINDS,order=[])

    @op('drums','Measure the exported audio of an ezdrummer_midi test and bind the kit to the role rhythm of the current project. Needs the confirmed kit name and the source of the note names. '
        'notes = corrected names after listening (the same keys as in the test).',high_level=True)
    def ezdrummer_probe(self,plan_id:str,audio_path:str,kit:str,source:str,confirmed:bool=False,notes:dict|None=None,cubase_track:str|None=None)->dict:
        if not confirmed or not kit.strip() or not source.strip():
            raise ValueError('Confirm version 3, kit and the actual note labels. Supply mapping source.')
        d=self._test_load(plan_id)
        if not d.get('notes'):raise ValueError('This is not a drum test')
        plan=d['plan']
        use=check_map(notes or d['notes'])
        if notes:
            names={n:r for r,n in notes.items()}
            if set(names)!=set(d['notes'].values()):raise ValueError('Other keys than in the test: make a new test with them')
            for e in plan['events']:e['role']=names[e['pitches'][0]]
        peaks=hit_peaks(self.cfg.check_path(audio_path,must_exist=True),plan)
        prof,al,sha=self._test_profile(plan,audio_path,'rhythm')
        prof.update(role='rhythm',ezdrummer=dict(kit=kit,notes=use,source=source,channel=d['channel'],plugin='EZdrummer 3'),hit_peaks_dbfs=peaks)
        result=self._test_keep(plan_id,'rhythm',prof,sha,True,cubase_track,0)
        return dict(level='AUDIO_VERIFIED',result=result,role='rhythm',kit=prof['ezdrummer'],in_palette=bool(self.project),hit_peaks_dbfs=peaks,alignment=al,constraints=prof['constraints'],
                    release_truncated=prof.get('release_exceeds_capture'))
