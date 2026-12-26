// ==================================================================
//   T E C H   U N L O C K E D   |   Telegram @techunlockedai
//   Creator credit: keep this header. Everything below can be changed.
// ==================================================================
// Gudiya-style 3D character: everything comes from one plain spec object (see SKILL.md > Character sheet)
import {THREE,V,clamp,lerp,smooth,gauss,rng,wob,curve,mat,glow,gold,shade,gridGeo,gridSet,tubeSet,tube,spline,ball,cyl,at,fabric,canvasTex,speckle} from './util.js';
const PI=Math.PI;
export const SKIN={gora:'#f2c3a0',gehua:'#e3a878',saanwla:'#c98858',gehra:'#9c6240',bhoot:'#7f8bb0',raakh:'#9a97a3',neela:'#5a67a8',peela:'#b3a27a'};
/* Expressions. brow: [inner raise, outer raise], lid: [upper open, lower open] radians, tilt: + = sad outer corner down */
export const EXPR={
 neutral:{brow:[0,0],lid:[.62,.46],tilt:.0,smile:.05,open:0,w:1},
 sad:{brow:[.10,-.05],lid:[.50,.44],tilt:.16,smile:-.55,open:.05,w:.9},
 cry:{brow:[.13,-.06],lid:[.34,.34],tilt:.2,smile:-.75,open:.28,w:1},
 scared:{brow:[.12,.02],lid:[.74,.52],tilt:.10,smile:-.35,open:.16,w:.95},
 shocked:{brow:[.13,.11],lid:[.92,.70],tilt:.03,smile:-.2,open:.62,w:.78},
 angry:{brow:[-.13,.06],lid:[.40,.36],tilt:-.17,smile:-.45,open:.06,w:.95},
 smile:{brow:[.02,.03],lid:[.58,.34],tilt:.0,smile:.75,open:.06,w:1.1},
 laugh:{brow:[.05,.07],lid:[.38,.18],tilt:.02,smile:.95,open:.5,w:1.15},
 evil:{brow:[-.11,.09],lid:[.44,.30],tilt:-.13,smile:.95,open:.42,w:1.3},
 suspicious:{brow:[-.06,.04],lid:[.26,.24],tilt:-.05,smile:-.15,open:0,w:.9},
 thinking:{brow:[.01,.08],lid:[.42,.36],tilt:.03,smile:-.1,open:0,w:.85},
 relieved:{brow:[.07,.01],lid:[.16,.22],tilt:.10,smile:.3,open:.1,w:.95},
 blank:{brow:[0,0],lid:[.60,.55],tilt:0,smile:0,open:0,w:.9},
 dead:{brow:[.02,0],lid:[.66,.62],tilt:.04,smile:-.1,open:.3,w:.9}};
export const VIS={rest:[0,1,0],A:[.62,.98,0],E:[.34,1.12,0],I:[.20,1.2,0],O:[.5,.66,.7],U:[.26,.52,1],M:[-.04,.96,.1],F:[.10,1.0,0],T:[.18,1.04,0]};

const DEF={gender:'f',age:.3,scale:1,skin:'gehua',ghost:false,
 face:{w:.76,h:1.05,jaw:.11,cheek:.05,chin:.05,ears:true},
 eyes:{size:1.06,gap:.315,y:.10,iris:'#6b3514',lash:true,sclera:'#f6efe4'},
 nose:{len:.24,w:1,tip:.05}, lips:{full:1,color:null}, brows:{thick:1,color:'#20110d'},
 blush:.5,freckles:0,mole:false,bindi:null,sindoor:false,tilak:null,
 hair:{style:'khula',color:'#17100f',line:.60,part:true}, beard:null,moustache:null,
 head:null, wrap:null, dress:{type:'kurta',base:'#a1243a',accent:'#e8b04a',motif:'buti',border:'#d9a13b'},
 jewel:{nath:null,jhumka:false,tikka:false,haar:false,bangles:'#d9a13b'}, glasses:false, claws:false, fangs:false, stitched:false, veins:false};
const merge=(a,b)=>{const o={...a};for(const k in b||{})o[k]=(b[k]&&typeof b[k]==='object'&&!Array.isArray(b[k])&&a[k]&&typeof a[k]==='object')?merge(a[k],b[k]):b[k];return o;};

