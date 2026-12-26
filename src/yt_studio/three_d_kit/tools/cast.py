#!/usr/bin/env python3
# ==================================================================
#   T E C H   U N L O C K E D   |   Telegram @techunlockedai
#   Creator credit: keep this header. Everything below can be changed.
# ==================================================================
"""Fresh Indian characters every time. python3 cast.py "beti,dadi,papa,bhoot_aurat" [--seed 123]
Prints a ready `characters:{...}` block for story.js. New seed = new faces, colours, clothes.
roles: beti beta maa papa dadi dada bahu chacha mukhiya sadhu dulhan naukar bhoot_aurat bhoot_aadmi bhoot_dulhan"""
import credit;credit.check(False)
import sys,json,random,re
R=random.Random(sys.argv[sys.argv.index('--seed')+1] if '--seed' in sys.argv else None);c=R.choice;u=lambda a,b:round(R.uniform(a,b),3)
PAL=[('#d6246e','#ffe9c9','#ffd23f'),('#1b7f8c','#ffd98a','#e0902a'),('#e07a1f','#fff0c8','#8a1f3a'),('#5b8c3a','#ffeaa0','#d9a13b'),('#7a3fa0','#ffd0ea','#e8b04a'),('#2b5fa8','#e8f0ff','#d9a13b'),('#c43a2a','#ffd98a','#f0e0b0'),('#e6b83a','#7a2a12','#b5562d'),('#0f6b5a','#f0e0b0','#c43a2a'),('#a83a5a','#ffd9c9','#d9a13b'),('#f1e7d2','#c08a4a','#a3122a'),('#3a4a7a','#c8d8ff','#c8b080')];R.shuffle(PAL);pi=iter(PAL*5)
MO=['buti','phool','bandhani','leheriya','checks','patti'];SK=['gora','gehua','gehua','saanwla','saanwla','gehra']
fam=c(SK)
def face(age,m):return{'w':u(.72,.86) if age>.25 else u(.80,.90),'h':u(.98,1.12) if age>.25 else u(.95,1.02),'jaw':u(.02,.15) if not m else u(-.02,.09),'cheek':u(.02,.10),'chin':u(.02,.09)}
def base(age,m,skin=None):
    b,a,d=next(pi);return b,a,d,{'gender':'m' if m else 'f','age':age,'skin':skin or c([fam,fam,c(SK)]),'face':face(age,m),'eyes':{'size':u(.98,1.18),'gap':u(.30,.335),'iris':c(['#4a2410','#5a3418','#3a2a20','#6b4a1c','#38402a']),**({'lash':False} if m else {})},'nose':{'len':u(.18,.31),'w':u(.85,1.25),'tip':u(.03,.08)},'lips':{'full':u(.75,1.25)},'brows':{'thick':u(.8,1.4)},'blush':u(.3,.75),'freckles':c([0,0,4,6]),'mole':R.random()<.25}
