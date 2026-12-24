"""Cubase transfer: clean playable MIDI, semantic lane events, map slot instructions, optional native map supplied by user."""
import csv,json,shutil
from pathlib import Path
from .midi import PPQ,write
from .core import require
def emit(out,slug,name,tr,c,markers,preview,base_dir):
    pr=tr['profile'];mapping=pr['guitar_map'].get('articulations',{})
    notes=[n for n in tr['midi_notes'] if n['art']!='keyswitch']
    # Preserve mapped velocities and intentional overlapped lengths; map outputs only switches/CC.
    f=slug+'_Cubase_Expression.mid';(out/f).write_bytes(write([(name,notes,[],pr['channel'])],c['bpm'],c['bars'],markers))
    lanes=slug+'_Articulations.csv'
    with (out/lanes).open('w',newline='',encoding='utf-8-sig') as h:
        w=csv.writer(h);w.writerow(['tick_480_ppq','bar_1','beat_1','tick_in_beat','pitch_midi','duration_ticks','velocity','articulation','type','string_low_index_0','fret'])
        for n in sorted(notes,key=lambda n:(n['tick'],n['pitch'])):
            tick=n['tick'];art=n['art'];rule=mapping.get(art,{})
            typ='Attribute' if art in ('tap','hammer_on','pull_off','pinch_harmonic','natural_harmonic','slide','slide_in','slide_out','pop') or rule.get('retrigger') or rule.get('auto_reset') or rule.get('latching') is False else 'Direction'
            w.writerow([tick,tick//(4*PPQ)+1,tick%(4*PPQ)//PPQ+1,tick%PPQ,n['pitch'],n['duration'],n['velocity'],art,typ,n.get('string',''),n.get('fret','')])
    lane_ops=slug+'_Lane_Operations.csv';last_direction=None
    with (out/lane_ops).open('w',newline='',encoding='utf-8-sig') as h:
        w=csv.writer(h);w.writerow(['tick_480_ppq','bar_1','beat_1','tick_in_beat','operation','articulation','pitch_midi_if_attribute'])
        for n in sorted(notes,key=lambda n:(n['tick'],n['pitch'])):
            t=n['tick'];a=n['art'];r=mapping.get(a,{})
            is_attr=a in ('tap','hammer_on','pull_off','pinch_harmonic','natural_harmonic','slide','slide_in','slide_out','pop') or r.get('retrigger') or r.get('auto_reset') or r.get('latching') is False
            if not is_attr and last_direction==a:continue
            if not is_attr:last_direction=a
            w.writerow([t,t//(4*PPQ)+1,t%(4*PPQ)//PPQ+1,t%PPQ,'Attribute' if is_attr else 'Direction',a,n['pitch'] if is_attr else ''])
    slots=slug+'_Expression_Slots.csv';used=sorted({n['art'] for n in notes})
    with (out/slots).open('w',newline='',encoding='utf-8-sig') as h:
        w=csv.writer(h);w.writerow(['articulation','status','output_kind','note_number_or_cc','value_or_switch_velocity','latch','retrigger','auto_reset','off_value','lead_ticks','velocity_band_in_midi','overlap_ticks_in_midi','group','setup_note'])
        for art in used:
            rule=mapping.get(art,{})
            kind=rule.get('kind','UNMAPPED');band=rule.get('velocity_band',[rule.get('min'),rule.get('max')] if kind=='velocity' else None)
            w.writerow([art,'CONFIRMED_INPUT_NOT_DAW_VERIFIED' if not preview else 'DRAFT_UNVERIFIED',kind,rule.get('note',rule.get('cc','')),rule.get('value',rule.get('switch_velocity',100)) if kind in ('cc','keyswitch') else '',rule.get('latching',''),rule.get('retrigger',''),rule.get('auto_reset',''),rule.get('off_value',''),rule.get('lead_ticks',0),json.dumps(band),rule.get('overlap_ticks',0),'Technique','No velocity/length modifiers: already in clean MIDI. Set output mapping and recheck trigger timing; raw keyswitch MIDI is not imported on this track.'])
    native_copy=None
    if pr['native_expressionmap']:
        p=(base_dir/pr['native_expressionmap']).resolve()
        require(p.is_relative_to(base_dir.resolve()) and p.is_file() and p.suffix.lower()=='.expressionmap' and p.stat().st_size<=10_000_000,'native map must be existing .expressionmap within config folder')
        native_copy=slug+'_UserExport.expressionmap';shutil.copyfile(p,out/native_copy)
    return {'clean_midi':f,'articulation_events':lanes,'lane_operations':lane_ops,'slot_setup':slots,'native_map_file':native_copy,
            'native_map_status':'USER_SUPPLIED_UNVERIFIED' if native_copy else 'MANUAL_CREATE_IN_CUBASE',
            'user_claims_native_map_confirmed':pr['expressionmap_confirmed'],'articulations':used,
            'note':'CSV is a manual/application sidecar, not a native Cubase import format; assign directions/attributes to clean MIDI; use map output only, never duplicate raw MIDI triggers.'}