export function makeChar(id,spec){
  const S0=merge(DEF,spec),R=rng(id+(spec.seed||''));const C={id,spec:S0,root:new THREE.Group()};
  const skinHex=SKIN[S0.skin]||S0.skin,skinC=new THREE.Color(skinHex),ghost=S0.ghost;
  const sTex=canvasTex('skin'+(ghost?'g':'h'),512,512,(x,w,h,r)=>{x.fillStyle='#fff';x.fillRect(0,0,w,h);speckle(x,w,h,r,ghost?2600:1000,ghost?.10:.05,ghost?2.2:3);},[2,2]);
  const rimC=ghost?'#7fa0ff':'#ffb98a';
  const skinM=mat({color:skinC,map:sTex,roughness:.58,rim:.5,rimColor:rimC});
  const lidM=mat({color:skinC.clone().multiplyScalar(ghost?.42:.93),roughness:.6,rim:.3,rimColor:rimC});
  const f=S0.face,ey=S0.eyes,no=S0.nose,H=f.h;
  /* ---- analytic head surface ---- */
  const prof=t=>Math.pow(Math.max(0,1-Math.pow(Math.abs(t),2.35)),.5);
  const rx=y=>{const t=clamp(y/H,-1,1);return f.w*prof(t)*(1+f.jaw*2*t)+f.cheek*gauss(t+.30,.28);};
  const rz=y=>{const t=clamp(y/H,-1,1);return .84*prof(t)*(1+.02*t);};
  const ex=ey.gap,eY=ey.y,nT=eY+.04,nB=eY-.32,mY=-.53*H;
  const bumps=(x,y)=>{let z=0;const ax=Math.abs(x);
    const u=clamp((nT-y)/(nT-nB));const below=y<nB?gauss(y-nB,.075):1,above=y>nT?gauss(y-nT,.12):1;
    z+=(no.len*Math.pow(u,1.25)+.045)*gauss(x,lerp(.075,.115*no.w,u))*below*above;
    z+=no.tip*gauss(x,.10*no.w)*gauss(y-nB-.02,.09);
    z+=.075*gauss(ax-.105*no.w,.062)*gauss(y-nB-.005,.07);
    z-=.10*gauss(ax-ex,.19)*gauss(y-eY,.15);
    z+=.035*gauss(ax-ex,.24)*gauss(y-eY-.27,.10);
    z+=.055*gauss(ax-.40,.17)*gauss(y+.24,.17);
    z+=.06*gauss(x,.27)*gauss(y-mY,.17)+f.chin*1.3*gauss(x,.17)*gauss(y+.83*H,.13);
    if(S0.age>.6){z-=.03*gauss(ax-.47,.10)*gauss(y+.42,.18);z-=.02*gauss(ax-.33-(nB-y)*.35,.03)*smooth(-.75,-.5,y)*smooth(-.15,-.3,y);}
    return z;};
  const surf=(x,y)=>{const r=rx(y);const q=clamp(x/Math.max(r,.01),-.999,.999);return rz(y)*Math.sqrt(1-q*q)+bumps(x,y);};
  C.surf=surf;
  const head=new THREE.Group(),neckP=new THREE.Group();C.head=head;
  const hg=gridGeo(150,130),cols=new Float32Array(151*131*3);
  gridSet(hg,(u,v,o,i,j)=>{const s=u*2-1,phi=PI*Math.sign(s)*Math.pow(Math.abs(s),1.55),y=-Math.cos(v*PI)*H*.9999;const x=Math.sin(phi)*rx(y);const cz=Math.cos(phi);o[0]=x;o[1]=y;o[2]=cz*rz(y)+(cz>0?bumps(x,y)*smooth(0,.35,cz):0);
    const ax=Math.abs(x),front=smooth(0,.3,cz);let r=1,g=1,b=1;const bl=S0.blush*front*gauss(ax-.45,.17)*gauss(y+.22,.15);
    if(!ghost){r*=lerp(1,1.12,bl);g*=lerp(1,.50,bl);b*=lerp(1,.46,bl);const nr=.12*front*gauss(x,.12)*gauss(y-nB,.09);g*=1-nr;b*=1-nr;}
    const sock=(ghost?.86:.07+.16*S0.age)*front*gauss(ax-ex,ghost?.21:.20)*gauss(y-eY-.02,ghost?.19:.17);r*=1-sock;g*=1-sock*(ghost?.96:1.05);b*=1-sock*.88;
    const k=(j*151+i)*3;cols[k]=r;cols[k+1]=g;cols[k+2]=b;},true);
  hg.setAttribute('color',new THREE.BufferAttribute(cols,3));
  const hM=mat({color:skinC,map:sTex,roughness:.56,vertexColors:true,rim:.5,rimColor:rimC});
  head.add(new THREE.Mesh(hg,hM));
  // ears
  if(f.ears)for(const s of[-1,1]){const e=ball(.17,skinM,.42,1,.72);at(e,s*(rx(eY-.1)+.02),eY-.12,-.02,0,s*.35,s*-.08);head.add(e);const e2=ball(.10,lidM,.4,1,.7);at(e2,s*(rx(eY-.1)+.07),eY-.11,.03,0,s*.35,0);head.add(e2);}
  // nostrils
  const dark=new THREE.MeshBasicMaterial({color:'#140505'});
  for(const s of[-1,1]){const n=ball(.026,dark,1.25,.62,.6);at(n,s*.062*no.w,nB-.062,surf(s*.062*no.w,nB-.05)-.006,.5,0,s*.35);head.add(n);}
  // freckles, mole, bindi, tilak
  const dot=(x,y,r,m,fl=.35)=>{const b=ball(r,m,1,1,fl,14);const z=surf(x,y);b.position.set(x,y,z);b.lookAt(b.position.clone().add(V((surf(x-.02,y)-surf(x+.02,y))/.04,(surf(x,y-.02)-surf(x,y+.02))/.04,1)));head.add(b);return b;};
  if(S0.freckles){const m=mat({color:skinC.clone().multiplyScalar(.42)});for(const s of[-1,1])for(let i=0;i<S0.freckles;i++)dot(s*(.38+R()*.17),-.13-R()*.14,.008+R()*.007,m);}
  if(S0.mole)dot(.23,mY+.13,.018,dark);
  if(S0.bindi)dot(0,eY+.27,(S0.bindi.size||.05),mat({color:S0.bindi.color||'#b3121f',roughness:.4}),.4);
  if(S0.tilak){const m=mat({color:S0.tilak});head.add(tube(spline([0,.1,.2,.3].map(d=>V(0,eY+.2+d,surf(0,eY+.2+d)+.004)),12),v=>.026*(1-v*.5),m,8));}
  if(S0.age>.55){const m=mat({color:skinC.clone().multiplyScalar(.62)});const line=(pts,r)=>head.add(tube(spline(pts.map(p=>V(p[0],p[1],surf(p[0],p[1])-.002)),18),v=>r*Math.sin(PI*clamp(v,.02,.98)),m,6));
    for(let k=0;k<3;k++)line([-1,-.5,0,.5,1].map(q=>[q*(.30-k*.03),eY+.40+k*.085+.02*Math.cos(q*3)]),.009);
    for(const s of[-1,1]){line([[s*.17,nB+.03],[s*.27,-.38],[s*.33,-.56]],.013);line([[s*(ex-.17),eY-.23],[s*ex,eY-.275],[s*(ex+.17),eY-.23]],.010);for(let k=0;k<2;k++)line([[s*(ex+.24),eY+.02-k*.06],[s*(ex+.33),eY+.03-k*.1]],.007);}}
  if(S0.veins){const m=mat({color:'#2a1030'});for(let i=0;i<11;i++){const s=i%2?1:-1;let x=s*(ex+(R()-.5)*.25),y=eY+(i<6?-.22:.24);const p=[];for(let k=0;k<5;k++){p.push(V(x,y,surf(x,y)+.002));x+=(R()-.5)*.10;y+=(i<6?-1:1)*(.05+R()*.05);}head.add(tube(spline(p,14),v=>.012*(1-v)+.002,m,5));}}
  /* ---- eyes ---- */
  const er=.215*ey.size;C.eyes=[];
  const irisT=canvasTex('iris'+ey.iris+ghost,256,256,(x,w,h)=>{const g=x.createRadialGradient(128,128,10,128,128,126);if(ghost){x.fillStyle='#000';x.fillRect(0,0,w,h);}
    g.addColorStop(0,shade(ey.iris,1.0).getStyle());g.addColorStop(.55,shade(ey.iris,1.3).getStyle());g.addColorStop(.82,shade(ey.iris,.9).getStyle());g.addColorStop(.92,shade(ey.iris,.12).getStyle());x.fillStyle=g;x.fillRect(0,0,w,h);
    x.globalAlpha=.35;for(let i=0;i<70;i++){const a=i/70*6.28;x.strokeStyle=i%2?'#ffcf90':'#1a0800';x.lineWidth=2;x.beginPath();x.moveTo(128+Math.cos(a)*48,128+Math.sin(a)*48);x.lineTo(128+Math.cos(a)*100,128+Math.sin(a)*100);x.stroke();}x.globalAlpha=1;x.fillStyle='#050202';x.beginPath();x.arc(128,128,ghost?20:50,0,7);x.fill();});
  const scl=ghost?new THREE.MeshStandardMaterial({color:'#050507',roughness:.25}):new THREE.MeshStandardMaterial({color:ey.sclera,roughness:.28,emissive:ey.sclera,emissiveIntensity:.10});
  const lashM=mat({color:ghost?'#120914':'#1b0d0a',rim:0,roughness:.8});
  for(const s of[-1,1]){const g=new THREE.Group();g.position.set(s*ex,eY,surf(s*ex,eY)-er*.36);g.scale.set(1.24,1,.80);g.rotation.y=s*.20;
    g.add(new THREE.Mesh(new THREE.SphereGeometry(er,40,30),scl));
    const gz=new THREE.Group();g.add(gz);const ir=ghost?.23:.45;const cg=new THREE.SphereGeometry(er*1.012,40,10,0,PI*2,0,ir);cg.rotateX(PI/2);{const p=cg.attributes.position,u=cg.attributes.uv,m=er*1.012*Math.sin(ir);for(let i=0;i<p.count;i++)u.setXY(i,.5+p.getX(i)/m*.5,.5+p.getY(i)/m*.5);}
    gz.add(new THREE.Mesh(cg,ghost?new THREE.MeshBasicMaterial({map:irisT,toneMapped:false}):new THREE.MeshStandardMaterial({map:irisT,roughness:.2,emissiveMap:irisT,emissive:'#fff',emissiveIntensity:.18})));
    if(ghost){const gs=new THREE.Sprite(new THREE.SpriteMaterial({map:canvasTex('eg'+ey.iris,64,64,x=>{const q=x.createRadialGradient(32,32,0,32,32,32);const c=shade(ey.iris,1.5).getStyle().match(/\d+/g).join(',');q.addColorStop(0,`rgba(${c},.8)`);q.addColorStop(1,`rgba(${c},0)`);x.fillStyle=q;x.fillRect(0,0,64,64);}),blending:THREE.AdditiveBlending,depthWrite:false,transparent:true,opacity:.75}));gs.scale.set(.30,.30,1);gs.position.z=er*1.2;gz.add(gs);}
    const hl=ball(er*.105,glow('#ffffff',1.15));hl.position.set(-.065,.075,er*.985).setLength(er*1.03);if(!ghost)g.add(hl);
    const half=(R0)=>{const q=new THREE.SphereGeometry(R0,40,20,0,PI*2,0,PI/2);return q;};
    const up=new THREE.Group(),lo=new THREE.Group();up.add(new THREE.Mesh(half(er*1.075),lidM));const lg=new THREE.Mesh(half(er*1.06),lidM);lg.rotation.x=PI;lo.add(lg);
    const rimT=(rad,y,m,flip)=>{const pts=[];for(let i=0;i<=30;i++){const a=PI*(i/30);pts.push(V(Math.cos(a)*er*1.075,y,Math.sin(a)*er*1.075));}return tube(pts,v=>rad*(.35+.65*Math.pow(Math.sin(PI*v),.6)),m,7);};
    if(ey.lash!==false)up.add(rimT(.020,0,lashM));else up.add(rimT(.012,0,lashM));lo.add(rimT(.010,0,ghost?lashM:lidM));
    if(ey.lash&&S0.gender==='f'){for(let k=0;k<3;k++){const a=.18+k*.17,b=er*1.09;const p0=V(s*Math.cos(a)*b,0,Math.sin(a)*b),p1=V(s*Math.cos(a)*b*1.30,.035+.02*k,Math.sin(a)*b*1.22);up.add(tube(spline([p0,p0.clone().lerp(p1,.5).add(V(0,-.008,0)),p1],6),v=>.010*(1-v)+.001,lashM,5));}}
    g.add(up,lo);head.add(g);C.eyes.push({g,gz,up,lo,s});
    if(S0.stitched){up.rotation.x=.02;const m=mat({color:'#4a0f14'});for(let k=-3;k<=3;k++){const x=k*.05;g.add(tube(spline([V(x,.06,er*1.10*Math.sqrt(1-(x/er)**2*.8)),V(x,0,er*1.16*Math.sqrt(1-(x/er)**2*.8)),V(x+.01,-.06,er*1.10*Math.sqrt(1-(x/er)**2*.8))],6),.009,m,5));}}
  }
  /* ---- brows ---- */
  const bM=mat({color:S0.brows.color==='#20110d'&&S0.age>.75?'#8d8a88':S0.brows.color,roughness:.9,rim:.1});C.brows=[-1,1].map(s=>{const g=gridGeo(8,18);const m=new THREE.Mesh(g,bM);head.add(m);m.frustumCulled=false;return{g,s};});
  /* ---- mouth ---- */
  const lipC=S0.lips.color?new THREE.Color(S0.lips.color):skinC.clone().multiply(new THREE.Color(ghost?'#5a3050':S0.gender==='m'?'#e39a88':'#ee7a72'));
  if(!S0.lips.color&&S0.age<.35)lipC.lerp(skinC,.35);const lipM=mat({color:lipC,roughness:.38,rim:.35,rimColor:'#ffd0c0'});
  const inM=new THREE.MeshBasicMaterial({color:'#1a0406'}),teM=mat({color:ghost?'#d8cfa8':'#f4ecdc',roughness:.35,rim:0,emissive:'#554f45',emissiveIntensity:.5}),toM=mat({color:'#a8393f',roughness:.45});
  const M={up:gridGeo(40,8),lo:gridGeo(40,8),inn:gridGeo(40,6),te:gridGeo(40,3),te2:gridGeo(40,3),to:gridGeo(24,4)};C.M=M;
  for(const[k,m]of[['up',lipM],['lo',lipM],['inn',inM],['te',teM],['te2',teM],['to',toM]]){m.side=THREE.DoubleSide;const q=new THREE.Mesh(M[k],m);q.frustumCulled=false;if(k==='inn'||k[0]==='t')q.castShadow=false;head.add(q);C['m_'+k]=q;}
  const fg=[];if(S0.fangs)for(const s of[-1,1]){const c=new THREE.Mesh(new THREE.ConeGeometry(.034,.19,12),teM);c.rotation.x=PI;head.add(c);fg.push([c,s]);}
  const mouth=(open,smile,wd,puck)=>{const W=.235*wd*(ghost&&S0.wide?1.35:1),op=Math.max(0,open)*.34,full=S0.lips.full;
    const sh=q=>Math.pow(Math.max(0,1-q*q),.62);const base=q=>mY+smile*.10*Math.pow(Math.abs(q),1.8)-smile*.02+(open<0?0:0);
    const yu=q=>base(q)+op*.36*sh(q)+.004,yl=q=>base(q)-op*.64*sh(q)-.004;const zz=(x,y)=>surf(x,clamp(y,-.93*H,1))+puck*.05*gauss(x,.2);
    const tu=q=>full*.062*Math.pow(Math.max(0,1-Math.pow(Math.abs(q),2.6)),.75)*(1-.20*gauss(q,.10)+.14*gauss(Math.abs(q)-.25,.14))+.006,tl=q=>full*.078*Math.pow(Math.max(0,1-Math.pow(Math.abs(q),2.2)),.8)+.006;
    const lip=(g,y0,th,d)=>gridSet(g,(u,v,o)=>{const q=(u*2-1)*d,x=q*W,t=th(q),y=y0(q)+d*t*v*1.02;o[0]=x;o[1]=y;o[2]=zz(x,y)-.016+(.052+.02*puck)*Math.pow(Math.sin(PI*clamp(v*.93+.07)),.7)*(.35+.65*sh(q));});
    lip(M.up,yu,tu,1);lip(M.lo,yl,tl,-1);
    gridSet(M.inn,(u,v,o)=>{const q=u*2-1,x=q*W;const y=lerp(yl(q),yu(q),v);o[0]=x;o[1]=y;o[2]=zz(x,y)+.004;});
    const th=Math.min(op*.42,.075),jag=S0.jagged?1:0;const tw=ghost?.93:.80;
    const tooth=(g,top)=>gridSet(g,(u,v,o,i)=>{const q=(u*2-1)*tw*(top?1:-1),x=q*W;let h=th*(ghost?1.25:1)*Math.pow(sh(q),.6);if(jag)h*=(i%4<2?1.5:.35);else h*=.975+.025*Math.cos(i*PI*.5);const y=top?yu(q)-h*v+.004:yl(q)+h*.8*v-.004;o[0]=x;o[1]=y;o[2]=zz(x,y)+.013;});
    tooth(M.te,true);tooth(M.te2,false);C.m_te2.visible=ghost&&op>.02;C.m_te.visible=op>.012;
    gridSet(M.to,(u,v,o)=>{const q=(u*2-1)*.62,x=q*W;const y=yl(q)+op*.34*v*Math.sqrt(1-q*q*.9);o[0]=x;o[1]=y;o[2]=zz(x,y)+.009+.012*Math.sin(PI*v);});C.m_to.visible=op>.05;
    for(const[c,s]of fg){const x=s*W*.55;c.position.set(x,yu(.55)-.085,zz(x,yu(.55)-.05)+.045);}
  };
  /* ---- moustache / beard ---- */
  const hairHex=S0.hair.color,hairM=mat({color:hairHex,map:canvasTex('hr',512,256,(x,w,h,r)=>{x.fillStyle='#bbb';x.fillRect(0,0,w,h);for(let i=0;i<900;i++){x.strokeStyle=r()>.5?`rgba(255,255,255,${r()*.5})`:`rgba(0,0,0,${r()*.6})`;x.lineWidth=.6+r()*2;const p=r()*w;x.beginPath();x.moveTo(p,0);x.bezierCurveTo(p+6,h*.3,p-6,h*.6,p+(r()-.5)*10,h);x.stroke();}}),roughness:.5,rim:.55,rimColor:'#8fa3d8'});C.hairM=hairM;
  if(S0.moustache){const big=S0.moustache==='bada'?1:.55;for(const s of[-1,1])for(let k=0;k<7;k++){const a=k/6;const p=[V(s*.02,mY+.125+a*.03,0),V(s*(.13+.03*big),mY+.115+a*.035,0),V(s*(.23+.10*big),mY+.07+a*.03+(big>.9?.05:0),0),V(s*(.27+.16*big),mY+.05+a*.02+(big>.9?.15:-.04),0)];p.forEach(q=>q.z=surf(q.x,q.y)+.035);head.add(tube(spline(p,14),v=>.030*Math.sin(PI*clamp(v*.86+.1))+.003,hairM,6));}}
  if(S0.beard){const L=S0.beard==='lambi'?.75:S0.beard==='chhoti'?.18:.06;const n=L>.1?64:0;for(let i=0;i<n;i++){const a=(i/(n-1)*2-1),ph=a*1.45;for(let row=0;row<2;row++){const y0=lerp(-.40,-.80,Math.pow(Math.cos(ph),.7))-row*.07;const x0=Math.sin(ph)*rx(y0)*.99;const z0=surf(x0,y0);const p0=V(x0*1.02,y0,z0+.022),p1=V(x0*1.05,y0-L*.5,z0+.07),p2=V(x0*.62,y0-L*(.75+.3*Math.cos(ph))-R()*.05,z0*.8+.03);head.add(tube(spline([p0,p1,p2],8),v=>.036*(1-v*.8),hairM,5));}}}
  /* ---- hair ---- */
  const hs=S0.hair.style,hd0=S0.head&&S0.head.type==='pallu';const hline=ph=>{const a=Math.abs(ph);return a<.95?lerp(S0.hair.line,.40,Math.pow(a/.95,2)):a<1.5?lerp(.40,-.22,smooth(.95,1.5,a)):lerp(-.22,-.62,smooth(1.5,2.4,a));};
  if(hs!=='ganja'){const g=gridGeo(110,40);gridSet(g,(u,v,o)=>{const ph=(u*2-1)*PI,y0=hline(ph),y=lerp(y0,1.0,1-Math.pow(1-v,1.7))*H*.9999;const th=(hd0?.045:.075)*Math.pow(smooth(0,.16,v),.6)-.02;const groove=S0.hair.part?.045*gauss(ph,.09)*smooth(0,.1,v)*(Math.abs(ph)<PI/2?1:0):0;const k=th-groove+.012*Math.sin(ph*34+v*4)*smooth(.02,.2,v)*(1-v);const r=rx(y),z=rz(y);const n=V(Math.sin(ph)/Math.max(r,.05),y/(H*H)*1.1,Math.cos(ph)/Math.max(z,.05)).normalize();o[0]=Math.sin(ph)*r+n.x*k;o[1]=y+n.y*k;o[2]=Math.cos(ph)*z+n.z*k+(Math.cos(ph)>0?bumps(Math.sin(ph)*r,y)*.5:0);},true);{const uv=g.attributes.uv;for(let i=0;i<uv.count;i++)uv.setX(i,uv.getX(i)*3);}head.add(new THREE.Mesh(g,hairM));
    if(S0.sindoor)head.add(tube(spline([0,.1,.2,.3].map(d=>{const y=S0.hair.line*H+d;return V(0,y+.02,surf(0,y)+.03);}),10),.022,mat({color:'#c4121c'}),6));}
  C.swing=[];const swingG=(x,y,z)=>{const g=new THREE.Group();g.position.set(x,y,z);head.add(g);C.swing.push(g);return g;};
  const ribbon=(g,y,c)=>{const m=mat({color:c||'#c4121c'});for(const s of[-1,1]){const b=ball(.13,m,1.1,.62,.42);at(b,s*.13,y,.05,0,0,s*.45);g.add(b);const t=tube(spline([V(0,y,.05),V(s*.08,y-.14,.08),V(s*.13,y-.30,.05)],8),v=>.035+.02*v,m,7,{flat:.35});g.add(t);}g.add(at(ball(.06,m),0,y,.08));};
  const braid=(g,n,len,r0)=>{for(let i=0;i<n;i++){const v=i/(n-1);for(const s of[-1,1]){const b=ball(r0*(1-v*.45),hairM,.92,1.2,.95,14);at(b,s*r0*.42*(1-v*.4)*(i%2?1:.8),-v*len-(s>0?len/n*.5:0),0,0,0,s*.45);g.add(b);}}return -len;};
  const strands=(n,y1,spread,front,msy)=>{for(let i=0;i<n;i++){const u=i/(n-1),ph=front?((i%2?1:-1)*(front+R()*.55)):lerp(1.15,2*PI-1.15,u);const y0=.45+R()*.35;const r=rx(y0*H)+.05,z=rz(y0*H)+.05;const p0=V(Math.sin(ph)*r,y0*H,Math.cos(ph)*z),r2=1.02+R()*spread;const end=y1-R()*msy;const p1=V(Math.sin(ph)*r2*.93,-.15,Math.cos(ph)*(r2*.95)),p2=V(Math.sin(ph)*r2*1.0+(R()-.5)*.1,lerp(-.15,end,.55),Math.cos(ph)*r2+(R()-.5)*.1),p3=V(Math.sin(ph)*r2*.98+(R()-.5)*.25,end,Math.cos(ph)*r2+(R()-.5)*.2);head.add(tube(spline([p0,p1,p2,p3],16),v=>(front?.017:.060)*(1-v*.75)+.004,hairM,6));}};
  if(hs==='do_choti'||hs==='do_pony')for(const s of[-1,1]){const lowB=hs==='do_choti';const g=swingG(s*(lowB?.80:.74),lowB?-.12:.42,-.10);if(lowB){const e=braid(g,7,1.25,.15);ribbon(g,e-.05,S0.hair.ribbon);const t=ball(.10,hairM,.8,1.5,.8);t.position.y=e-.24;g.add(t);}else{for(let i=0;i<16;i++){const a=i/16*6.28;g.add(tube(spline([V(0,0,0),V(s*.24+Math.cos(a)*.10,.05+Math.sin(a)*.08,Math.sin(a)*.12),V(s*.34+Math.cos(a)*.16,-.34,Math.sin(a)*.17),V(s*.24+Math.cos(a)*.05,-.80-R()*.12,Math.sin(a)*.06)],12),v=>.075*Math.sin(PI*clamp(v*.86+.12))+.004,hairM,6));}ribbon(g,.03,S0.hair.ribbon);}}
  if(hs==='choti'){const g=swingG(.42,-.55,.30);g.rotation.z=.05;const e=braid(g,9,1.9,.16);ribbon(g,e-.04,S0.hair.ribbon);if(S0.hair.gajra)for(let i=0;i<14;i++){const b=ball(.05,mat({color:'#fff6df'}));at(b,Math.sin(i*2.4)*.15,-.1-i*.05,.12+Math.cos(i*2.4)*.05);g.add(b);}}
  if(hs==='jooda'){const b=new THREE.Group();at(b,0,.32,-1.02);for(let i=0;i<9;i++){const a=i/9*6.28;const t=new THREE.Mesh(new THREE.TorusGeometry(.17,.10,10,26),hairM);at(t,Math.cos(a)*.05,Math.sin(a)*.05,-i*.012,.2*Math.sin(a),.2*Math.cos(a),a);b.add(t);}if(S0.hair.gajra)for(let i=0;i<20;i++){const a=i/20*6.28;const q=ball(.055,mat({color:'#fff6df'}));at(q,Math.cos(a)*.30,Math.sin(a)*.30,.06);b.add(q);}head.add(b);}
  if(hs==='khula'&&S0.head?.type!=='pallu')strands(46,-1.5,.10,0,.5);
  if(hs==='bikhra'){strands(70,-2.2,.18,0,1.0);strands(20,-1.5,.12,.62,.8);}
  if(hs==='bob'){strands(54,-.72,.03,0,.05);}
  if(S0.hair.fringe){for(let i=0;i<22;i++){const u=i/21*2-1;const p0=V(u*.42,.86*H,0),p2=V(u*.60,eY+.36-.10*u*u+R()*.03,0);const m=V(u*.60,.62*H,0);[p0,m,p2].forEach((p,k)=>p.z=surf(p.x,p.y)+[.05,.10,.05][k]);head.add(tube(spline([p0,m,p2],10),v=>.050*Math.sin(PI*clamp(v*.8+.18))+.004,hairM,6));}}
  if(S0.hair.phool){for(let i=0;i<6;i++){const a=i/6*6.28;const p=ball(.055,mat({color:S0.hair.phool}));at(p,-.62+Math.cos(a)*.07,.50+Math.sin(a)*.07,.62);head.add(p);}head.add(at(ball(.04,mat({color:'#e8b04a'})),-.62,.50,.67));}
  /* ---- headgear ---- */
  const hd=S0.head;
  if(hd&&hd.type==='pagdi'){const m=mat({map:fabric(hd.motif||'leheriya',hd.base,hd.accent,[5,.8]),roughness:.8});for(let i=0;i<7;i++){const a=i%2?.30:-.30;const t=new THREE.Mesh(new THREE.TorusGeometry(.80-.05*Math.abs(i-2),.185,14,50),m);t.scale.set(1.02,1.10,1);at(t,0,.56+i*.075,-.02,PI/2+.10,a*.55*(1-i*.1),0);head.add(t);}head.add(at(ball(.66,m,1,.62,1),0,.92,-.04));const tail=tube(spline([V(.5,.5,-.7),V(.72,-.1,-.75),V(.70,-.9,-.62),V(.62,-1.5,-.5)],16),v=>.15+.05*v,m,8,{flat:.3});head.add(tail);}
  if(hd&&hd.type==='topi'){const m=mat({color:hd.base||'#f3eee2',roughness:.85});const g=new THREE.Group();const c=new THREE.Mesh(new THREE.CylinderGeometry(.60,.80,.42,40,1),m);c.scale.z=1.12;g.add(c);at(g,0,.80,-.03,-.10,0,0);head.add(g);}
  const jw=S0.jewel,gM=gold();
  if(jw.nath){const r=jw.nath==='badi'?.115:.028;if(jw.nath==='badi'){const t=new THREE.Mesh(new THREE.TorusGeometry(r,.010,10,34),gM);at(t,.155*no.w,nB-.09,surf(.12*no.w,nB)+.025,0,.35,0);head.add(t);head.add(at(ball(.024,mat({color:'#b3121f',roughness:.2})),.155*no.w,nB-.205,surf(.12,nB)+.03));}else dot(.125*no.w,nB+.0,r,gM,.8);}
  if(jw.jhumka)for(const s of[-1,1]){const g=swingG(s*(rx(eY-.3)+.06),eY-.30,.04);g.add(at(ball(.045,gM),0,0,0));g.add(at(new THREE.Mesh(new THREE.ConeGeometry(.095,.13,18,1,true),gM),0,-.11,0));for(let i=0;i<8;i++)g.add(at(ball(.018,gM),Math.cos(i*.785)*.09,-.19,Math.sin(i*.785)*.09));}
  if(jw.tikka){const ty=.52*H;head.add(tube(spline([.86,.74,.62,.52].map(y=>V(0,y*H,surf(0,y*H)+.075-.07*(1-y))),10),.012,gM,6));dot(0,ty-.03,.062,gM,.4);dot(0,ty-.03,.034,mat({color:'#b3121f',roughness:.2}),1);}
  if(S0.glasses){const m=mat({color:'#2b1a12',roughness:.35});for(const s of[-1,1]){const t=new THREE.Mesh(new THREE.TorusGeometry(.262,.017,10,44),m);at(t,s*ex*1.04,eY-.01,surf(s*ex,eY)+.20,0,s*.12,0);head.add(t);head.add(tube([V(s*(ex*1.04+.255),eY,surf(s*ex,eY)+.17),V(s*(rx(eY)+.04),eY,.05)],.013,m,6));}head.add(tube(spline([V(-.075,eY+.04,surf(0,eY)+.17),V(0,eY+.075,surf(0,eY)+.20),V(.075,eY+.04,surf(0,eY)+.17)],8),.015,m,6));}
  /* ---- tear ---- */
  const tM=new THREE.MeshStandardMaterial({color:'#e8f4ff',roughness:.05,emissive:'#8fb4d8',emissiveIntensity:.35,transparent:true,opacity:.85});const tg=gridGeo(8,16),tm=new THREE.Mesh(tg,tM),td=ball(.030,tM,1,1.35,.8);tm.frustumCulled=false;head.add(tm,td);
  const tear=k=>{tm.visible=td.visible=k>.01;if(k<=.01)return;const x0=ex+.05,yy=eY-.17,p=[];for(let i=0;i<=16;i++){const y=yy-i/16*k*.52,x=x0+.05*Math.sin(i/16*k*2);p.push(V(x,y,surf(x,y)+.004));}tubeSet(tg,p,v=>.008+.004*v);td.position.copy(p[16]).add(V(0,-.01,.012));};

  /* ============ BODY ============ */
  const baby=S0.age<.12?.62:S0.age<.25?.80:1;const L=4.15*baby*(S0.tall||1);C.neckY=L-.05;C.headY=L+.86;           // head centre height
  const body=new THREE.Group();C.body=body;const D=S0.dress;const nar=(S0.build||1)*(baby<1?.86:1);
  const dM=mat({map:fabric(D.motif,D.base,D.accent,[7,5*baby]),roughness:.86,side:THREE.DoubleSide,rim:.3});C.dM=dM;
  const flare=D.type==='kurta'||D.type==='sherwani'?1.02:D.type==='frock'?1.38:1.22;
  const br=curve([[0,1.02*flare],[.30,.93*flare],[.52,.80],[.70,.79],[.84,.76],[.93,.50],[1,.27]]);
  const bg=gridGeo(96,60),pl=D.type==='kurta'?11:17;gridSet(bg,(u,v,o)=>{const a=(u*2-1)*PI,y=v*L*.985;const p=1+.045*Math.sin(a*pl)*smooth(.62,.15,v)+.012*Math.sin(a*pl*1.7+1)*smooth(.8,.3,v);const r=br(v)*nar*p;o[0]=Math.sin(a)*r;o[1]=y;o[2]=Math.cos(a)*r*.76;},true);
  body.add(new THREE.Mesh(bg,dM));
  const borderM=mat({map:fabric('patti',D.border,shade(D.border,.72).getStyle(),[40,1]),roughness:.5,metalness:.15,rim:.4,rimColor:'#ffe0a0'});
  for(const[v,r]of[[.035,.035],[.085,.018]]){const p=[];for(let i=0;i<=96;i++){const a=i/96*PI*2,q=1+.045*Math.sin(a*pl);const k=br(v)*nar*q*1.012;p.push(V(Math.sin(a)*k,v*L,Math.cos(a)*k*.76));}body.add(tube(p,r*1.4,borderM,8));}
  if(D.type==='kurta'||D.type==='sherwani'){for(let i=0;i<6;i++){const v=.90-i*.062;body.add(at(ball(.034,gM),0,v*L,br(v)*nar*.76+.02));}}
  if(D.type==='saree'){ // diagonal pallu across the chest
    const sg=gridGeo(16,40);gridSet(sg,(u,v,o)=>{const a=lerp(-.95,1.25,v),t=lerp(.50,.90,v)+(u-.5)*lerp(.26,.17,v);const r=br(t)*nar*1.05+.02+.012*Math.sin(u*PI*6);o[0]=Math.sin(-a)*r*-1*-1;o[1]=t*L;o[2]=Math.cos(a)*r*.80+.02;});const m=new THREE.Mesh(sg,mat({map:fabric(D.motif,D.base,D.accent,[1.2,4]),side:THREE.DoubleSide,roughness:.85}));body.add(m);
    for(const u of[0,1]){const p=[];for(let i=0;i<=30;i++){const o=[],v=i/30,a=lerp(-.95,1.25,v),t=lerp(.50,.90,v)+(u-.5)*lerp(.26,.17,v),r=br(t)*nar*1.05+.035;p.push(V(-Math.sin(a)*r,t*L,Math.cos(a)*r*.80+.03));}body.add(tube(p,.032,borderM,7));}}
  // neck
  body.add(at(cyl(.255,.33,.62,skinM,28),0,L-.02,-.05));
  if(jw.haar)for(let i=-7;i<=7;i++){const a=i*.17;body.add(at(ball(i===0?.075:.045,i===0?mat({color:'#b3121f',roughness:.2}):gM),Math.sin(a)*.50,L-.28-.20*Math.cos(a),Math.cos(a)*.52));}
  // wrapped dupatta rolls round the neck
  const wr=S0.wrap;if(wr){const m=mat({map:fabric(wr.motif||'plain',wr.base,wr.accent||wr.base,[8,1]),roughness:.9,rim:.4});const n=wr.rolls||4;for(let k=0;k<n;k++){const p=[];const R0=.50+k*.115,ph=R()*6;for(let i=0;i<=72;i++){const a=i/72*PI*2;const w=1+.05*Math.sin(a*2+ph)+.03*Math.sin(a*3+k);p.push(V(Math.sin(a)*R0*w*nar,L+.10-k*.185+.06*Math.sin(a+ph)-.10*Math.cos(a)*(.4+k*.12),Math.cos(a)*R0*w*.90));}const q=tube(p,v=>.135+.012*Math.sin(v*44+k*3)+.010*Math.sin(v*71),m,16);body.add(q);}
    if(wr.border)0;}
  // buttons handled above. pallu hood
  if(hd&&(hd.type==='pallu')){const m=mat({map:fabric(hd.motif||D.motif,hd.base,hd.accent,[9,6]),roughness:.88,side:THREE.DoubleSide,rim:.35});const HY=C.headY;
    const len=hd.len||2.6;const rad=curve([[-len,1.24*nar],[-2,1.18*nar],[-1.35,1.08*nar],[-.8,.98],[-.3,1.02],[.2,1.03],[.6,.93],[.85,.77],[1.0,.55],[1.10,.29],[1.135,.0]]);
    const opn=curve([[-len,.95],[-2,.80],[-1.2,.78],[-.6,.98],[0,1.12],[.38,1.02],[.60,.62],[.70,.02],[1.2,0]]);
    const NU=90,NV=110,Y0=.74;const yOf=v=>v<.45?lerp(-len,.2,v/.45):v<.80?lerp(.2,Y0,1-Math.pow(1-(v-.45)/.35,2)):lerp(Y0,1.133,1-Math.pow(1-(v-.80)/.20,1.6));const g=gridGeo(NU,NV);const pt=(u,v)=>{const y=yOf(v);const op=y>.34?1.03*Math.sqrt(clamp((Y0-y)/.40)):Math.max(0,opn(y));const a=lerp(op,2*PI-op,u);const fold=smooth(-.3,-1.6,y);const e=Math.pow(Math.abs(u*2-1),10);const r=rad(y)*(1+.055*Math.sin(a*13+y*1.2)*fold+.015*Math.sin(a*7+y*3))+.045*e;return V(Math.sin(a)*r*.98,y>0?y*(H*.985+.02):y,Math.cos(a)*r*.98-.06);};
    const rest=[];for(let j=0;j<=NV;j++)for(let i=0;i<=NU;i++)rest.push(pt(i/NU,j/NV));
    const hm=new THREE.Mesh(g,m);hm.frustumCulled=false;C.root.add(hm);const bGeo=[gridGeo(8,60),gridGeo(8,60)];const hb=mat({map:fabric('patti',hd.border||D.border,shade(hd.border||D.border,.7).getStyle(),[1,30]),roughness:.45,metalness:.2,rim:.4,rimColor:'#ffe0a0'});bGeo.forEach(q=>{const b=new THREE.Mesh(q,hb);b.frustumCulled=false;C.root.add(b);});
    const tmp=V(),A=V();C.hoodUpdate=()=>{const hmx=head.matrix;const conv=(p,out)=>{const w=smooth(-1.25,-.45,p.y);tmp.copy(p).applyMatrix4(hmx);tmp.add(neckP.position);A.copy(p).add(V(0,HY,0)).applyMatrix4(body.matrix);return out.lerpVectors(A,tmp,w);};
      const O=V();gridSet(g,(u,v,o,i,j)=>{conv(rest[j*(NU+1)+i],O);o[0]=O.x;o[1]=O.y;o[2]=O.z;});{const n=g.attributes.normal;for(let j=0;j<=NV;j++){if(yOf(j/NV)<Y0)continue;const a=j*(NU+1),b=a+NU,x=n.getX(a)+n.getX(b),y=n.getY(a)+n.getY(b),z=n.getZ(a)+n.getZ(b),l=Math.hypot(x,y,z)||1;n.setXYZ(a,x/l,y/l,z/l);n.setXYZ(b,x/l,y/l,z/l);}}
      bGeo.forEach((q,s)=>{const p=[];const jt=88;for(let k=0;k<=60;k++){p.push(conv(rest[Math.round(k/60*jt)*(NU+1)+(s?NU:0)],V()));}tubeSet(q,p,.036);});};}
  /* ---- arms + hands ---- */
  const slM=D.sleeve?mat({map:fabric(D.motif,D.sleeve,D.accent,[2,3]),roughness:.85}):mat({map:fabric(D.motif,D.base,D.accent,[2,3]),roughness:.85});
  C.arms=[-1,1].map(s=>{const sh=V(s*.70*nar,L*.845,.02);const a={s,sh,geo:gridGeo(16,24),skin:gridGeo(14,8)};const m1=new THREE.Mesh(a.geo,slM),m2=new THREE.Mesh(a.skin,skinM);m1.frustumCulled=m2.frustumCulled=false;body.add(m1,m2);a.hand=makeHand(S0,skinM,s,jw,gM);body.add(a.hand.g);const cg=gridGeo(8,30);a.cuff=new THREE.Mesh(cg,borderM);a.cuff.frustumCulled=false;body.add(a.cuff);return a;});
  const arm=(a,target,curl,roll,el=.5)=>{const U=.98*baby**.5*1.05,F=.98*baby**.5*1.05;const d=target.clone().sub(a.sh);let len=d.length();const mx=(U+F)*.985;if(len>mx){d.multiplyScalar(mx/len);len=mx;}const wrist=a.sh.clone().add(d);const dir=d.clone().normalize();const h=Math.sqrt(Math.max(0,U*U-(len/2)**2));let side=V(a.s*el,-1,-.55).normalize();side.addScaledVector(dir,-side.dot(dir)).normalize();const elb=a.sh.clone().addScaledVector(dir,len/2).addScaledVector(side,h);
    const top=a.sh.clone().add(V(-a.s*.22,.10,0));const pts=spline([top,a.sh.clone().lerp(elb,.5),elb,elb.clone().lerp(wrist,.66)],24);tubeSet(a.geo,pts,v=>lerp(.05,1,smooth(0,.20,v))*lerp(.265,.215,v)*(nar**.5)*(baby<1?.82:1)+(v>.95?.02:0));
    const p2=spline([elb.clone().lerp(wrist,.52),elb.clone().lerp(wrist,.8),wrist],8);tubeSet(a.skin,p2,v=>lerp(.135,.105,v));
    const fd=wrist.clone().sub(elb).normalize();const c=elb.clone().lerp(wrist,.66),bx=V(0,0,1).cross(fd).normalize(),by=fd.clone().cross(bx);const r=.235*(nar**.5)*(baby<1?.82:1);const cp=[];for(let i=0;i<=30;i++){const t=i/30*PI*2;cp.push(c.clone().addScaledVector(bx,Math.cos(t)*r).addScaledVector(by,Math.sin(t)*r));}tubeSet(a.cuff.geometry,cp,.030);
    a.hand.g.position.copy(wrist);const q=new THREE.Quaternion().setFromUnitVectors(V(0,1,0),fd);a.hand.g.quaternion.copy(q).multiply(new THREE.Quaternion().setFromAxisAngle(V(0,1,0),roll));a.hand.curl(curl);};
  C.root.add(body,neckP);neckP.add(head);neckP.position.set(0,C.headY,0);C.root.scale.setScalar(S0.scale);
  C.root.traverse(o=>{if(o.isMesh){o.castShadow=o.castShadow!==false&&!o.material.isMeshBasicMaterial;o.receiveShadow=true;}});C.m_inn.castShadow=C.m_te.castShadow=C.m_to.castShadow=false;
  /* ---- poses: hand targets relative to the shoulder ---- */
  const Lk=baby**.5;const T=(s,x,y,z)=>C.arms[s<0?0:1].sh.clone().add(V(s*x*Lk,y*Lk,z*Lk));
  // [x out, y, z, curl, roll, elbowOut] for [character's right hand (screen left), left hand]
  C.POSE={hang:[[.12,-1.95,.10,.35,1.5],[.12,-1.95,.10,.35,1.5]],
   point:[[.35,-.10,1.75,'point',0],[.12,-1.95,.10,.35,1.5]],pointUp:[[.35,.95,1.0,'point',0],[.12,-1.95,.1,.35,1.5]],
   stop:[[.35,.35,1.05,.05,0,1.2],[.12,-1.95,.10,.35,1.5]],wave:[[.75,.95,.45,.05,0,1.2],[.12,-1.95,.10,.35,1.5]],
   mouth:[[-.30,.42,.98,.3,3.0,.9],[.12,-1.95,.10,.35,1.5]],chest:[[-.42,-.52,.86,.25,3.1,.6],[.12,-1.95,.10,.35,1.5]],
   pray:[[-.46,-.12,1.0,.05,1.57,.7],[-.46,-.12,1.0,.05,1.57,.7]],hold:[[-.35,-.85,1.05,.5,3.1,.6],[-.35,-.85,1.05,.5,3.1,.6]],
   scared:[[-.22,.12,.95,.75,3.1,.7],[-.22,.0,.95,.75,3.1,.7]],reach:[[.05,-.15,1.85,.45,0,.4],[.05,-.15,1.85,.45,0,.4]],
   hips:[[.10,-1.05,.42,.7,1.2,2.2],[.10,-1.05,.42,.7,1.2,2.2]],ears:[[-.02,.90,.35,.2,1.6,1.6],[-.02,.90,.35,.2,1.6,1.6]],
   knock:[[-.05,.40,1.45,1,0,.5],[.12,-1.95,.10,.35,1.5]],lamp:[[.10,-.35,1.25,1,0,.6],[.12,-1.95,.10,.35,1.5]],count:[[.05,-.55,1.45,'point',0],[.12,-1.95,.10,.35,1.5]]};
  C.handWorld=i=>{C.root.updateMatrixWorld(true);return C.arms[i].hand.g.localToWorld(V(0,.22,.05));};
  C.headWorld=()=>V(0,C.headY*S0.scale,0).applyQuaternion(C.root.quaternion).add(C.root.position);
  const ez=x=>clamp(x)*clamp(x)*(3-2*clamp(x));
  /* a: {expr,exprTo,exprAt,look:[yaw,pitch],lookTo,head:[yaw,pitch,roll],headTo,pose,poseTo,poseAt,poseDur,tear,vis:[open,w,puck],t,blinkOff,shake} */
  C.apply=a=>{const t=a.t||0,sd=id.length*1.7+id.charCodeAt(0);
    const E0=EXPR[a.expr||'neutral'],E1=EXPR[a.exprTo||a.expr||'neutral'],k=a.exprTo?ez((a.st-(a.exprAt??.5))/(a.exprDur||.28)):0;const mix=(x,y)=>lerp(x,y,k);
    const E={bi:mix(E0.brow[0],E1.brow[0]),bo:mix(E0.brow[1],E1.brow[1]),lu:mix(E0.lid[0],E1.lid[0]),ll:mix(E0.lid[1],E1.lid[1]),ti:mix(E0.tilt,E1.tilt),sm:mix(E0.smile,E1.smile),op:mix(E0.open,E1.open),w:mix(E0.w,E1.w)};
    // blink
    const per=2.9+((sd*13)%10)/8;const bt=((t+sd)%per);const bl=a.noBlink||ghost&&!a.blink?0:bt<.09?ez(bt/.09):bt<.20?1-ez((bt-.09)/.11):0;
    const lk=a.look||[0,0],l2=a.lookTo||lk,lq=a.lookTo?ez((a.st-(a.lookAt??.4))/.16):0;const dart=.05*Math.sign(Math.sin(t*1.9+sd))*(a.steady?0:1);
    const gy=lerp(lk[0],l2[0],lq)+dart*.6,gx=lerp(lk[1],l2[1],lq);
    for(const e of C.eyes){e.gz.rotation.set(-gx*.55,gy*.62-e.s*.07*(1-Math.abs(gy)),0);if(!S0.stitched){e.up.rotation.x=-lerp(E.lu+gx*.22,-.36,bl);e.lo.rotation.x=lerp(E.ll-gx*.06,.40,bl);}else{e.up.rotation.x=.04;e.lo.rotation.x=.04;}e.g.rotation.z=-e.s*E.ti;}
    const talk=a.vis&&a.vis[0]!==0||a.vis&&a.vis[2]>0;
    for(const b of C.brows){const p=[];const arch=.055+.02*(1-E.bi*3);for(let i=0;i<=18;i++){const q=i/18;const x=b.s*lerp(.115,.56,q);const y=eY+.285+arch*Math.sin(PI*Math.min(1,q*.86+.05))+lerp(E.bi,E.bo,q)-(q>.7?(q-.7)*.22:0)+(talk?.012*Math.sin(t*5):0)-bl*.012;p.push(V(x,y,surf(x,y)+.010));}tubeSet(b.g,p,v=>S0.brows.thick*(.040*Math.pow(Math.sin(PI*clamp(v*.80+.14)),.8)+.004),{flat:.5});}
    const v=a.vis;if(v){mouth(Math.max(v[0]*(1+.25*E.op),E.op*.25*(v[0]>.02?1:.3)),E.sm*.8*(1-v[2]*.7),lerp(E.w,1,.4)*v[1],v[2]);}else mouth(E.op,E.sm,E.w,0);
    tear(a.tear===true?1:a.tear?ez(a.tear):0);
    const h0=a.head||[0,0,0],h1=a.headTo||h0,hk=a.headTo?ez((a.st-(a.headAt??.3))/(a.headDur||.45)):0;const hh=[0,1,2].map(i=>lerp(h0[i]||0,h1[i]||0,hk));const shk=a.shake?a.shake*Math.sin(t*41)*.02:0;const nod=v?v[0]*.05:0;
    head.rotation.set(-hh[1]+.018*wob(t,sd)+nod,hh[0]+.030*wob(t*.8,sd+2)+shk,-hh[2]+.022*wob(t*.7,sd+4),'YXZ');
    const piv=V(0,-.78,-.10);head.position.copy(piv.clone().sub(piv.clone().applyEuler(head.rotation)));head.position.y+=.010*Math.sin(t*2.2+sd);head.updateMatrix();
    body.rotation.set(.0+(a.lean||0),0,.008*wob(t*.6,sd));body.scale.set(1,1,1);body.updateMatrix();
    neckP.position.set(0,C.headY,0).applyMatrix4(body.matrix);
    C.swing.forEach((g,i)=>{g.rotation.z=(g.userData.z??=g.rotation.z)+.05*Math.sin(t*2.1+i*2)-head.rotation.z*.7;g.rotation.x=.05*Math.sin(t*1.7+i)-head.rotation.x*.7;});
    const P0=C.POSE[a.pose||'hang'],P1=C.POSE[a.poseTo||a.pose||'hang'],pk=a.poseTo?(x=>{x=clamp(x);return 1-Math.pow(1-x,3)*(1-x*.9);})((a.st-(a.poseAt??.3))/(a.poseDur||.45)):0;
    C.arms.forEach((A,i)=>{const p=P0[i],q=P1[i];const w=j=>lerp(p[j]??.5,q[j]??.5,pk);const osc=(a.knock&&i===0)?.16*Math.max(0,Math.sin(a.st*13)):0;const wv=((a.poseTo||a.pose)==='wave'&&i===0)?.22*Math.sin(t*9):0;const tr=(a.tremble||0)*.03*Math.sin(t*47+i);
      const tgt=T(A.s,w(0)+wv+tr,w(1)+.02*Math.sin(t*2+i)+tr,w(2)+osc);const cu=pk>.5?q[3]:p[3];arm(A,tgt,cu==='point'?cu:(typeof p[3]==='number'&&typeof q[3]==='number'?lerp(p[3],q[3],pk):cu),(p[4]??0)*(1-pk)+(q[4]??0)*pk,w(5));});
    if(C.hoodUpdate)C.hoodUpdate();
  };
  C.apply({t:0});return C;
}
function makeHand(S,skinM,s,jw,gM){const g=new THREE.Group(),sc=S.age<.25?.82:1;const cl=S.claws;const k=new THREE.Group();k.scale.setScalar(sc*(S.gender==='m'?1.12:1)*1.12);g.add(k);
  k.add(at(ball(.155,skinM,.98,1.18,.50),0,.17,0));const nM=cl?mat({color:'#17101c',roughness:.3}):mat({color:S.nail||new THREE.Color(SKIN[S.skin]||S.skin).lerp(new THREE.Color('#ffd9cc'),.5),roughness:.3});const F=[];
  const seg=(r,l)=>{const m=new THREE.Mesh(new THREE.CapsuleGeometry(r,l,6,12),skinM);m.position.y=l/2;return m;};const LL=cl?1.45:1;
  for(let i=0;i<4;i++){const f=new THREE.Group();at(f,(i-1.5)*.076,.315-Math.abs(i-1.4)*.018,0,0,0,-(i-1.5)*.10);const l=[.115,.135,.125,.095][i]*LL;const a=new THREE.Group(),b=new THREE.Group();a.add(seg(.043,l));b.position.y=l;b.add(seg(.040,l*.9));const n=cl?new THREE.Mesh(new THREE.ConeGeometry(.032,.20,10),nM):ball(.028,nM,1,1.3,.5);n.position.set(0,l*.9+(cl?.13:.012),cl?0:-.028);b.add(n);a.add(b);f.add(a);k.add(f);F.push([a,b]);}
  const th=new THREE.Group();at(th,-s*-.12*-1,.12,.02,0,0,s*.75);th.position.x=-s*.125;const ta=new THREE.Group();ta.add(seg(.047,.11*LL));const tb=new THREE.Group();tb.position.y=.11*LL;tb.add(seg(.042,.09*LL));if(cl)tb.add(at(new THREE.Mesh(new THREE.ConeGeometry(.032,.18,10),nM),0,.09*LL+.11,0));ta.add(tb);th.add(ta);k.add(th);
  if(jw.bangles&&S.gender==='f'){const cs=[].concat(jw.bangles);const m=cs.map(c=>c==='#d9a13b'?gM:mat({color:c,roughness:.25,rim:.8,rimColor:'#fff'}));for(let i=0;i<4;i++)g.add(at(new THREE.Mesh(new THREE.TorusGeometry(.135,.017,8,30),m[i%m.length]),0,-.05-i*.042,0,PI/2,0,0));}
  // palm faces +z; fingers curl toward +z
  return{g,curl:c=>{F.forEach(([a,b],i)=>{const v=c==='point'?(i===(s<0?2:1)-0&&false?0:(i===(s<0?3:0)?0.05:1)):c;a.rotation.x=v*1.35;b.rotation.x=v*1.6;});const v=c==='point'?.9:c;ta.rotation.set(v*.6,0,-s*v*.5);tb.rotation.x=v*.6;}};}
