"""A tempo that changes, as Cubase takes it: File > Import > Tempo Track (.smt), one step per beat. The same steps give the seconds of every bar, so checks on the exported audio cut at the right places.

Imported into Cubase Pro 16.0.5 on 2026-12-26 and read back there. The bridge cannot write the Tempo Track."""
from __future__ import annotations

from typing import Sequence

from ..ir.model import TempoMap, TempoPoint, TimeSig

_ATTR = """      <member name="Additional Attributes">
%s         <obj class="MTrackVariationCollection" name="TVCi" ID="%d">
            <int name="ownership" value="2"/>
            <list name="obj" type="obj">
               <obj class="MTrackVariation" ID="%d">
                  <string name="name" value="v1" wide="true"/>
                  <int name="variationID" value="0"/>
               </obj>
            </list>
         </obj>
%s      </member>
"""


def tempo_map(points: Sequence[dict], meter: int = 4) -> TempoMap:
    """points = [{bar, bpm, jump}]: straight from one to the next, jump = true: at once. Steps of one beat with the tempo of its middle, as written into the .smt file."""
    ps = sorted(points, key=lambda p: p["bar"])
    if not ps or ps[0]["bar"] < 1 or len({p["bar"] for p in ps}) < len(ps):
        raise ValueError("tempo = [{bar, bpm}] with bars from 1 on, each once")
    if any(not 20 <= p["bpm"] <= 300 for p in ps):
        raise ValueError("bpm 20..300")
    if any(abs((p["bar"] - 1) * meter - round((p["bar"] - 1) * meter)) > 1e-6 for p in ps):
        raise ValueError("tempo points stand on whole beats")
    if ps[0]["bar"] > 1:
        ps = [{"bar": 1, "bpm": ps[0]["bpm"]}, *ps]
    out: list[TempoPoint] = []

    def add(beat: int, bpm: float) -> None:
        if not out or out[-1].bpm != bpm:
            out.append(TempoPoint(beat=beat, bpm=bpm))
    for p, q in zip(ps, ps[1:]):
        a, z = round((p["bar"] - 1) * meter), round((q["bar"] - 1) * meter)
        for k in range(a, z):
            add(k, round(p["bpm"] + (0 if q.get("jump") else (q["bpm"] - p["bpm"]) * (k + .5 - a) / (z - a)), 3))
    add(round((ps[-1]["bar"] - 1) * meter), round(float(ps[-1]["bpm"]), 3))
    return TempoMap(points=out, time_sigs=[TimeSig(bar=1, num=meter)])


def smt(tm: TempoMap) -> str:
    """The file that Cubase imports. 4/4 only: other meters were never tried."""
    ev = "\n".join(f'         <obj class="MTempoEvent" ID="{17570282400 + n * 96}">\n            <float name="BPM" value="{p.bpm!r}"/>\n            <float name="PPQ" value="{round(p.beat * 480)}"/>\n         </obj>' for n, p in enumerate(tm.points))
    return f"""<?xml version="1.0" encoding="utf-8"?>
<MasterTrack>
   <rootObjects>
      <root name="Tempo Track" ID="16584406144"/>
      <root name="Signature Track" ID="16438538976"/>
   </rootObjects>

   <obj class="MTempoTrackEvent" ID="16584406144">
      <list name="TempoEvent" type="obj">
{ev}
      </list>
      <float name="RehearsalTempo" value="120"/>
{_ATTR % ('         <int name="TTlB" value="50"/>' + chr(10) + '         <int name="TTuB" value="250"/>' + chr(10), 6820147232, 1500767376, '         <int name="Lock" value="0"/>' + chr(10))}   </obj>

   <obj class="MSignatureTrackEvent" ID="16438538976">
      <list name="SignatureEvent" type="obj">
         <obj class="MTimeSignatureEvent" ID="17570282736">
            <int name="Flags" value="8"/>
            <float name="Start" value="0"/>
            <float name="Length" value="1"/>
            <int name="Bar" value="0"/>
            <int name="Numerator" value="4"/>
            <int name="Denominator" value="4"/>
            <int name="TimeSignatureDisplayFlags" value="0"/>
            <int name="Position" value="0"/>
         </obj>
      </list>
{_ATTR % ('         <int name="LocS" value="0"/>' + chr(10), 6820149392, 1500763536, '')}   </obj>

</MasterTrack>
"""
