"""Generation engine, independent of the DAW. Deliberately bounded to constant tempo 4/4."""
import random, itertools, math, copy
from pathlib import Path
from .midi import PPQ, read_notes
from .instruments import profile_for, PROFILES
BAR=4*PPQ
TUNINGS={'E-standard':[40,45,50,55,59,64],'D-standard':[38,43,48,53,57,62],'Drop-C':[36,43,48,53,57,62],
         'B-standard-7':[35,40,45,50,55,59,64],'Fsharp-standard-8':[30,35,40,45,50,55,59,64],'Csharp-standard-9':[25,30,35,40,45,50,55,59,64]}
SCALES={'minor':[0,2,3,5,7,8,10],'phrygian':[0,1,3,5,7,8,10],'harmonic-minor':[0,2,3,5,7,8,11],'locrian':[0,1,3,5,6,8,10],'chromatic':list(range(12))}
GENRES={'death','technical-death','melodic-death','death-doom','true-black','raw-black','atmospheric-black','symphonic-black','blackened-death','dissonant-death','dark-ambient-black'}
GM_PREVIEW={'kick':36,'snare':38,'ghost':40,'hat_closed':42,'hat_open':46,'hat_pedal':44,'ride':51,'ride_bell':53,'crash':49,'tom_high':50,'tom_mid':47,'tom_low':43}
LIMBS={'kick':('LF','RF'),'hat_pedal':('LF',),'snare':('LH','RH'),'ghost':('LH','RH'),'hat_closed':('RH','LH'),'hat_open':('RH','LH'),'ride':('RH','LH'),'ride_bell':('RH','LH'),'crash':('LH','RH'),'tom_high':('LH','RH'),'tom_mid':('LH','RH'),'tom_low':('LH','RH')}
def require(test,msg):
    if not test:raise ValueError(msg)
def norm(c):
    c=copy.deepcopy(c)
    bpm=c.get('bpm',160);require(isinstance(bpm,int) and 45<=bpm<=240,'bpm 45..240 integer')
    genre=c.get('genre','symphonic-black');require(genre in GENRES,'unknown genre')
    t=c.get('tuning','E-standard');t=TUNINGS.get(t) if isinstance(t,str) else t
    require(isinstance(t,list) and 6<=len(t)<=9 and all(type(n)==int and 24<=n<=76 for n in t) and all(a<b for a,b in zip(t,t[1:])),'invalid tuning')
    frets=c.get('frets',24);require(type(frets)==int and 12<=frets<=24,'frets 12..24')
    require(t[-1]+frets<=127,'tuning range')
    secs=c.get('sections',[{'name':'A Intro','bars':4,'pattern':'intro','root':t[0],'scale':'phrygian'},
          {'name':'B Riff','bars':8,'pattern':'riff','root':t[0],'scale':'phrygian'},
          {'name':'C Solo','bars':8,'pattern':'solo','root':t[0],'scale':'harmonic-minor'},
          {'name':'D Return','bars':4,'pattern':'return','root':t[0],'scale':'phrygian'}])
    require(isinstance(secs,list) and 1<=len(secs)<=32,'sections')
    for s in secs:
        require(isinstance(s,dict) and type(s.get('bars'))==int and 1<=s['bars']<=128,'section bars 1..128')
        require(s.get('pattern') in ('intro','riff','solo','return','breakdown','outro'),'section pattern')
        require(s.get('scale') in SCALES,'section scale')
        require(s.get('drum_pattern','auto') in ('auto','blast','skank','double_kick','half_time','march'),'drum_pattern')
        require(type(s.get('intensity',8))==int and 1<=s.get('intensity',8)<=10,'intensity 1..10')
        require(type(s.get('root'))==int and t[0]<=s['root']<=min(t[0]+19,58),'root note in lowest guitar register')
        require(isinstance(s.get('name'),str) and 1<=len(s['name'])<=60 and not any(x in s['name'] for x in '\r\n\t'),'section name')
    total=sum(s['bars'] for s in secs);require(total<=512,'max 512 bars')
    seed=c.get('seed',42);require(type(seed)==int,'seed integer')
    solo=c.get('solo','tapping');require(solo in ('tapping','mixed','none'),'solo')
    doubles=c.get('doubles',2);require(doubles in (1,2,4),'doubles 1/2/4')
    require(c.get('drum_mode','generated') in ('generated','groove'),'drum_mode')
    resp=c.get('guitar_response',{})
    require(isinstance(resp,dict),'guitar_response object')
    for key,low,high in [('min_gap_ms',0,100),('max_pick_hz',1,30),('palm_gate_ratio',.2,.9)]:
        if key in resp:require(type(resp[key]) in (int,float) and low<=resp[key]<=high,'guitar_response '+key)
    c.update(bpm=bpm,genre=genre,tuning=t,frets=frets,sections=secs,bars=total,seed=seed,solo=solo,doubles=doubles)
    return c
