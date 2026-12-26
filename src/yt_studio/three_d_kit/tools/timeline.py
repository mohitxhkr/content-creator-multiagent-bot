#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""script.json + voice audio -> timeline.json (line/word times, lip-sync, captions)
python3 timeline.py script.json voice.(wav|mp3) out/timeline.json [--times lines_time.json]
Without --times the voiceover is aligned with faster-whisper (uses each line's Hindi "hi" text)."""
import credit;credit.check(False)
import sys,json,re,subprocess,difflib,argparse
import numpy as np
A=argparse.ArgumentParser();A.add_argument('script');A.add_argument('voice');A.add_argument('out');A.add_argument('--times');A.add_argument('--model',default='small');a=A.parse_args()
from align import align,clean
S=json.load(open(a.script));SR=16000
raw=subprocess.run(['ffmpeg','-v','error','-i',a.voice,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout
y=np.frombuffer(raw,np.float32);dur=len(y)/SR+S.get('tail',0)
hop=SR//30;env=np.array([np.sqrt(np.mean(y[max(0,i-hop//2):i+hop]**2)+1e-9) for i in range(0,len(y),hop)]);ref=np.percentile(env,92);env=np.clip(env/ref,0,1.2)
syl=lambda w:max(1,len(re.findall(r'[aeiou]+',w.lower())))+.35*len(re.findall(r'[,.!?…]',w))
def spread(text,s,e):
    W=text.split();k=np.array([syl(w) for w in W],float);c=np.r_[0,np.cumsum(k)]/k.sum();return[{'w':w,'s':round(float(s+c[i]*(e-s)),3),'e':round(float(s+c[i+1]*(e-s)),3)} for i,w in enumerate(W)]
L=S['lines']
for l in L:l['text']=clean(l['text'])
if a.times:
    T={x[0]:x[1:] for x in json.load(open(a.times))}
    for l in L:l['start'],l['end']=T[l['id']];l['words']=spread(l['text'],l['start'],l['end'])
else:
    good=align(y,L,S.get('lang','hi'),a.model)
    for l in L:                                   # snap to the real voice: skip silence at both ends of the line
        i,j=int(l['start']*30),max(int(l['start']*30)+4,int(l['end']*30));on=np.where(env[i:j]>.10)[0]
        head=[k for k in range(1,min(15,j-i)) if env[i+k]>.10 and k>=4 and (env[i+k-4:i+k]<=.10).all()]   # tail of the previous line, then a pause
        if head and (j-i-head[-1])>8:on=on[on>=head[-1]]
        if len(on)>2:l['start'],l['end']=max(l['start'],(i+on[0]-1)/30),min(l['end']+.1,(i+on[-1]+2)/30)
    for l in L:l['words']=spread(l['text'],l['start'],l['end'])
    print(f'aligned {good*100:.0f}% words');good<.6 and print('WARNING: script and voiceover differ - ask for the exact spoken text')
def visemes(l):
    out=[[l['start']-.06,'rest']]
    for w in l['words']:
        t=re.sub(r'[^a-z]','',w['w'].lower());tk=re.findall(r'aa|ai|au|ee|oo|[aeiou]|[mbp]h?|[fvw]|[^aeioumbpfvw]+',t);seq=[]
        for x in tk:
            v={'aa':'A','a':'A','ai':'E','e':'E','au':'O','o':'O','ee':'I','i':'I','oo':'U','u':'U'}.get(x);seq.append((v,2.2 if x=='aa' else 1.6) if v else ('M',.9) if x[0] in'mbp' else ('F',.7) if x[0] in'fvw' else ('T',.6))
        if not seq:continue
        k=sum(q[1] for q in seq);c=w['s'];d=(w['e']-w['s'])/k
        for v,g in seq:out.append([round(c,3),v]);c+=g*d
        if re.search(r'[,.!?…]$',w['w']):out.append([round(max(c-.05,w['s']),3),'rest'])
    out.append([l['end'],'rest']);return out
caps=[];WIDE=str(S.get('ratio','9:16')).startswith('16');MX=44 if WIDE else 26
for l in L:
    l['vis']=visemes(l)
    if l.get('cap')is False:continue
    W=l['words'];ch=[];cur=[]
    for w in W:
        if cur and len(' '.join(x['w'] for x in cur+[w]))>MX:ch.append(cur);cur=[]
        cur.append(w)
        if re.search(r'[.!?…,]$',w['w']) and len(' '.join(x['w'] for x in cur))>7:ch.append(cur);cur=[]
    if cur:
        if ch and len(cur)==1 and len(cur[0]['w'])<7 and len(' '.join(x['w'] for x in ch[-1]+cur))<MX+8:ch[-1]+=cur
        else:ch.append(cur)
    for c in ch:
        s=' '.join(x['w'] for x in c);rows=[s]
        if len(s)>22 and not WIDE:ws=s.split();k=min(range(1,len(ws)),key=lambda q:abs(len(' '.join(ws[:q]))-len(' '.join(ws[q:])))) if len(ws)>1 else 0;rows=[' '.join(ws[:k]),' '.join(ws[k:])] if k else [s]
        caps.append({'s':c[0]['s'],'e':c[-1]['e'],'rows':rows})
for p,q in zip(caps,caps[1:]+[{'s':dur}]):p['e']=min(q['s'],p['e']+.35)
json.dump({'duration':round(dur,3),'lines':L,'caps':caps,'env':[round(float(e),3) for e in env]},open(a.out,'w'),ensure_ascii=False)
print('duration',round(dur,2),'| lines');[print(' ',l['id'],l['char'],round(l['start'],2),round(l['end'],2),l['text']) for l in L]
