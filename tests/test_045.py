import pytest
from nocturne.gie.core import generate, GM_PREVIEW
from nocturne.gie.instruments import studio_rules
def run(cal,art):
    tr=dict(instrument='odin2_keys',odin_note_shift=12,odin_calibration=cal,preset="test",version="test",tuning_confirmed=True,
            guitar_map=dict(confirmed=True,instrument="odin2_keys",source="fixture",articulations=studio_rules("odin2_keys")),
            articulation_overrides=[dict(bar=1,step=0,articulation=art)])
    c=dict(genre="true-black",doubles=1,palette=dict(ready=True,evidence="fixture",guitar="test",drums="test",preview_or_kemper="test"),
           drum_map=dict(confirmed=True,source="fixture",notes={k:i+30 for i,k in enumerate(GM_PREVIEW)}),
           sections=[dict(name="A",bars=1,pattern="riff",root=52,scale="minor")],guitar_tracks={"Rhythm L":tr})
    return generate(c,preview=False)[1]["Rhythm L"]
def test_calibration():
    with pytest.raises(ValueError,match='Confirm Odin'):run(None,'picked')
    cal='Guitar1_B_SWIFT_OFF_DROP_OFF'
    with pytest.raises(ValueError,match='KS19'):run(cal,'tremolo')
    for art,k in [('picked',24),('tap',22),('palm_mute',27)]:
        r=run(cal,art)
        assert r['notes'][0]['pitch']==52
        assert [n['pitch'] for n in r['midi_notes'][:2]]==[k,64]