def allowed(p,root,scale):return (p-root)%12 in SCALES[scale]
def pos(p,t,f):return [(i,p-base) for i,base in enumerate(t) if 0<=p-base<=f]
def chord(pitches,t,f,previous=None,span=5):
    """Exhaustive bounded same-string exclusion and hand span; cost = shift + string spread."""
    require(1<=len(pitches)<=4 and len(set(pitches))==len(pitches),'invalid chord')
    choices=[pos(p,t,f) for p in pitches]
    best=None
    for v in itertools.product(*choices):
        if len({a for a,b in v})!=len(v):continue
        fs=[b for a,b in v if b>0]
        if fs and max(fs)-min(fs)>span:continue
        # Avoid left-hand fingers crossing strings in unnatural reversed voicing.
        if any(v[i][0]>=v[i+1][0] for i in range(len(v)-1)):continue
        center=sum(fs)/len(fs) if fs else 0
        cost=abs(center-(previous or 0))*2 + (max(fs)-min(fs) if fs else 0)+v[-1][0]-v[0][0]
        key=(cost,center,v)
        if best is None or key<best:best=key
    if best is None:return None
    return list(best[2]),best[1]
def event(t,d,p,v,art='picked',**kw):
    return dict(tick=t,duration=d,pitch=p,velocity=v,art=art,**kw)
def section_riff(s,bar,c):
    root=s['root'];scale=s['scale'];tuning=c['tuning'];f=c['frets'];g=c['genre']
    slow=s['pattern'] in ('intro','breakdown','outro') or g=='death-doom'
    black='black' in g or g=='melodic-death'
    step=480 if slow else 120
    degrees=SCALES[scale];motif=[0,0,1,2,0,0,3,2,0,1,0,0,4,3,2,1] if not black else [0,0,0,0,2,2,2,2,1,1,1,1,3,3,2,1]
    if bar%4==3:motif[-4:]=[3,2,1,0]
    result=[];prev=0
    for i,off in enumerate(range(0,BAR,step)):
        degree=motif[i%len(motif)]
        p=root+degrees[degree%len(degrees)]
        # Downbeat power chords, or tritone in Locrian; no false same-string voicings.
        interval=7 if allowed(p+7,root,scale) else 6 if allowed(p+6,root,scale) else None
        poly=(slow or (not black and i%4==0)) and interval is not None
        pitches=sorted([p,p+interval] if poly else [p])
        solved=chord(pitches,tuning,f,prev)
        if solved is None: pitches=[p];solved=chord(pitches,tuning,f,prev)
        require(solved is not None,'root/position outside instrument')
        positions,prev=solved
        art='palm_mute' if not black and not slow and i%4 else 'picked'
        gate=int(step*(c.get('guitar_response',{}).get('palm_gate_ratio',.62) if art=='palm_mute' else .88))
        gap=math.ceil(c.get('guitar_response',{}).get('min_gap_ms',0)*c['bpm']*PPQ/60000)
        require(step-gap>8,'tempo too high for measured guitar gap');gate=min(gate,step-gap)
        for pitch,(st,fr) in zip(pitches,positions):
            result.append(event(off,gate,pitch,105 if i%4==0 else 94,art,string=st,fret=fr,pick='down' if i%2==0 else 'up'))
    return result
