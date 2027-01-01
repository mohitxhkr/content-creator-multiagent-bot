#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""python3 render.py <project> stills "1.2,3,L4,L6.2"   -> work/stills.jpg (contact sheet)
python3 render.py <project> shots                       -> one still from the middle of every shot
python3 render.py <project> video [--w 1080] [--ratio 16:9] -> out/video.mp4 (resumes if interrupted)
python3 render.py <project> cast                        -> work/cast.jpg (every character: face + full body)
python3 render.py <project> expr <id>                   -> work/expr.jpg (all expressions of one character)
python3 render.py <project> range 12.0 14.5             -> re-renders only that part, then run video again"""
import credit;credit.check(True)
import sys,json,os,base64,threading,http.server,time,subprocess,pathlib,re
KIT=pathlib.Path(__file__).resolve().parent.parent;PR=pathlib.Path(sys.argv[1]).resolve();mode=sys.argv[2];WD=PR/'work';OUT=PR/'out';OUT.mkdir(exist_ok=True)
_s=json.load(open(PR/'script.json')) if (PR/'script.json').exists() else {}
WIDE=(sys.argv[sys.argv.index('--ratio')+1] if '--ratio' in sys.argv else str(_s.get('ratio','9:16'))).startswith('16')
q_=int(sys.argv[sys.argv.index('--w')+1]) if '--w' in sys.argv else (1080 if mode in('video','range') else 540)   # short side
w,h=(q_*16//9,q_) if WIDE else (q_,q_*16//9)
class Q(http.server.SimpleHTTPRequestHandler):
    def translate_path(s,p):
        p=p.split('?')[0];return str(PR/p[7:]) if p.startswith('/_proj/') else str(KIT/p.lstrip('/'))
    def end_headers(s):s.send_header('Cache-Control','no-store');super().end_headers()
    def log_message(s,*a):pass
Q.extensions_map={**http.server.SimpleHTTPRequestHandler.extensions_map,'.js':'text/javascript','.woff2':'font/woff2'}
sv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Q);threading.Thread(target=sv.serve_forever,daemon=True).start()
from playwright.sync_api import sync_playwright
if mode in('cast','expr'):
    WD.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b=p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']);g=b.new_page();g.on('pageerror',lambda e:print('PAGE ERROR',e))
        g.goto(f'http://127.0.0.1:{sv.server_port}/engine/cast.html');g.wait_for_function('window.ready',timeout=60000)
        o={'story':'/_proj/story.js'}
        if mode=='expr':o.update(only=sys.argv[3],expr='neutral sad cry scared shocked angry smile laugh evil suspicious'.split())
        d=g.evaluate('o=>sheet(o)',o);f=WD/f'{mode}.jpg';f.write_bytes(base64.b64decode(d.split(',')[1]));print(f);b.close()
    sys.exit()
TL=json.load(open(WD/'timeline.json'))
def boot(p):
    b=p.chromium.launch(args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']);g=b.new_page()
    g.on('pageerror',lambda e:print('PAGE ERROR',e));g.on('console',lambda m:m.type=='error' and print('PAGE',m.text))
    g.goto(f'http://127.0.0.1:{sv.server_port}/engine/index.html');g.wait_for_function('window.ready',timeout=60000)
    return b,g,g.evaluate('o=>init(o)',{'story':'_proj/story.js','timeline':TL,'w':w,'h':h})
def T(x):
    m=re.match(r'^(L\w+?)(?:\.(\d+))?([+-][\d.]+)?$',x)
    if not m:return float(x)
    l=next(q for q in TL['lines'] if q['id']==m[1]);return (l['words'][int(m[2])]['s'] if m[2] else l['start'])+float(m[3] or 0)
def frame(g,f):return base64.b64decode(g.evaluate('f=>{renderFrame(f);return grab()}',f).split(',')[1])
with sync_playwright() as p:
    b,g,I=boot(p)
    if mode in('stills','shots'):
        from PIL import Image,ImageDraw;import io
        ts=[T(x) for x in sys.argv[3].split(',')] if mode=='stills' else [s+(e-s)*.55 for s,e in I['shots']]
        im=[];TW,TH=(640,360) if WIDE else (360,640)
        for t in ts:
            q=time.time();i=Image.open(io.BytesIO(frame(g,round(t*30))));i=i.resize((TW,TH));ImageDraw.Draw(i).text((8,6),f'{t:.2f}s',fill='yellow');im.append(i);print(f'{t:.2f} {time.time()-q:.1f}s',flush=True)
        c=min(3 if WIDE else 6,len(im));S=Image.new('RGB',(TW*c,TH*((len(im)+c-1)//c)));[S.paste(i,(TW*(k%c),TH*(k//c))) for k,i in enumerate(im)];S.save(WD/'stills.jpg',quality=88);print(WD/'stills.jpg')
    else:
        F=WD/f'frames{w}x{h}';F.mkdir(exist_ok=True);N=I['frames'];a,z=(0,N) if mode=='video' else (round(T(sys.argv[3])*30),min(N,round(T(sys.argv[4])*30)))
        step=max(1,int(sys.argv[sys.argv.index('--step')+1])) if '--step' in sys.argv else 1
        indices=list(range(a,z,step)) if mode=='video' else list(range(a,z))
        todo=[(k_i,f) for k_i,f in enumerate(indices) if mode=='range' or not(F/f'{k_i if mode=="video" else f:05d}.jpg').exists()];t0=time.time()
        for k,(out_i,f) in enumerate(todo):
            for tr in range(3):
                try:d=frame(g,f);break
                except Exception as e:
                    if tr==2:raise
                    print('browser restart',str(e)[:120],flush=True);b.close();b,g,I=boot(p)
            q=F/f'{out_i:05d}.tmp';q.write_bytes(d);q.rename(F/f'{out_i:05d}.jpg')
            if k%30==0:print(f'{k}/{len(todo)} {time.time()-t0:.0f}s',flush=True)
    b.close()
if mode=='video':
    step=max(1,int(sys.argv[sys.argv.index('--step')+1])) if '--step' in sys.argv else 1
    in_fps=30.0/step
    au=WD/'mix.wav';au=au if au.exists() else WD/'voice.wav'
    subprocess.run(['ffmpeg','-v','error','-y','-framerate',str(in_fps),'-i',str(F/'%05d.jpg'),'-i',str(au),'-r','30','-c:v','libx264','-preset','medium','-crf','20','-maxrate','12M','-bufsize','24M','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(OUT/'video.mp4')],check=True);print('DONE',OUT/'video.mp4')
