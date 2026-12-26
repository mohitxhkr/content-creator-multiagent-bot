#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""Separate audio file per character -> one voice track in story order.
python3 voices.py <project> narr=NARR.mp3 dadi=DADI.mp3 pihu=PIHU.mp3 [--gap 0.28]
Each file holds only that character's lines, in story order, with a short pause between lines.
Several parts of one character: dadi=part1.mp3+part2.mp3
Writes work/voice.wav and work/lines_time.json. A line's own "gap" in script.json sets the pause after it."""
import credit;credit.check(False)
import sys,json,pathlib
import numpy as np,soundfile as sf
from align import align,load,SR
P=pathlib.Path(sys.argv[1]);S=json.load(open(P/'script.json'));A=dict(x.split('=',1) for x in sys.argv[2:] if '=' in x);G=float(sys.argv[sys.argv.index('--gap')+1]) if '--gap' in sys.argv else .28
need=list(dict.fromkeys(l['char'] for l in S['lines']));miss=[c for c in need if c not in A]
if miss:sys.exit('audio missing for: '+', '.join(miss)+' | characters in script.json: '+', '.join(need))
O=44100;cut={}
for c in need:
    L=[l for l in S['lines'] if l['char']==c];gap_=np.zeros(int(.6*O),np.float32);y=np.concatenate([q for f in A[c].split('+') for q in(load(f,O),gap_)]);y16=np.concatenate([q for f in A[c].split('+') for q in(load(f),np.zeros(int(.6*SR),np.float32))])
    good=align(y16,L,S.get('lang','hi'));print(f'{c}: {len(L)} lines, {good*100:.0f}% words matched');good<.6 and print(f'  WARNING: {c} audio does not match the script')
    h=O//100;e=np.array([np.sqrt(np.mean(y[k:k+h]**2)+1e-10) for k in range(0,len(y)-h,h)]);es=np.convolve(e,np.ones(12)/12,'same');th=max(.02*np.percentile(e,97),1e-3)*1.6
    B=[0]
    for p,q in zip(L,L[1:]):                      # cut in the quietest spot between two lines
        a,b=int(max(p['start']+.1,p['end']-.35)*100),int(min(q['end']-.1,q['start']+.35)*100);b=max(b,a+2);B.append(a+int(np.argmin(es[a:b])))
    B.append(len(e))
    r=np.sqrt(np.mean(y[np.abs(y)>.02]**2)) if (np.abs(y)>.02).any() else 1
    for l,a,b in zip(L,B,B[1:]):
        on=np.where(e[a:b]>th)[0]
        if not len(on):sys.exit(f"line {l['id']} ({c}) not found in the audio")
        s,z=max(0,(a+on[0]-3)*h),min(len(y),(a+on[-1]+9)*h);x=y[s:z].copy()*(.12/r)*l.get('gain',1);k=int(.008*O);x[:k]*=np.linspace(0,1,k);x[-k:]*=np.linspace(1,0,k);cut[l['id']]=np.tanh(x*1.1)/1.1
t=S.get('lead',.15);out=[np.zeros(int(t*O),np.float32)];n=len(out[0]);T=[]
for l in S['lines']:
    x=cut[l['id']];T.append([l['id'],n/O,(n+len(x))/O]);out.append(x);n+=len(x);g=int(l.get('gap',G)*O);out.append(np.zeros(g,np.float32));n+=g
(P/'work').mkdir(exist_ok=True);sf.write(P/'work/voice.wav',np.concatenate(out),O);json.dump(T,open(P/'work/lines_time.json','w'));print('voice.wav',round(n/O,2),'s')