/* close-up feet for insert shots: {ulte:true} = heels in front, chappal optional */
export function makeFeet(o={}){const g=new THREE.Group();const c=new THREE.Color(SKIN[o.skin||'gehua']||o.skin),m=mat({color:c,roughness:.6}),nM=mat({color:o.claws?'#17101c':c.clone().lerp(new THREE.Color('#ffd9cc'),.4)}),gM=gold();
  for(const s of[-1,1]){const f=new THREE.Group();const pts=[V(0,1.5,-.12),V(0,.62,-.12),V(0,.30,-.10),V(0,.22,.15),V(0,.15,.46),V(0,.11,.62)];f.add(tube(spline(pts,26),v=>curve([[0,.21],[.35,.16],[.5,.20],[.7,.19],[.9,.20],[1,.13]])(v),m,18));f.add(at(ball(.20,m,.92,.85,1),0,.19,-.22));f.add(at(ball(.21,m,1.15,.52,1),0,.12,.50));
    for(let i=0;i<5;i++){const q=[.082,.062,.058,.052,.045][i],x=-s*(.17-i*.082),L=(.70-i*.035);f.add(at(ball(q,m,.95,.8,1.6),x,.075,L));f.add(at(o.claws?new THREE.Mesh(new THREE.ConeGeometry(q*.5,.17,8),nM):ball(q*.6,nM,.9,.35,1),x,o.claws?.09:.125,L+(o.claws?.17:.055),o.claws?PI/2:0,0,0));}
    if(o.payal)for(let i=0;i<16;i++){const a=i/16*PI*2;f.add(at(ball(.030,gM),Math.sin(a)*.19,.50-.03*Math.cos(a),-.12+Math.cos(a)*.19));}
    if(o.chappal){const cp=makeChappal(o.chappal,s);cp.scale.setScalar(1.04);f.add(cp);f.children.forEach(q=>{if(q!==cp)q.position.y+=.09;});}
    at(f,s*.34,0,0,0,(o.ulte?PI:0)+s*.13,0);g.add(f);}
  if(o.hem){const D=o.hem;const h=gridGeo(80,10);gridSet(h,(u,v,q)=>{const a=(u*2-1)*PI;const r=(1.0+.06*Math.sin(a*13))*(1-.06*v);q[0]=Math.sin(a)*r;q[1]=.80+v*7;q[2]=Math.cos(a)*r*.72;},true);g.add(new THREE.Mesh(h,mat({map:fabric(D.motif,D.base,D.accent,[8,8]),side:THREE.DoubleSide})));for(const[y,r]of[[.82,.045],[.98,.02]]){const p=[];for(let i=0;i<=80;i++){const a=i/80*PI*2,k=1.01+.06*Math.sin(a*13);p.push(V(Math.sin(a)*k,y,Math.cos(a)*k*.72));}g.add(tube(p,r,mat({color:D.border,metalness:.2,roughness:.5}),8));}}
  g.traverse(q=>{if(q.isMesh){q.castShadow=q.receiveShadow=true;}});return g;}
