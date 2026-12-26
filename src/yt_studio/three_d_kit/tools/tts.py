#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""Free offline Hindi voice (Kokoro). python3 tts.py script.json out_dir  -> out_dir/voice.wav + out_dir/lines_time.json
Use only when the user has no voiceover. ElevenLabs/own voice always sounds better."""
import credit;credit.check(False)
from align import clean
import sys,json,os,urllib.request,subprocess,pathlib
import numpy as np
def need():
    try: import kokoro_onnx,soundfile
    except ImportError: subprocess.run([sys.executable,'-m','pip','install','--break-system-packages','-q','kokoro-onnx','soundfile'],check=True)
need();import soundfile as sf
from kokoro_onnx import Kokoro
C=pathlib.Path.home()/'.cache/kokoro';C.mkdir(parents=True,exist_ok=True);B='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
for f in('kokoro-v1.0.int8.onnx','voices-v1.0.bin'):
    if not(C/f).exists():urllib.request.urlretrieve(B+f,C/(f+'.part'));os.rename(C/(f+'.part'),C/f)
S=json.load(open(sys.argv[1]));out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True);k=Kokoro(str(C/'kokoro-v1.0.int8.onnx'),str(C/'voices-v1.0.bin'))
SR=44100;buf=[];t=S.get('lead',.15);T=[];buf.append(np.zeros(int(SR*t),np.float32))
for L in S['lines']:
    v=S.get('voices',{}).get(L['char'],{});a,sr=k.create(clean(L['hi']),voice=v.get('voice','hf_alpha'),speed=L.get('speed',v.get('speed',1.0)),lang='hi')
    a=np.asarray(a,np.float32);i=np.where(np.abs(a)>.01)[0];a=a[max(0,i[0]-300):i[-1]+900] if len(i) else a
    sf.write('/tmp/_k.wav',a,sr);p=L.get('pitch',v.get('pitch',1.0));fx=f'asetrate={int(sr*p)},aresample={SR},atempo={1/p:.4f}'+(','+v['fx'] if v.get('fx') else '')+(','+L['fx'] if L.get('fx') else '')
    subprocess.run(['ffmpeg','-v','error','-y','-i','/tmp/_k.wav','-af',fx,'-ar',str(SR),'-ac','1','/tmp/_k2.wav'],check=True);a,_=sf.read('/tmp/_k2.wav',dtype='float32')
    r=np.sqrt(np.mean(a[np.abs(a)>.02]**2)) if len(a) else 1;a=a*(.12*L.get('gain',1)/max(r,1e-4));a=np.tanh(a*1.1)/1.1
    T.append([L['id'],t,t+len(a)/SR]);buf.append(a);g=L.get('gap',.22);buf.append(np.zeros(int(SR*g),np.float32));t+=len(a)/SR+int(SR*g)/SR
sf.write(out/'voice.wav',np.concatenate(buf),SR);json.dump(T,open(out/'lines_time.json','w'));print('voice.wav',round(t,2),'s');[print(x[0],round(x[1],2),round(x[2],2)) for x in T]
