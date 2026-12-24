import pytest
from nocturne.gie.core import generate, GM_PREVIEW
from nocturne.gie.instruments import studio_rules
def run(bars,cal="Guitar1_B_SWIFT_OFF_DROP_OFF"):
    tr=dict(instrument='odin2_keys',odin_note_shift=12,odin_calibration=cal,preset="test",version="test",tuning_confirmed=True,
            guitar_map=dict(confirmed=True,instrument="odin2_keys",source="fixture",articulations=studio_rules("odin2_keys")),
            odin_repick_bars=bars)
    c=dict(bpm=80,genre="true-black",doubles=1,palette=dict(ready=True,evidence="fixture",guitar="test",drums="test",preview_or_kemper="test"),
           drum_map=dict(confirmed=True,source="fixture",notes={k:i+30 for i,k in enumerate(GM_PREVIEW)}),
           sections=[dict(name="A",bars=1,pattern="riff",root=52,scale="minor")],guitar_tracks={"Rhythm L":tr})
    return generate(c,preview=False)[1]["Rhythm L"]

def test_repick():
    tr=run([dict(bar=1,pitch=52)])
    assert tr['profile']['repick_audio_match']
    assert [(n['tick'],n['duration'],n['pitch'],n['velocity']) for n in tr['midi_notes']]==[(30,1760,24,85)]+[(240+i*90,70,64,94) for i in range(16)]
    assert all(n['pitch']==52 for n in tr['notes'])
    assert not run([dict(bar=1,pitch=54)])['profile']['repick_audio_match']

@pytest.mark.parametrize("bars",[[dict(bar=0,pitch=52)],[dict(bar=1,pitch=52)]*2,[dict(bar=1,pitch=2)]])
def test_bad_bars(bars):
    with pytest.raises(ValueError):run(bars)