export function makeChappal(o={},s=1){const g=new THREE.Group();const sh=new THREE.Shape();const P=[[-.17,-.40],[.17,-.40],[.20,-.05],[.27,.42],[.16,.76],[-.12,.80],[-.27,.46],[-.19,-.05]];sh.moveTo(...P[0]);const cv=new THREE.CatmullRomCurve3(P.map(p=>V(p[0]*s*-1,p[1],0)),true).getPoints(50);sh.setFromPoints(cv.map(p=>new THREE.Vector2(p.x,p.y)));const e=k=>{const q=new THREE.ExtrudeGeometry(sh,{depth:k,bevelEnabled:true,bevelSize:.015,bevelThickness:.012,bevelSegments:2});q.rotateX(PI/2);return q;};
  const a=new THREE.Mesh(e(.05),mat({color:o.sole||'#2a1a12',roughness:.9}));a.position.y=.06;const b=new THREE.Mesh(e(.03),mat({color:o.base||'#8a4a24',roughness:.75}));b.position.y=.105;b.scale.set(.94,1,.96);g.add(a,b);const m=mat({color:o.strap||'#b3121f',roughness:.55});
  if(o.type==='juti'){const t=tube(spline([V(-.25,.10,.30),V(-.14,.30,.40),V(0,.34,.42),V(.14,.30,.40),V(.25,.10,.30)],16),.12,m,10,{flat:1.0});g.add(t);}
  else for(const x of[-1,1])g.add(tube(spline([V(0,.12,.50),V(x*.10,.27,.36),V(x*.23,.12,.10)],14),v=>.030+.012*v,m,8));
  g.traverse(q=>{if(q.isMesh)q.castShadow=q.receiveShadow=true;});return g;}
