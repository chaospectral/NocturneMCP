import pytest
from nocturne.gie.instruments import validate_odin_slides
from nocturne.gie.core import generate
from nocturne.service_ext import NocturneServiceExt

@pytest.mark.parametrize("art",["slide_fast","slide_slow"])
def test_slides(art):
    def note(p):return dict(pitch=p,art=art)
    for p in [48,50,52]:
        with pytest.raises(ValueError,match="silent slide"):validate_odin_slides([note(p)],True)
    assert validate_odin_slides([note(i) for i in [53,55,57,59,60,64]],False)["unmeasured_pitches"]==[]
    with pytest.raises(ValueError,match="unmeasured"):validate_odin_slides([note(54)],False)
    assert validate_odin_slides([note(54)],True)["unmeasured_pitches"]==[54]
    assert not validate_odin_slides([dict(pitch=52,art="picked")],False)["auto_transpose"]

def test_calibrated_map():
    assert NocturneServiceExt.gie_studio_maps(None)["odin2_slide_measurements"]["silent"]==[48,50,52]

def test_render_guard():
    c=dict(genre="true-black",doubles=1,studio_diagnostic=True,
           sections=[dict(name="A",bars=1,pattern="riff",root=52,scale="minor")],
           guitar_tracks={"Rhythm L":dict(instrument="odin2_keys",articulation_overrides=[dict(bar=1,step=0,articulation="slide_fast")])})
    with pytest.raises(ValueError,match="silent slide"):generate(c)
    c["sections"][0]["root"]=53
    tr=generate(c)[1]["Rhythm L"]
    assert tr["midi_notes"][0]["pitch"]==34 and tr["midi_notes"][1]["pitch"]==53
