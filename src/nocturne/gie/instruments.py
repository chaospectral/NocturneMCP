"""Instrument families and per-track routing. No vendor map is marked confirmed."""
import copy
ODIN_B = dict(zip(('tremolo','percussive_chug','natural_harmonic','tap','scrapes',
    'picked','picked_down','picked_up','palm_mute','palm_mute_down','palm_mute_up',
    'bend_up_fast','bend_up_slow','bend_down_fast','bend_down_slow','slide_fast','slide_slow'), range(19,36)))
PROFILES={
 'odin2_keys':dict(name='Solemn Tones Odin II Guitar 1 / B',strings=None,source='INFO + calibration bars 3-4',
                   articulations=list(ODIN_B),note='Swift OFF, Octave Drop OFF, NonLatchingKeys ON. 22 and 27 reported. Other switches inferred.'),

 'odin2':{'name':'Solemn Tones Odin II / Swift','strings':None,'source':'User INFO screenshot','articulations':['picked','palm_mute','natural_harmonic','chug_scrape'],'note':'Swift ON. No assumed keyswitch numbering. Confirm tuning independently.'},
 'hydra':{'name':'Impact Soundworks Shreddage 3 Hydra','strings':8,'default_reference_tuning':[30,35,40,45,50,55,59,64],'source':'https://impactsoundworks.com/product/shreddage-3-hydra/','articulations':['picked','palm_mute','tap','hammer_on','pull_off','tremolo','pinch_harmonic','natural_harmonic','slide'],'note':'TACT; reference tuning not an asserted loaded preset. Pull/hammer may share a mapped legato articulation.'},
 'odin3':{'name':'Solemn Tones Odin III','strings':8,'default_reference_tuning':[30,35,40,45,50,55,59,64],'source':'https://solemntones.com/products/odin-iii','articulations':['picked','palm_mute','hammer_on','pull_off','slide','pinch_harmonic','natural_harmonic'],'note':'Exact keyswitches depend on installed preset; dedicated tap not established by public product documentation. Use Hydra for tap unless verified.'},
 'custom':{'name':'User-defined guitar instrument','strings':None,'source':'','articulations':[],'note':'Confirm actual instrument and mapping.'}
}
TECHNIQUES={'chug_scrape','tremolo','rake','picked','picked_down','picked_up','palm_mute','palm_mute_full','palm_mute_half','tap','hammer_on','pull_off','slide','slide_in','slide_out','pinch_harmonic','natural_harmonic','pop','staccato'}
TECHNIQUES.update(ODIN_B)
TRACKS=['Rhythm L','Rhythm R','Rhythm Extra L','Rhythm Extra R','Melodic Counterpoint','Lead Tapping Solo']
def profile_for(c,name,preview,require):
    cfg=c.get('guitar_tracks',{})
    require(isinstance(cfg,dict) and not set(cfg)-set(TRACKS),'unknown guitar_tracks name')
    x=cfg.get(name,{})
    require(isinstance(x,dict),'track profile object')
    kind=x.get('instrument',c.get('guitar_instrument','custom'))
    require(kind in PROFILES,'unknown guitar instrument')
    prof=PROFILES[kind]
    # With a named library and no explicit tuning, use a reference physical 8/9-string layout.
    # If the composition uses a different tuning explicitly supply the real preset layout.
    t=x.get('tuning',prof.get('default_reference_tuning',c['tuning']))
    f=x.get('frets',c['frets'])
    require(isinstance(t,list) and 6<=len(t)<=9 and all(type(n)==int and 24<=n<=76 for n in t) and all(a<b for a,b in zip(t,t[1:])),f'{name}: invalid string tuning')
    require(prof['strings'] is None or len(t)==prof['strings'],f'{name}: physical string count must be {prof["strings"]}')
    require(type(f)==int and 12<=f<=24 and t[-1]+f<=127,'invalid fret range')
    m=x.get('guitar_map',c.get('guitar_map',{}))
    require(isinstance(m,dict),'guitar_map object')
    response=x.get('guitar_response',c.get('guitar_response',{}))
    require(isinstance(response,dict),'guitar_response object')
    for k,lo,hi in [('min_gap_ms',0,100),('max_pick_hz',1,30),('palm_gate_ratio',.2,.9)]:
        if k in response:require(type(response[k]) in (int,float) and lo<=response[k]<=hi,'guitar_response '+k)
    if not preview:
        require(m.get('confirmed') is True and m.get('source') and isinstance(m.get('articulations'),dict),f'{name}: confirm exact articulation map')
        if kind!='custom':
            # Avoid using Hydra's global map silently on Odin.
            require('guitar_map' in x or m.get('instrument')==kind,f'{name}: instrument-specific mapping required')
            require(m.get('instrument')==kind,f'{name}: mapping instrument mismatch')
            require(x.get('preset') and x.get('version') and x.get('tuning_confirmed') is True,f'{name}: version, preset and tuning confirmation required')
    bursts=x.get('odin_repick_bars',[])
    require(isinstance(bursts,list) and len(bursts)<=c['bars'],'odin_repick_bars list')
    if bursts:
        require(kind=='odin2_keys' and not x.get('pick_articulations'),'repick requires Odin II B alternate picking')
        seen=set()
        for b in bursts:
            require(isinstance(b,dict) and set(b)=={'bar','pitch'} and type(b['bar'])==int and 1<=b['bar']<=c['bars'] and type(b['pitch'])==int and b['bar'] not in seen,'invalid or duplicate repick bar')
            seen.add(b['bar'])

    shift=x.get('odin_note_shift',0)
    require(type(shift)==int and (shift==0 or (kind=='odin2_keys' and shift==12)), 'odin_note_shift requires Odin II B and 0 or 12')
    if shift and not preview:
        require(x.get('odin_calibration')=='Guitar1_B_SWIFT_OFF_DROP_OFF', 'Confirm Odin calibration before +12')
    ch=x.get('channel',0)
    require(type(ch)==int and 0<=ch<=15,'MIDI channel 0..15')
    overrides=x.get('articulation_overrides',[])
    require(isinstance(overrides,list) and len(overrides)<=10000,'articulation overrides list')
    for o in overrides:
        require(isinstance(o,dict) and type(o.get('bar'))==int and 1<=o['bar']<=c['bars'] and type(o.get('step'))==int and 0<=o['step']<=15 and o.get('articulation') in TECHNIQUES,'invalid articulation override')
    if bursts:require(not any(o['bar'] in seen for o in overrides),'repick and overrides conflict')
    native=x.get('native_expressionmap')
    require(native is None or isinstance(native,str),'native_expressionmap path')
    return dict(odin_repick_bars=bursts,odin_note_shift=shift,instrument=kind,library=prof['name'],tuning=t,frets=f,preset=x.get('preset','UNCONFIRMED'),version=x.get('version','UNCONFIRMED'),
                guitar_map=m,guitar_response=response,channel=ch,native_expressionmap=native,
                expressionmap_confirmed=x.get('expressionmap_confirmed') is True,articulation_overrides=overrides,pick_articulations=x.get('pick_articulations') is True,virtual_take=x.get('virtual_take','select independent instance/take'))


