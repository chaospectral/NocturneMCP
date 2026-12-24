import pytest
from nocturne.gie.core import generate

def trial(shift,kind="odin2_keys",art="tap",root=52):
    c=dict(genre="true-black",doubles=1,studio_diagnostic=True,
           sections=[dict(name="A",bars=1,pattern="riff",root=root,scale="minor")],
           guitar_tracks={"Rhythm L":dict(instrument=kind,odin_note_shift=shift,articulation_overrides=[dict(bar=1,step=0,articulation=art)])})
    return generate(c)[1]["Rhythm L"]

def test_octave():
    original=trial(0)
    shifted=trial(12)
    assert original["notes"]==shifted["notes"]
    assert len(original["midi_notes"])==len(shifted["midi_notes"])
    assert [n["pitch"] for n in shifted["midi_notes"][:2]]==[22,64]
    for a,b in zip(original["midi_notes"],shifted["midi_notes"]):
        assert dict(a,pitch=a["pitch"]+(0 if a["art"]=="keyswitch" else 12))==b

@pytest.mark.parametrize("shift,kind",[(12,"hydra"),(-12,"odin2_keys"),(True,"odin2_keys")])
def test_invalid_shift(shift,kind):
    with pytest.raises(ValueError,match="odin_note_shift"):trial(shift,kind)

def test_slide_after_shift():
    with pytest.raises(ValueError,match="silent slide"):trial(12,art="slide_fast",root=40)