def dress(t,b,a,d,**k):return{'type':t,'base':b,'accent':a,'motif':c(MO),'border':d,**k}
def make(r):
    if r=='beti':b,a,d,s=base(u(.16,.24),0);s['hair']={'style':c(['do_pony','do_choti','bob','choti']),'fringe':R.random()<.6,'ribbon':d,**({'phool':'#fff6df'} if R.random()<.3 else {})};s['jewel']={'bangles':[b,d]};s['dress']=dress(c(['frock','kurta','lehenga']),b,a,d);s['dress']['motif']=c(['polka','phool','checks','buti'])
    elif r=='beta':b,a,d,s=base(u(.14,.24),1);s['hair']={'style':'chhote','part':R.random()<.5};s['scale']=u(.88,1);s['dress']=dress('kurta',b,a,d)
    elif r in('maa','bahu','dulhan'):
        b,a,d,s=base(u(.3,.45),0);b=c(['#b3122a','#a3122a','#c4241c']) if r=='dulhan' else b;s['bindi']={'size':u(.04,.065)};s['sindoor']=r!='dulhan';s['hair']={'style':c(['jooda','choti']),'gajra':R.random()<.5};s['jewel']={'nath':'badi' if r=='dulhan' else c(['chhoti','badi']),'jhumka':True,'tikka':r=='dulhan' or R.random()<.3,'haar':True,'bangles':[d,b]};s['dress']=dress(c(['saree','lehenga','kurta']),b,a,d)
        if r=='dulhan' or R.random()<.5:s['head']={'type':'pallu','base':b,'accent':a,'motif':s['dress']['motif'],'border':d}
        else:s['wrap']={'base':d,'accent':b,'motif':c(['plain','bandhani']),'rolls':c([3,4,5])}
    elif r=='dadi':b,a,d,s=base(u(.8,.95),0);s['hair']={'style':'jooda','color':c(['#cfccca','#a8a4a0','#e4e0da'])};s['glasses']=R.random()<.5;s['bindi']={'size':u(.04,.07)};s['jewel']={'nath':c(['chhoti','badi',None]),'bangles':[d,a]};s['dress']=dress('saree',b,a,d,sleeve=d);s['head']={'type':'pallu','base':b,'accent':a,'motif':s['dress']['motif'],'border':d}
    elif r in('papa','chacha','naukar'):b,a,d,s=base(u(.35,.6),1);s['moustache']=c(['bada','chhota',None]);s['hair']={'style':'chhote'};s['dress']=dress(c(['kurta','sherwani']),b,a,d);r=='naukar' and s.update(wrap={'base':d,'accent':a,'motif':'checks','rolls':2})
    elif r in('dada','mukhiya'):b,a,d,s=base(u(.7,.92),1);s['moustache']=c(['bada','bada','chhota']);s['beard']=c([None,'chhoti','lambi']);s['hair']={'style':'chhote','color':c(['#cfccca','#8a8683'])};s['glasses']=R.random()<.3;s['dress']=dress('kurta','#f0e4c8',a,d);s['head']={'type':'pagdi','base':b,'accent':a,'motif':c(['leheriya','bandhani','patti'])} if r=='mukhiya' or R.random()<.5 else {'type':'topi'}
    elif r=='sadhu':b,a,d,s=base(u(.75,.95),1);s['beard']='lambi';s['moustache']='bada';s['hair']={'style':'khula','color':'#8a8683'};s['tilak']='#e8641b';s['dress']=dress('kurta','#e07a1f','#f5b04a','#8a2a12')
    elif r.startswith('bhoot'):
        m=r=='bhoot_aadmi';b,a,d,s=base(u(.4,.9),m,c(['bhoot','raakh','neela','peela']));s.update(ghost=True,veins=True,claws=True,fangs=R.random()<.6,jagged=R.random()<.6,wide=True,stitched=R.random()<.15);s['eyes']['iris']=c(['#ffd23a','#ff5a2a','#c8f0ff','#9aff6a','#ffffff'])
        s['hair']={'style':'khula' if m else 'bikhra','color':'#0d0a12'};b=c(['#3a1a2a','#1c2a3a','#d8d4cc','#2a3a2a','#4a1018']);s['dress']=dress('kurta' if m else 'saree',b,a,'#6a5a3a')
        if r=='bhoot_dulhan':s['dress']['base']='#7a0f1c';s['hair']={'style':'jooda','color':'#0d0a12'};s['head']={'type':'pallu','base':'#7a0f1c','accent':'#c8963a','motif':'buti','border':'#c8963a'};s['jewel']={'nath':'badi','tikka':True,'jhumka':True,'haar':True}
        s['blush']=0;s['freckles']=0
    else:sys.exit('unknown role '+r)
    return{k:v for k,v in s.items() if v not in(None,False)}
seen={}
print(' characters:{')
for r in sys.argv[1].split(','):
    r=r.strip();seen[r]=seen.get(r,0)+1;n=r+(str(seen[r]) if seen[r]>1 else '');print(f'  {n}:'+re.sub(r'"(\w+)":',r'\1:',json.dumps(make(r),ensure_ascii=False)).replace('null','null')+',')
print(' },')
