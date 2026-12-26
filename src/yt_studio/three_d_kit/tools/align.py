#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""Shared helpers: load audio, match a script to its recording."""
import sys,re,subprocess,difflib
import numpy as np
SR=16000
def load(f,sr=SR):return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',str(f),'-ac','1','-ar',str(sr),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
def clean(s):return re.sub(r'\s+',' ',re.sub(r'\[[^\]]*\]','',s)).strip()      # drops ElevenLabs tags like [whispers]
_m={}
def align(y,L,lang='hi',model='small'):
    """fills start/end of every line in L; returns share of words that were matched"""
    try:from faster_whisper import WhisperModel
    except ImportError:subprocess.run([sys.executable,'-m','pip','install','--break-system-packages','-q','faster-whisper'],check=True);from faster_whisper import WhisperModel
    m_=_m.setdefault(model,None) or WhisperModel(model,device='cpu',compute_type='int8');_m[model]=m_
    seg,_=m_.transcribe(y,language=lang,word_timestamps=True,condition_on_previous_text=False)
    N=lambda w:re.sub(r'[^\w\u0900-\u0DFF]','',w).lower()
    H=[(N(w.word),w.start,w.end) for s in seg for w in s.words];H=[h for h in H if h[0]]
    R=[(N(w),i) for i,l in enumerate(L) for w in clean(l.get('hi') or l['text']).split()];R=[r for r in R if r[0]]
    if not H:raise SystemExit('No speech found in this audio file')
    n,m=len(R),len(H);D=np.zeros((n+1,m+1));B=np.zeros((n+1,m+1),int);D[1:,0]=-.45*np.arange(1,n+1);B[1:,0]=1;D[0,1:]=-.45*np.arange(1,m+1);B[0,1:]=2
    for i in range(1,n+1):
        for j in range(1,m+1):
            q=2*difflib.SequenceMatcher(None,R[i-1][0],H[j-1][0]).ratio()-.7;c=(D[i-1,j-1]+q,D[i-1,j]-.45,D[i,j-1]-.45);B[i,j]=int(np.argmax(c));D[i,j]=max(c)
    i,j=n,m;M={}
    while i>0 or j>0:
        b=B[i,j]
        if b==0:M[i-1]=j-1;i-=1;j-=1
        elif b==1:i-=1
        else:j-=1
    ks=sorted(M);ts=np.interp(range(n),ks,[H[M[k]][1] for k in ks]);te=np.interp(range(n),ks,[H[M[k]][2] for k in ks])
    for i,l in enumerate(L):
        idx=[k for k,r in enumerate(R) if r[1]==i];l['start'],l['end']=float(ts[idx[0]]),float(max(te[idx[-1]],ts[idx[0]]+.25))
    for p,q in zip(L,L[1:]):
        if q['start']<p['end']:p['end']=q['start']=(p['end']+q['start'])/2
    return len(ks)/max(1,n)
