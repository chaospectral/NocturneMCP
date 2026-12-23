"""Measured PCM WAV metrics, no synthetic 'audio analysis' claims."""
import wave, math, struct
from pathlib import Path
def analyze(path):
    with wave.open(str(Path(path)), 'rb') as w:
        ch,sw,sr,n=w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()
        if not 1<=ch<=2 or sw not in (2,3,4) or n<1 or n/sr>1800:raise ValueError('PCM 16/24/32-bit, mono/stereo, <=30 minutes')
        total=[0.0]*ch;peak=[0.0]*ch;clip=[0]*ch;onset=None;frames=0;den=2**(sw*8-1)
        while raw:=w.readframes(8192):
            for j in range(0,len(raw),ch*sw):
                vals=[int.from_bytes(raw[j+i*sw:j+(i+1)*sw],'little',signed=True)/den for i in range(ch)]
                for i,x in enumerate(vals):
                    peak[i]=max(peak[i],abs(x));total[i]+=x*x;clip[i]+=abs(x)>=1-1/den
                if onset is None and max(map(abs,vals))>=0.01:onset=frames/sr
                frames+=1
    db=lambda x:20*math.log10(x) if x>0 else None
    return {'sample_rate':sr,'channels':ch,'duration_s':frames/sr,'peak_dbfs':[db(x) for x in peak],
            'rms_dbfs':[db(math.sqrt(x/frames)) for x in total],'clip_samples':clip,'onset_s_at_minus40dbfs':onset,
            'crest_db':[db(p/math.sqrt(s/frames)) if s else None for p,s in zip(peak,total)],'scope':'PCM measurements only; no listening, no DI authenticity or reamp certification'}
