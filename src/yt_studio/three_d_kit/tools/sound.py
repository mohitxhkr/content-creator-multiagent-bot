#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""python3 sound.py <project>  -> work/mix.wav   (voice untouched, music+SFX under it, -14 LUFS)
Cues come from script.json:
 "music":{"mood":"khauf|udaas|raaz","db":-15,"mute":[["L11-0.4","L11"]], "end":"L12.6+2"}   (every value optional)
 "sfx":[{"at":"L9","type":"boom","db":-6}]
 types: boom hit heartbeat creak knock whoosh riser drip steps payal thunder whisper scream sting wind paper bell
Own file: {"at":"L3","file":"sfx/kundi.mp3","db":-8}"""
import credit;credit.check(False)
import sys,json,re,subprocess,pathlib
import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
SR=44100;P=pathlib.Path(sys.argv[1]);S=json.load(open(P/'script.json'));TL=json.load(open(P/'work/timeline.json'));N=int(TL['duration']*SR);R=np.random.default_rng(sum(map(ord,S.get('title','x'))))
def T(x):
    if isinstance(x,(int,float)):return float(x)
    m=re.match(r'^(L\w+?)(?:\.(\d+))?([+-][\d.]+)?$',x);l=next(q for q in TL['lines'] if q['id']==m[1]);return(l['words'][int(m[2])]['s'] if m[2] else l['start'])+float(m[3] or 0)
def load(f):return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',str(f),'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32).reshape(-1,2).copy()
t_=lambda d:np.arange(int(d*SR))/SR
def bp(x,lo,hi,o=2):return sosfilt(butter(o,[max(20,lo),min(hi,20000)],'band',fs=SR,output='sos'),x)
def lp(x,f,o=2):return sosfilt(butter(o,f,'low',fs=SR,output='sos'),x)
def hp(x,f,o=2):return sosfilt(butter(o,f,'high',fs=SR,output='sos'),x)
ns=lambda d:R.standard_normal(int(d*SR))
def env(n,a,d):e=np.exp(-np.arange(n)/SR/d);k=max(1,int(a*SR));e[:k]*=np.linspace(0,1,k);return e
def room(d=1.8,dark=3500):
    n=int(d*SR);return np.stack([lp(R.standard_normal(n)*np.exp(-np.arange(n)/SR/(d/5)),dark) for _ in(0,1)],1)*np.r_[np.linspace(0,1,400),np.ones(n-400)][:,None]
IR=room();IR/=np.sqrt((IR**2).sum(0));IRL=room(4,2200);IRL/=np.sqrt((IRL**2).sum(0))
def wet(x,k=.35,ir=IR):
    x=np.stack([x,x],1) if x.ndim==1 else x;w=np.stack([fftconvolve(x[:,i],ir[:,i]) for i in(0,1)],1);o=w*k;o[:len(x)]+=x*(1-k*.4);return o
def wob_(n,f,d,b=0):x=np.interp(np.arange(n),np.linspace(0,n,max(4,int(n/SR*f)+3)),R.uniform(-1,1,max(4,int(n/SR*f)+3)));return b+x*d
def pluck(f,d=2.5,br=.5):
    n=int(d*SR);p=int(SR/f);x=lp(np.r_[R.uniform(-1,1,p),np.zeros(n-p)],2500+6000*br);b=np.zeros(p+1);from_=None
    from scipy.signal import lfilter
    a=np.zeros(p+2);a[0]=1;a[p]=-.4985;a[p+1]=-.4985;return lfilter([1],a,x)*env(n,.001,d/2.2)
class F:
    def boom(s):t=t_(3);x=np.sin(2*np.pi*(34*t+26*(1-np.exp(-t*9))/9*2.2))*env(len(t),.004,.8);return wet(np.tanh(1.8*x)+lp(ns(3),220)*env(len(t),.002,.25)*1.4,.4,IRL)
    def hit(s):t=t_(1.6);x=np.tanh(2.5*np.sin(2*np.pi*(48*t+3*(1-np.exp(-t*30))))*env(len(t),.001,.22));x+=bp(ns(1.6),180,2600)*env(len(t),.001,.05)*1.1;x+=sum(np.sin(2*np.pi*f*t)*env(len(t),.001,.35)*.10 for f in(311,466,622,933));return wet(x,.5,IRL)
    def heartbeat(s):
        o=np.zeros(int(2.4*SR))
        for b in(0,.95):
            for d,g in((0,1),(.24,.7)):t=t_(.35);x=np.sin(2*np.pi*(44*t+1.2*(1-np.exp(-t*40))))*env(len(t),.008,.07)*g;i=int((b+d)*SR);o[i:i+len(x)]+=x
        return wet(np.tanh(o*1.6),.12)
    def creak(s):
        d=1.7;n=int(d*SR);r=np.clip(wob_(n,3,18,34),9,70)*np.linspace(.8,1.35,n);ph=np.cumsum(r/SR);pul=np.r_[0,np.diff(np.floor(ph))]*(1+.5*R.uniform(-1,1,n));x=sum(bp(pul,f*.93,f*1.07,1)*g for f,g in((410,1),(730,.9),(1240,.7),(2100,.4),(3300,.2)));return wet(x*np.sin(np.linspace(0,np.pi,n))**.4*8,.3)
    def knock(s):
        o=np.zeros(int(1.5*SR))
        for k in range(3):t=t_(.3);x=sum(np.sin(2*np.pi*f*(1+R.uniform(-.02,.02))*t)*env(len(t),.0008,q)*g for f,q,g in((118,.06,1),(196,.045,.8),(342,.025,.6),(690,.012,.4)))+bp(ns(.3),300,3000)*env(len(t),.0005,.008);i=int((k*.36+R.uniform(0,.02))*SR);o[i:i+len(x)]+=x*(.85+.1*k)
        return wet(np.tanh(o*1.5),.3)
    def whoosh(s):n=int(.7*SR);x=ns(.7);e=np.sin(np.linspace(0,np.pi,n))**2.2;return wet((bp(x,250,900)*e+bp(x,900,3800)*e**2*.7)*1.5,.2)
    def riser(s):n=int(2.2*SR);k=np.linspace(0,1,n);x=ns(2.2);o=bp(x,200,1100)*k**2+bp(x,1500,6000)*k**4*.8+.4*np.sin(2*np.pi*np.cumsum(70+230*k**2)/SR)*k**2;o[-int(.02*SR):]*=np.linspace(1,0,int(.02*SR));return wet(o,.15)
    def drip(s):t=t_(.25);return wet(np.sin(2*np.pi*np.cumsum(820+900*np.exp(-((t-.03)/.02)**2)+400*t)/SR)*env(len(t),.002,.035),.6,IRL)
    def steps(s):
        o=np.zeros(int(2.0*SR))
        for k in range(4):x=lp(ns(.22),420)*env(int(.22*SR),.003,.04)*2.2+bp(ns(.22),900,4200)*env(int(.22*SR),.012,.03)*.35;i=int((k*.46+R.uniform(0,.03))*SR);o[i:i+len(x)]+=x*(.8+.2*(k%2))
        return wet(o,.25)
    def payal(s):
        o=np.zeros(int(1.5*SR))
        for k in range(3):
            for _ in range(16):t=t_(.4);f=R.uniform(3800,8200);x=np.sin(2*np.pi*f*t)*env(len(t),.0004,R.uniform(.02,.08));i=int((k*.44+abs(R.normal(0,.035)))*SR);o[i:i+len(x)][:]+=x[:len(o[i:i+len(x)])]*R.uniform(.05,.2)
        return wet(o,.45,IRL)
    def thunder(s):n=int(4*SR);x=lp(ns(4),160)*np.clip(wob_(n,9,.7,.6),0,2)*env(n,.03,1.3)*4;return wet(x+bp(ns(4),200,2500)*env(n,.002,.07),.4,IRL)
    def whisper(s):n=int(1.8*SR);x=ns(1.8);a=np.clip(wob_(n,7,.9,.35),0,1);return wet((bp(x,1700,3200)+bp(x,3800,7500)*.6)*a*np.sin(np.linspace(0,np.pi,n)),.6,IRL)
    def scream(s):n=int(1.3*SR);k=np.linspace(0,1,n);f=np.cumsum(620+500*np.sin(k*np.pi)**.7+45*np.sin(2*np.pi*27*k*1.3)+wob_(n,30,40))/SR;x=np.tanh(3*sum(np.sin(2*np.pi*f*h)/h for h in range(1,9)));return wet((bp(x,700,4200)+bp(ns(1.3),1500,6000)*.3)*np.sin(np.linspace(0,np.pi,n))**.5,.45,IRL)
    def sting(s):n=int(2.6*SR);t=t_(2.6);x=sum(np.tanh(2*np.sin(2*np.pi*f*t*(1+.004*np.sin(2*np.pi*6.3*t+f))))*g for f,g in((233,.5),(247,.5),(349,.4),(370,.4),(523,.25),(554,.25)));return wet(lp(x,3800)*env(n,.004,.75)*.7+F.hit(s)[:n,0]*.8,.45,IRL)
    def wind(s):n=int(5*SR);return wet(bp(ns(5),180,700)*np.clip(wob_(n,1.2,.6,.6),0,2)*np.sin(np.linspace(0,np.pi,n)),.2)
    def paper(s):n=int(.6*SR);return wet(hp(ns(.6),1800)*np.clip(wob_(n,40,1,0),0,1)*np.sin(np.linspace(0,np.pi,n)),.1)
    def bell(s):t=t_(4);return wet(sum(np.sin(2*np.pi*410*h*t)*env(len(t),.001,d)*g for h,d,g in((.5,2,.4),(1,1.5,.7),(2.0,.9,.5),(2.76,.6,.4),(5.4,.25,.2))),.4,IRL)
def rms(x,g=.02):x=x.mean(1) if x.ndim>1 else x;b=x[:len(x)//1024*1024].reshape(-1,1024);r=np.sqrt((b**2).mean(1));r=r[r>g*r.max()];return np.sqrt((r**2).mean())
V=load(P/'work/voice.wav');V=np.pad(V,((0,max(0,N-len(V))),(0,0)))[:N];vr=rms(V,.1)
# ---- music bed
M=S.get('music',{});mood=M.get('mood','khauf');root={'khauf':49.0,'udaas':55.0,'raaz':46.25}[mood]*2**(R.integers(-2,3)/12);n=N;t=np.arange(n)/SR;bed=np.zeros((n+SR*6,2))
for ch in(0,1):
    d=sum(np.sin(2*np.pi*root*h*t*(1+R.uniform(-.0015,.0015))+R.uniform(0,6))*g*(1+.4*np.sin(2*np.pi*R.uniform(.05,.16)*t+R.uniform(0,6))) for h,g in((1,1),(1.5,.35),(2,.6),(2.02,.35),(3,.22),(4.02,.12)));bed[:n,ch]+=d*.35+lp(R.standard_normal(n),420)*np.clip(wob_(n,.4,.5,.5),0,1)*.5+bp(R.standard_normal(n),2500,7000)*.018
sc={'khauf':[0,1,3,7,8,12],'udaas':[0,2,3,7,8,12],'raaz':[0,1,4,6,7,12]}[mood];q=.6;prev=0
while q<TL['duration']-2:
    k=int(R.integers(0,len(sc)));k=k if k!=prev else (k+1)%len(sc);prev=k;x=pluck(root*4*2**(sc[k]/12)*(1 if R.random()<.7 else 2),3,.25)*R.uniform(.5,1);x=wet(x*.55,.7,IRL);i=int(q*SR);e=min(len(bed),i+len(x));bed[i:e]+=x[:e-i]*np.array([R.uniform(.5,1),R.uniform(.5,1)]);q+=R.choice([.75,1.1,1.5,2.2])
bed=bed[:n];g=np.ones(n)
for a,b in M.get('mute',[]):
    i,j=int(T(a)*SR),int(T(b)*SR);g[max(0,i):j]=0
k=int(.12*SR);g=np.convolve(np.pad(g,k,'edge'),np.ones(k)/k,'same')[k:-k];bed*=g[:,None]
if M.get('end'):i=int(T(M['end'])*SR);bed[i:]=0
bed[:int(.2*SR)]*=np.linspace(0,1,int(.2*SR))[:,None];db=lambda x:10**(x/20)
if M.get('file'):mf=load(P/M['file']);mf=np.tile(mf,(n//len(mf)+1,1))[:n];bed=mf*g[:,None]
sp=np.zeros(n)
for l in TL['lines']:sp[int(l['start']*SR):int(l['end']*SR)]=1
k=int(.25*SR);duck=1-.32*np.convolve(sp,np.ones(k)/k,'same');mus=bed/rms(bed)*vr*db(M.get('db',-15)+2)*duck[:,None]
fx=np.zeros((n,2));fn=F()
for c in S.get('sfx',[]):
    x=load(P/c['file']) if c.get('file') else getattr(fn,c['type'])();x=x/np.abs(x).max()*np.abs(V).max()*db(c.get('db',-7));i=int(T(c['at'])*SR)
    if c.get('endAt'):i-=0
    if c.get('type')=='riser':i-=int(2.2*SR)      # riser peaks exactly at "at"
    s=max(0,-i);i=max(0,i);e=min(n,i+len(x)-s);fx[i:e]+=x[s:s+e-i]
if M.get('end'):i=int(T(M['end'])*SR);k=int(.03*SR);fx[i:i+k]*=np.linspace(1,0,k)[:,None];fx[i+k:]=0
import soundfile as sf
sf.write(P/'work/_pre.wav',V+mus+fx,SR,subtype='FLOAT')
r=subprocess.run(['ffmpeg','-hide_banner','-i',str(P/'work/_pre.wav'),'-af','loudnorm=print_format=json','-f','null','-'],capture_output=True,text=True).stderr;I=float(re.search(r'"input_i" : "([-\d.]+)"',r)[1])
subprocess.run(['ffmpeg','-v','error','-y','-i',str(P/'work/_pre.wav'),'-af',f'volume={-14-I+.6}dB,alimiter=limit=0.84:level=false:attack=2:release=60','-ar','48000',str(P/'work/mix.wav')],check=True)
a=lambda x:round(20*np.log10(rms(x)/vr),1);print('music',a(mus),'dB vs voice | sfx cues',len(S.get('sfx',[])),'| work/mix.wav')