def studio_rules(kind):
    if kind=='odin2_keys':
        return {a:dict(kind='keyswitch',note=k,latching=False,switch_velocity=85,
                       evidence='user_indicator' if k in (22,27) else 'inferred_from_INFO')
                for a,k in ODIN_B.items()}
    if kind=='odin2':
        return {a:dict(kind='velocity',min=lo,max=hi) for a,lo,hi in [
            ('picked',35,125),('palm_mute',10,34),('natural_harmonic',126,127),('chug_scrape',1,9)]}
    if kind!='hydra':
        raise ValueError('Unsupported studio profile')
    return {a:dict(kind='keyswitch',note=k,latching=True,velocity_band=[lo,hi])
            for a,k,lo,hi in [('picked',12,1,119),('palm_mute',13,1,127),('staccato',14,1,127),
                ('tap',20,1,127),('natural_harmonic',21,1,127),('pinch_harmonic',12,127,127),
                ('rake',12,120,126),('tremolo',18,1,127)]}


def odin_slide_profile():
    return dict(source='untitled(2).wav', setup='Odin II Guitar 1 B / Swift off / Octave Drop off',
                velocity=94, duration_s=2.0625, observations_per_pitch_per_switch=1,
                switches=[34,35], silent=[48,50,52], descending=[53,55,57,59,60,64],
                other_pitches='UNMEASURED', auto_transpose=False, pitch_offset_observed=-12)


def validate_odin_slides(notes, diagnostic):
    profile = odin_slide_profile()
    pending = set()
    for note in notes:
        if note['art'] not in ('slide_fast','slide_slow'):
            continue
        pitch = note['pitch']
        if pitch in profile['silent']:
            raise ValueError(f'Odin II B: silent slide at MIDI {pitch} in calibration. Choose another articulation explicitly.')
        if pitch not in profile['descending']:
            pending.add(pitch)
    if pending and not diagnostic:
        raise ValueError(f'Odin II B: unmeasured slide pitches {sorted(pending)}. Test in diagnostic mode first.')
    return dict(unmeasured_pitches=sorted(pending), effect='descending', auto_transpose=False)