def counter(s,bar,c):
    root=s['root'];scale=s['scale'];t=c['tuning'];f=c['frets'];out=[];prev=5
    if c['genre'] not in ('symphonic-black','melodic-death','atmospheric-black','dark-ambient-black'):return []
    for i,off in enumerate(range(0,BAR,240)):
        candidates=[p for p in range(max(root+12,52),min(root+26,76)) if allowed(p,root,scale) and pos(p,t,f)]
        if not candidates:continue
        p=candidates[(i//2+bar*2+(3 if i>=4 else 0))%len(candidates)]
        loc=chord([p],t,f,prev)
        if loc: ((st,fr),),prev=loc;out.append(event(off,210,p,88+i%2*6,'picked',string=st,fret=fr,pick='down' if i%2==0 else 'up'))
    return out
def tap_solo(s,bar,c):
    """Same-string right-hand taps and left-hand hammer/pull cells; fretting metadata is explicit."""
    if c['solo']=='none':return []
    root=s['root'];scale=s['scale'];t=c['tuning'];f=c['frets'];cells=[]
    for st in range(len(t)-1,max(-1,len(t)-4),-1):
        for low in range(3,min(13,f-7)):
            for mid in range(low+2,min(low+5,f-4)):
                for hi in range(mid+4,min(f+1,low+13)):
                    pitches=[t[st]+n for n in (low,mid,hi)]
                    if all(allowed(p,root,scale) for p in pitches):cells.append((st,low,mid,hi))
    require(cells,'no tapping positions in specified tuning/scale')
    cells.sort(key=lambda x:(abs(x[1]-7),-x[0],x[3]))
    out=[];step=120
    # Two cells per bar; select among nearby voicings to bound shifts.
    first=cells[(bar//2)%min(8,len(cells))]
    near=[x for x in cells if abs(x[1]-first[1])<=2 and abs(x[0]-first[0])<=1] or [first]
    for n in range(2):
        st,low,mid,hi= first if n==0 else near[(bar+n)%len(near)]
        seq=[(hi,'tap'),(mid,'pull_off'),(low,'pull_off'),(mid,'hammer_on'),(hi,'tap'),(mid,'pull_off'),(low,'pull_off'),(mid,'hammer_on')]
        if c['solo']=='mixed' and n==1:seq=[(low,'picked'),(mid,'hammer_on'),(hi,'tap'),(mid,'pull_off'),(low,'picked'),(mid,'hammer_on'),(hi,'tap'),(mid,'pull_off')]
        for i,(fr,art) in enumerate(seq):
            out.append(event((n*8+i)*step,step-5,t[st]+fr,105 if art=='tap' else 88,art,string=st,fret=fr,hand='RH' if art=='tap' else 'LH'))
    return out
def vary(events,seed,limit):
    rng=random.Random(seed);out=[]
    for tick,g in itertools.groupby(sorted(events,key=lambda x:x['tick']),key=lambda x:x['tick']):
        g=list(g);j=0 if tick%480==0 else rng.randint(-5,5)
        for e in g:
            x=dict(e,tick=max(0,tick+j),velocity=max(1,min(127,e['velocity']+rng.randint(-5,5))))
            x['duration']=min(limit-x['tick'],max(1,x['duration']+rng.randint(-3,3)));out.append(x)
    return out
def drum_bar(s,bar,c,accents):
    """Assign two hands/two feet; no impossible cymbal+snare+tom triplet."""
    rng=random.Random(c['seed']+bar+733)
    bpm=c['bpm'];g=c['genre'];slow=s['pattern'] in ('intro','breakdown','outro') or g=='death-doom'
    pattern=s.get('drum_pattern','auto')
    if pattern=='auto':pattern='half_time' if slow else 'blast' if ('black' in g or g=='technical-death') and bar%8<6 and bpm<=210 else 'double_kick' if g in ('death','technical-death','blackened-death') and bar%4==2 else 'skank' if 'black' in g else 'march'
    slow=pattern=='half_time';blast=pattern=='blast'
    slots={}; last={l:-10000 for l in ('LH','RH','LF','RF')};min_ticks=math.ceil(bpm*PPQ*0.065/60)
    def hit(tick,role,v):
        used=slots.setdefault(tick,[])
        if role.startswith('hat_') and any(x['role'].startswith('hat_') for x in used):return False
        if any(x['role']==role for x in used):return False
        candidates=[l for l in LIMBS[role] if l not in [x['limb'] for x in used] and tick-last[l]>=min_ticks]
        if not candidates:return False
        l=min(candidates,key=lambda l:last[l]);last[l]=tick
        used.append({'tick':tick,'duration':min(60,BAR-tick),'role':role,'velocity':max(1,min(127,v+2*(s.get('intensity',8)-8)+rng.randint(-5,5))),'limb':l});return True
    fill=(bar%4==3 and not slow)
    for t in range(0,BAR,120):
        i=t//120
        if slow:
            if i in (0,8) or (i in (3,10) and t in accents):hit(t,'kick',108)
            if i in (4,12):hit(t,'snare',111)
            if i%4==0:hit(t,'crash' if i==0 and bar%4==0 else 'ride',91)
            continue
        if fill and i>=12:
            hit(t,'kick',103) if i%2==0 else None
            hit(t,('tom_high','tom_mid','tom_low','snare')[i-12],102);continue
        if blast:
            hit(t,'kick',110)
            hit(t,'snare' if i%2 else ('ride_bell' if bar%4==2 else 'ride'),104 if i%2 else 90)
        else:
            if pattern=='double_kick' or i%2==0 or (i%4 in (1,3) and t in accents):hit(t,'kick',109 if i%4==0 else 96)
            if i in ((2,6,10,14) if pattern=='skank' else (4,12)):hit(t,'snare',112)
            elif i in (6,14) and bar%2==1:hit(t,'ghost',48)
            if i%2==0:hit(t,'crash' if i==0 and bar%4==0 else 'hat_open' if i==14 else 'hat_closed',93 if i%4==0 else 76)
    return [x for t,a in sorted(slots.items()) for x in a]
def apply_response(events,profile,bpm):
    response=profile.get('guitar_response',{});gap=math.ceil(response.get('min_gap_ms',0)*bpm*PPQ/60000)
    if not response:return events
    times=sorted({n['tick'] for n in events});nexts=dict(zip(times,times[1:]))
    for n in events:
        if n['tick'] in nexts:
            span=nexts[n['tick']]-n['tick']
            require(span>gap,'measured gap incompatible with tempo')
            n['duration']=min(n['duration'],span-gap)
            if n['art']=='palm_mute' and 'palm_gate_ratio' in response:
                n['duration']=max(1,min(span-gap,round(span*response['palm_gate_ratio'])))
    return events
def refinger(events,c):
    out=[];prev=0
    for tick,group in itertools.groupby(sorted(events,key=lambda n:(n['tick'],n['pitch'])),key=lambda n:n['tick']):
        group=list(group);pitches=[n['pitch'] for n in group]
        solved=chord(pitches,c['tuning'],c['frets'],prev)
        require(solved is not None,f"{c.get('library','guitar')}: chord/pitch not playable at tick {tick}; choose compatible tuning, do not transpose a double silently")
        positions,prev=solved
        for n,(st,fr) in zip(group,positions):out.append(dict(n,string=st,fret=fr))
    return out
def repick_bars(events,pr,bpm):
    bars={b['bar']-1:b['pitch'] for b in pr['odin_repick_bars']}
    response=pr['guitar_response']
    require(response.get('min_gap_ms',0)<=20*60000/(PPQ*bpm),'repick gap too short')
    result=[n for n in events if n['tick']//BAR not in bars]
    for n in result:
        require(n['tick']//BAR+1 not in bars or n['tick']+n['duration']<=(n['tick']//BAR+1)*BAR+30,'previous note crosses repick switch')
    for bar,pitch in bars.items():
        start=BAR*bar
        result.extend(refinger([event(start+240+i*90,70,pitch,94,repick_index=i) for i in range(16)],pr))
    pr['repick_audio_match']=bpm==80 and all(p+pr['odin_note_shift']==64 for p in bars.values())
    return sorted(result,key=lambda n:n['tick'])

def apply_articulation_overrides(events,profile):
    notes=[dict(n) for n in events]
    if profile.get('pick_articulations'):
        for n in notes:
            if n['art']=='picked' and n.get('pick') in ('up','down'):n['art']='picked_'+n['pick']
    for o in profile.get('articulation_overrides',[]):
        tick=(o['bar']-1)*BAR+o['step']*(PPQ//4);art=o['articulation']
        group=[n for n in notes if abs(n['tick']-tick)<=6]
        require(group,f"no musical onset at bar {o['bar']} step {o['step']}")
        if art in ('tap','hammer_on','pull_off','slide'):require(len(group)==1,'single-note technique requires a single-note onset')
        for n in group:
            n['art']=art
            if art=='tap':n['hand']='RH'
    return notes
def validate_guitar(events,c):
    active={};prev={}
    for n in sorted(events,key=lambda n:(n['tick'],n['string'])):
        st=n['string'];fr=n['fret']
        require(0<=st<len(c['tuning']) and 0<=fr<=c['frets'] and c['tuning'][st]+fr==n['pitch'],'invalid fret')
        require(n['tick']>=active.get(st,0),'overlap same string')
        active[st]=n['tick']+n['duration']
        if n['art'] in ('pull_off','hammer_on'):
            p=prev.get(st)
            require(p is not None and (p['fret']>fr if n['art']=='pull_off' else p['fret']<fr),'legato direction')
        prev[st]=n
def validate_drum(events,bpm):
    prev={};min_ticks=math.ceil(bpm*PPQ*.065/60)
    for n in sorted(events,key=lambda n:n['tick']):
        l=n['limb'];require(l in LIMBS[n['role']],'wrong limb')
        require(n['tick']-prev.get(l,-10000)>=min_ticks,'limb independence/speed')
        prev[l]=n['tick']
def maps(c,preview):
    g=c.get('guitar_map',{});d=c.get('drum_map',{})
    if preview:return {},GM_PREVIEW
    p=c.get('palette',{})
    require(p.get('ready') is True and all(isinstance(p.get(k),str) and p[k].strip() for k in ('evidence','guitar','drums','preview_or_kemper')),'PALETTE_READY + confirmed evidence and instruments required')
    require(d.get('confirmed') is True and d.get('source'),'confirm exact drum map')
    require(isinstance(d.get('notes'),dict),'map schema')
    require(all(k in LIMBS and type(v)==int and 0<=v<=127 for k,v in d['notes'].items()),'drum mapping')
    require(len(set(d['notes'].values()))==len(d['notes']),'drum map aliases ambiguous')
    return g.get('articulations',{}),d['notes']
def compile_guitar(events,artmap,preview):
    """Compile independent semantic articulation routes. Optional explicit legato overlap/retrigger."""
    notes=[];cc=[];current=None;prior_end=0;previous_by_string={};ks_end={}
    groups=itertools.groupby(sorted(events,key=lambda n:n['tick']),key=lambda n:n['tick'])
    lo=min((n['pitch'] for n in events),default=0);hi=max((n['pitch'] for n in events),default=0)
    for tick,items in groups:
        group=[dict(n) for n in items];arts={n['art'] for n in group};require(len(arts)==1,'mixed articulation at chord onset')
        art=next(iter(arts))
        if not preview:
            rule=artmap.get(art);require(isinstance(rule,dict),f'no confirmed mapping: {art}')
            kind=rule.get('kind');lead=rule.get('lead_ticks',0)
            require(type(lead)==int and 0<=lead<=120,'invalid articulation lead')
            overlap=rule.get('overlap_ticks',0)
            require(type(overlap)==int and 0<=overlap<=60,'invalid legato overlap')
            if overlap:
                require(art in ('hammer_on','pull_off','slide') and len(group)==1,'overlap only for single same-string legato')
                require(rule.get('allow_during_previous') is True,'legato overlap requires confirmed trigger during previous note')
                n=group[0];prev=previous_by_string.get(n['string'])
                require(prev is not None and prev['tick']<tick and prev['pitch']!=n['pitch'] and tick-prev['tick']<=480,'no suitable prior legato note')
                # Intentional MIDI overlap only after original physical fingering validated.
                prev['duration']=tick+min(overlap,n['duration'])-prev['tick']
            # Optional velocity band can accompany a switch (Ample sustain vs auto mute).
            band=rule.get('velocity_band')
            if band is None and kind=='velocity':band=[rule.get('min'),rule.get('max')]
            if band is not None:
                require(isinstance(band,list) and len(band)==2,'velocity_band [min,max]')
                mn,mx=band
                require(type(mn)==int and type(mx)==int and 1<=mn<=mx<=127,'bad velocity band')
                for n in group:n['velocity']=mn+round((mx-mn)*(n['velocity']-1)/126)
            if 'repick_index' in group[0]:
                require(len(group)==1 and art=='picked' and kind=='keyswitch' and rule.get('note')==24 and rule.get('latching') is False and not overlap and not band,'repick requires KS24')
                if group[0]['repick_index']==0:
                    trigger=tick-210
                    require(trigger>=max(prior_end,ks_end.get(24,-1)),'repick KS overlap')
                    ks_end[24]=trigger+1760
                    notes.append(event(trigger,1760,24,85,'keyswitch'))
                require(tick+group[0]['duration']<=ks_end.get(24,-1),'repick outside KS24')
                current=None
            elif kind in ('keyswitch','cc') and (current!=rule or rule.get('retrigger') is True or rule.get('auto_reset') is True or rule.get('latching') is False):
                trigger=tick-lead
                require(trigger>=0 and (trigger>=prior_end or rule.get('allow_during_previous') is True),'articulation lead collides; confirm allow_during_previous or shorten lead')
                if kind=='keyswitch':
                    pitch=rule.get('note');require(type(pitch)==int and 0<=pitch<=127 and not lo<=pitch<=hi,'keyswitch collides with playable notes')
                    latch=rule.get('latching');require(type(latch)==bool,'confirm latch or momentary')
                    if latch:
                        dur=rule.get('duration_ticks',1);require(type(dur)==int and 1<=dur<=60 and trigger+dur<=tick+1,'invalid latching keyswitch duration')
                    else:dur=max(tick+n['duration'] for n in group)-trigger
                    require(trigger>=ks_end.get(pitch,-1),'momentary/held keyswitch overlap; adjust mapping')
                    ks_end[pitch]=trigger+dur
                    ksvel=rule.get('switch_velocity',100);require(type(ksvel)==int and 1<=ksvel<=127,'switch velocity')
                    notes.append(event(trigger,dur,pitch,ksvel,'keyswitch'))
                else:
                    n=rule.get('cc');v=rule.get('value')
                    require(type(n)==int and 0<=n<=127 and type(v)==int and 0<=v<=127,'invalid CC mapping')
                    cc.append(dict(tick=trigger,cc=n,value=v))
                    if rule.get('off_value') is not None:
                        ov=rule['off_value'];require(type(ov)==int and 0<=ov<=127,'CC off value')
                        cc.append(dict(tick=max(tick+x['duration'] for x in group),cc=n,value=ov))
                current=None if rule.get('auto_reset') or rule.get('latching') is False or rule.get('off_value') is not None else rule
            elif kind=='velocity':
                require(current is None,'velocity-only rule cannot reset an active keyswitch/CC; use a combined rule')
            elif kind not in ('keyswitch','cc'):
                require(kind=='default' and current is None,'default articulation needs explicit reset mapping')
        notes.extend(group)
        for n in group:previous_by_string[n.get('string',-1)]=n
        prior_end=max(n['tick']+n['duration'] for n in group)
    return notes,cc
def groove_for_section(s,c,dmap,base_dir):
    # Explicit user-exported MIDI, rhythm and velocity preserved. No scanning/copying proprietary EZX data.
    require(s.get('groove_file'),'groove mode requires per-section groove_file')
    p=(base_dir/str(s['groove_file'])).resolve()
    require(p.is_relative_to(base_dir.resolve()) and p.is_file(),'groove file must be within config folder')
    notes,end=read_notes(p);inverse={v:k for k,v in dmap.items()};ch=s.get('groove_channel',9)
    require(type(ch)==int and 0<=ch<=15,'groove_channel 0..15')
    notes=[n for n in notes if n['channel']==ch]
    require(notes and all(n['pitch'] in inverse for n in notes),'groove has no matching mapped drum notes')
    length=s.get('groove_bars',max(1,math.ceil(end/BAR)))*BAR
    require(type(length)==int and BAR<=length<=128*BAR,'groove length')
    require(all(n['tick']+n['duration']<=length for n in notes),'groove exceeds loop length')
    result=[]
    for start in range(0,s['bars']*BAR,length):
        for n in notes:
            t=start+n['tick']
            if t>=s['bars']*BAR:continue
            result.append(event(t,min(n['duration'],s['bars']*BAR-t),n['pitch'],n['velocity'],'drum_library',role=inverse[n['pitch']],source=p.name))
    return result
def generate(c,preview=True,base_dir=Path('.')):
    c=norm(c);am,dm=maps(c,preview);tracks={};markers=[];rhythm=[];counterline=[];lead=[];drums=[];bass=[];vocal=[];off=0
    cp=profile_for(c,'Melodic Counterpoint',True,require);lp=profile_for(c,'Lead Tapping Solo',True,require)
    ccfg=dict(c,tuning=cp['tuning'],frets=cp['frets']);lcfg=dict(c,tuning=lp['tuning'],frets=lp['frets'])
    for s in c['sections']:
        markers.append((off,s['name']))
        if c.get('drum_mode')=='groove':
            drums += [dict(n,tick=n['tick']+off) for n in groove_for_section(s,c,dm,base_dir)]
        for bar in range(s['bars']):
            start=off+bar*BAR
            def shift(a):return [dict(n,tick=n['tick']+start) for n in a]
            r=section_riff(s,bar,c);rhythm+=shift(r)
            counterline+=shift(counter(s,bar,ccfg))
            if s['pattern']=='solo':lead+=shift(tap_solo(s,bar,lcfg))
            if c.get('drum_mode')!='groove':
                dr=drum_bar(s,bar,c,{n['tick'] for n in r if n['velocity']>=100})
                for n in dr:
                    require(n['role'] in dm,'missing drum role: '+n['role'])
                    n.update(pitch=dm[n['role']],art='drum')
                drums+=shift(dr)
            # Bass guide intentionally simple: register below guitar, rhythm anchors; no audio or performer imitation.
            bp=s['root']-12
            while bp<28:bp+=12
            bass+=shift([event(0,440,bp,80,'guide'),event(960,440,bp,75,'guide')])
            # Vocal guide only entry pitches/phrase anchors; no lyrics, vocal synthesis or copied melody.
            if s['pattern'] in ('riff','return') and bar%2==0:
                vp=s['root']%12+60
                vocal+=shift([event(480,600,vp,70,'guide')])
        off+=s['bars']*BAR
    if c.get('drum_mode')!='groove':
        # Reassign limbs across bar boundaries, and apply bounded shared timing jitter.
        # Maintain a 65 ms per-limb floor and never place two attacks on the same limb simultaneously.
        rng=random.Random(c['seed']+929);last={l:-10000 for l in ('LH','RH','LF','RF')};new=[]
        gap=math.ceil(c['bpm']*PPQ*.065/60)
        for tick,group in itertools.groupby(sorted(drums,key=lambda n:n['tick']),key=lambda n:n['tick']):
            t=max(0,tick+(0 if tick%480==0 else rng.randint(-4,4)))
            for n in group:
                opts=[l for l in LIMBS[n['role']] if t-last[l]>=gap]
                if not opts:continue
                l=min(opts,key=lambda l:last[l]);last[l]=t
                new.append(dict(n,tick=t,limb=l,duration=min(n['duration'],off-t)))
        drums=new;validate_drum(drums,c['bpm'])
    names=['Rhythm L','Rhythm R','Rhythm Extra L','Rhythm Extra R']
    for i in range(c['doubles']):
        pr=profile_for(c,names[i],preview,require)
        # Keep musical pitch/time across takes; solve physical positions on each actual guitar separately.
        notes=vary(rhythm,c['seed']+i*1009,off);notes=refinger(notes,pr)
        notes=apply_response(notes,pr,c['bpm'])
        validate_guitar(notes,pr)
        tracks[names[i]]={'role':'guitar','notes':notes,'pan':[ -1,1,-.7,.7][i],'muted':False,'profile':pr}
    for name,notes in [('Melodic Counterpoint',counterline),('Lead Tapping Solo',lead)]:
        if notes:
            pr=profile_for(c,name,preview,require);validate_guitar(notes,pr)
            tracks[name]={'role':'guitar','notes':notes,'pan':0,'muted':False,'profile':pr}
    tracks['EZdrummer 3']={'role':'drums','notes':drums,'pan':0,'muted':False}
    tracks['BASS MIDI GUIDE']={'role':'guide','notes':bass,'pan':0,'muted':True}
    tracks['VOCAL MIDI GUIDE']={'role':'guide','notes':vocal,'pan':0,'muted':True}
    for name,tr in tracks.items():
        if tr['role']=='guitar' and tr['profile'].get('odin_repick_bars'):
            tr['notes']=repick_bars(tr['notes'],tr['profile'],c['bpm'])
        if tr['role']=='guitar' and tr['profile'].get('guitar_response'):
            response=tr['profile']['guitar_response']
            require(preview or bool(response.get('evidence')),'verified response needs measurement reference')
            onsets=sorted({n['tick'] for n in tr['notes'] if n['art'].startswith(('picked','palm_mute'))})
            if 'max_pick_hz' in response:
                require(all((b-a)*60/(c['bpm']*PPQ)>=1/response['max_pick_hz'] for a,b in zip(onsets,onsets[1:])),'picked notes exceed supplied measured maximum speed')
        if tr['role']=='guitar':
            pr=tr['profile'];tr['notes']=apply_articulation_overrides(tr['notes'],pr);validate_guitar(tr['notes'],pr)
            mapping=pr['guitar_map'].get('articulations',{})
            studio=c.get('studio_diagnostic') is True
            if studio:
                require(preview,'Diagnostic routing cannot be marked confirmed')
                from .instruments import studio_rules
                mapping=studio_rules(pr['instrument'])
                pr['guitar_map']={'confirmed':False,'articulations':mapping,'source':'UI only'}
            output_notes=tr['notes']
            if pr['instrument']=='odin2_keys':
                if pr['odin_note_shift']:
                    output_notes=[dict(n,pitch=n['pitch']+pr['odin_note_shift']) for n in tr['notes']]
                    require(all(n['pitch']<=127 for n in output_notes),'MIDI pitch overflow')
                    pr['pitch_status']='OCTAVE_CALIBRATED_GUITAR1_B'
                    tested={'picked':{48,50,52},'palm_mute':{52},'tap':{52,55,59,64}}
                    pr['unmeasured_pairs']=sorted({(n['art'],n['pitch']) for n in tr['notes'] if n['pitch'] not in tested.get(n['art'],set())})
                    pr['tremolo_verified']=False
                    require(preview or not any(n['art']=='tremolo' for n in tr['notes']), 'KS19 tremolo unverified with +12. Use repeated picked notes.')
                from .instruments import ODIN_B, validate_odin_slides
                pr['slide_check']=validate_odin_slides(output_notes,preview)
                require(not preview or studio,'Use studio_diagnostic for Odin II keys preview')
                require(all(n['pitch']>35 for n in output_notes),'Odin II B: playable pitch inside or below switch bank')
                for art in {n['art'] for n in tr['notes']}:
                    rule=mapping.get(art,{})
                    require(art in ODIN_B and rule.get('kind')=='keyswitch' and rule.get('note')==ODIN_B[art]
                            and rule.get('latching') is False and not rule.get('allow_during_previous')
                            and 'velocity_band' not in rule, 'Invalid Odin II B mapping: '+art)
                if studio:
                    pr['guitar_map']['source']='B calibration 22/27 + INFO, audio unverified'
            if pr['instrument']=='odin2':
                from .instruments import studio_rules
                known=studio_rules('odin2')
                require(preview is False or studio,'For Odin II use studio_diagnostic=true in preview')
                for art in {x['art'] for x in tr['notes']}:
                    rule=mapping.get(art,{})
                    require(art in known and all(rule.get(k)==v for k,v in known[art].items())
                            and 'velocity_band' not in rule,'Unsupported Odin II Swift articulation or band: '+art)
            tr['midi_notes'],tr['cc']=compile_guitar(output_notes,mapping,preview and not studio)
        else:tr['midi_notes'],tr['cc']=tr['notes'],[]
    return c,tracks,markers
