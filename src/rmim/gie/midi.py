"""SMF Type 0/1 reader/writer, integer PPQ only."""
import struct
PPQ=480
def vlq(n):
    if not 0<=n<0x10000000: raise ValueError("VLQ range")
    b=[n&127]; n>>=7
    while n: b.insert(0,128|(n&127)); n>>=7
    return bytes(b)
def readvlq(data,i):
    v=0
    for _ in range(4):
        x=data[i];i+=1;v=(v<<7)|(x&127)
        if x<128:return v,i
    raise ValueError("bad VLQ")
def chunk(events,end):
    data=bytearray();last=0
    for tick,order,raw in sorted(events,key=lambda e:(e[0],e[1])):
        if tick<last or tick>end: raise ValueError("event outside track")
        data+=vlq(tick-last)+raw;last=tick
    data+=vlq(end-last)+b'\xff\x2f\x00'
    return b'MTrk'+struct.pack('>I',len(data))+data
def write(tracks,bpm,bars,markers=()):
    end=bars*4*PPQ;tempo=round(60_000_000/bpm)
    conductor=[(0,0,b'\xff\x51\x03'+tempo.to_bytes(3,'big')),(0,1,b'\xff\x58\x04\x04\x02\x18\x08')]
    for tick,name in markers:
        b=name.encode();conductor.append((tick,2,b'\xff\x06'+vlq(len(b))+b))
    chunks=[chunk(conductor,end)]
    for name,notes,controls,ch in tracks:
        b=name.encode();events=[(0,0,b'\xff\x03'+vlq(len(b))+b)]
        for n in notes:
            t,d,p,v=[n[k] for k in ('tick','duration','pitch','velocity')]
            if not 0<=p<=127 or not 1<=v<=127 or d<=0:raise ValueError('note range')
            events.extend([(t,3,bytes([0x90+ch,p,v])),(t+d,1,bytes([0x80+ch,p,0]))])
        for c in controls:
            events.append((c['tick'],2,bytes([0xb0+ch,c['cc'],c['value']])))
        chunks.append(chunk(events,end))
    return b'MThd'+struct.pack('>IHHH',6,1,len(chunks),PPQ)+b''.join(chunks)
def read_notes(path):
    raw=path.read_bytes()
    if len(raw)>10_000_000 or raw[:4]!=b'MThd':raise ValueError('invalid/large MIDI')
    h,fmt,count,div=struct.unpack('>IHHH',raw[4:14])
    if fmt not in (0,1) or not 1<=div<32768 or not 1<=count<=256:raise ValueError('unsupported MIDI')
    pos=8+h;out=[];ends=[]
    for tr in range(count):
        if raw[pos:pos+4]!=b'MTrk':raise ValueError('bad track')
        sz=struct.unpack('>I',raw[pos+4:pos+8])[0];data=raw[pos+8:pos+8+sz];pos+=8+sz
        if len(data)!=sz:raise ValueError('truncated track')
        i=tick=0;status=None;pending={}
        while i<len(data):
            dt,i=readvlq(data,i);tick+=dt
            x=data[i]
            if x>=128:status=x;i+=1
            elif status is None or status>=0xf0:raise ValueError('bad running status')
            if status==0xff:
                meta=data[i];i+=1;ln,i=readvlq(data,i);payload=data[i:i+ln];i+=ln
                if meta==0x58 and payload[:2]!=b'\x04\x02':raise ValueError('groove must be 4/4')
                if meta==0x2f:break
                status=None;continue
            if status in (0xf0,0xf7):
                ln,i=readvlq(data,i);i+=ln;status=None;continue
            if status>=0xf0:raise ValueError('system message unsupported')
            ty=status&0xf0;ch=status&15;a=data[i];i+=1
            b=0
            if ty not in (0xc0,0xd0):b=data[i];i+=1
            k=(ch,a)
            if ty==0x90 and b:
                pending.setdefault(k,[]).append((tick,b))
            elif ty==0x80 or ty==0x90:
                if pending.get(k):
                    st,v=pending[k].pop(0);out.append({'tick':round(st*PPQ/div),'duration':max(1,round((tick-st)*PPQ/div)),'pitch':a,'velocity':v,'channel':ch,'track':tr})
        if any(pending.values()):raise ValueError('groove contains unmatched notes')
        ends.append(round(tick*PPQ/div))
    return sorted(out,key=lambda n:n['tick']),max(ends,default=0)
