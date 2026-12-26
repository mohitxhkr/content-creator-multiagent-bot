// ==================================================================
//   T E C H   U N L O C K E D   |   Telegram @techunlockedai
//   Creator credit: keep this header. Everything below can be changed.
// ==================================================================
import {THREE,V,clamp,lerp,smooth,wob,rng,ball,glow,glowSprite} from './util.js';
import {makeChar,VIS,makeFeet} from './char.js';
import {S,P,LIGHT} from './sets.js';
const q=new URLSearchParams(location.search);const FPS=30;
let R,W,H,out,cx,story,TL,shots=[],scene={},chars={};
const ez=x=>{x=clamp(x);return x*x*(3-2*x);};
const T0=ref=>{if(typeof ref==='number')return ref;const m=/^(\w+?)(?:\.(\d+))?([+-][\d.]+)?$/.exec(ref);const l=TL.lines.find(x=>x.id===m[1]);if(!l)throw Error('line not found: '+ref);const b=m[2]!==undefined?l.words[+m[2]].s:l.start;return b+(+m[3]||0);};
window.init=async(o)=>{
  story=(await import('../'+o.story+'?'+Date.now())).default;TL=o.timeline;W=o.w;H=o.h;
  const c=document.createElement('canvas');R=new THREE.WebGLRenderer({canvas:c,antialias:o.aa!==false,preserveDrawingBuffer:true,powerPreference:'high-performance'});R.setSize(W,H,false);R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFSoftShadowMap;R.toneMapping=THREE.ACESFilmicToneMapping;
  out=document.getElementById('o');out.width=W;out.height=H;cx=out.getContext('2d');
  const ff=new FontFace('Cap','url(../fonts/oswald.woff2)');await ff.load();document.fonts.add(ff);
  shots=story.shots.map((s,i)=>({...s,i,t0:i===0?0:T0(s.at)}));shots.forEach((s,i)=>{s.t1=i<shots.length-1?shots[i+1].t0:TL.duration;if(s.t1<=s.t0)throw Error('shot '+i+' ('+s.at+') has no length');});
  return{frames:Math.round(TL.duration*FPS),shots:shots.map(s=>[s.t0,s.t1])};
};
const VH={ecu:2.7,cu:4.3,mcu:5.2,ms:7.2,full:9.6,wide:14};
function getScene(s){const kid='s'+s.i;if(scene.kid===kid)return scene;
  if(scene.sc){scene.sc.traverse(o=>{if(o.geometry)o.geometry.dispose();});}
  const sc=new THREE.Scene(),L={...LIGHT[s.light||'diya'],...(s.lightOver||{})};sc.background=new THREE.Color(L.fog);sc.fog=new THREE.Fog(L.fog,s.fog?.[0]??16,s.fog?.[1]??70);
  const st=S[s.set||'kamra'](s.setOpts||{});sc.add(st.g);
  const acts=(s.actors||[]).map(a=>{const C=makeChar(a.id,{...story.characters[a.id],...(a.look2||{})});C.root.position.set(...(a.pos||[0,0,0]));C.root.rotation.y=(a.rot||0)*Math.PI/180;sc.add(C.root);return{a,C};});
  const props=(s.props||[]).map(p=>{const g=p.type==='feet'?makeFeet(p.o||{}):(story.props?.[p.type]?story.props[p.type]({THREE,V,P},p.o||{}):P[p.type](p.o||{}));g.position.set(...(p.pos||[0,0,0]));g.rotation.set(...(p.rot||[0,0,0]).map(x=>x*Math.PI/180));g.scale.setScalar(p.scale||1);sc.add(g);if(p.id)g.name=p.id;return{p,g};});
  const hemi=new THREE.HemisphereLight(L.sky,L.gr,L.fp),key=new THREE.DirectionalLight(L.key,L.kp),rim=new THREE.DirectionalLight(L.rim,L.rp);key.castShadow=true;key.shadow.mapSize.set(2048,2048);key.shadow.bias=-.0005;key.shadow.normalBias=.025;key.shadow.radius=4;sc.add(hemi,key,key.target,rim,rim.target);
  // floating dust
  const n=40,r=rng(kid),D=[];for(let i=0;i<n;i++){const b=ball(.008+r()*.010,glow(L.key,.75),1,1,1,6);b.userData.p=[(r()-.5)*8,r()*8,-1.2-r()*3.5,r()*9];sc.add(b);D.push(b);}
  R.toneMappingExposure=L.ex*(s.exposure||1)*1.05;
  const cam=new THREE.PerspectiveCamera(30,W/H,.1,200);
  scene={kid,sc,st,acts,props,cam,L,D,kl:key,rl:rim};return scene;}
const lineAt=t=>TL.lines.find(l=>t>=l.start-.02&&t<l.end+.06);
function vis(id,t){const l=TL.lines.find(l=>l.char===id&&!l.off&&t>=l.start-.05&&t<l.end+.08);if(!l)return null;const v=l.vis;const g=x=>{let i=0;while(i<v.length-1&&v[i+1][0]<=x)i++;const a=v[i],b=v[Math.min(v.length-1,i+1)];const A=VIS[a[1]],B=VIS[b[1]];const k=ez((x-a[0])/Math.max(.03,b[0]-a[0]));return[0,1,2].map(j=>lerp(A[j],B[j],k));};
  const e=TL.env[Math.min(TL.env.length-1,Math.max(0,Math.round(t*FPS)))]||0;const o=g(t);o[0]*=.45+.75*Math.min(1,e*1.25);return o;}
const actT=(s,x)=>x===undefined?undefined:(typeof x==='string'?T0(x)-s.t0:x);
window.renderFrame=(f)=>{const t=f/FPS;let s=shots[0];for(const x of shots)if(t>=x.t0-1e-6)s=x;const st=t-s.t0,D=s.t1-s.t0,u=clamp(st/D);const Q=getScene(s);
  Q.st.tick(t);Q.props.forEach(({p,g})=>g.userData.tick&&g.userData.tick(t));
  Q.acts.forEach(({a,C})=>{const p=a.move;if(p){const k=ez((st-(actT(s,p.at)||0))/(p.dur||D));C.root.position.set(...[0,1,2].map(i=>lerp((a.pos||[0,0,0])[i],p.to[i],k)+(i===1&&p.walk&&k>0&&k<1?Math.abs(Math.sin(st*7))*.07:0)));if(p.rot!==undefined)C.root.rotation.y=lerp(a.rot||0,p.rot,k)*Math.PI/180;}
    C.apply({...a,t,st,exprAt:actT(s,a.exprAt),lookAt:actT(s,a.lookAt),headAt:actT(s,a.headAt),poseAt:actT(s,a.poseAt),tear:a.tear===true?ez(st/1.4+.25):a.tear||0,vis:vis(a.id,t)});});
  const ctx={shot:s,t,st,u,D,ez,lerp,clamp,THREE,V,set:Q.st.api,prop:id=>Q.sc.getObjectByName(id),char:id=>Q.acts.find(x=>x.a.id===id)?.C,scene:Q.sc,at:x=>T0(x)-s.t0};
  if(s.do)s.do(ctx);
  // camera
  const c=s.cam||{},fov=c.fov||30;let base,yaw=0;if(typeof c.on==='string'){const e=Q.acts.find(x=>x.a.id===c.on);if(!e)throw Error('camera target not in shot: '+c.on);base=e.C.headWorld();yaw=e.C.root.rotation.y;}else base=V(...(c.on||[0,3,0]));
  const k=c.ease==='linear'?u:lerp(u,ez(u),.5);const vh=(VH[c.size]||c.size||3.9)*(W>H?(s.wideZoom||.92):1)*lerp(1,c.push||.90,k);const d=vh/2/Math.tan(fov*Math.PI/360);
  const an=yaw+(lerp(c.ang??14,c.angTo??(c.ang??14)*.75,k))*Math.PI/180,el=lerp(c.el??2,c.elTo??c.el??2,k)*Math.PI/180;const aim=base.clone();const dy=typeof c.on==='string'?-(c.drop??(W>H?.02:.085))*vh:0;aim.y+=dy+lerp(c.dy||0,c.dyTo??c.dy??0,k);aim.x+=lerp(c.dx||0,c.dxTo??c.dx??0,k);if(c.onTo){const b2=V(...c.onTo);aim.lerp(b2,ez((st-(actT(s,c.toAt)||0))/(c.toDur||D)));}
  const cam=Q.cam;cam.fov=fov;cam.updateProjectionMatrix();cam.position.set(aim.x+Math.sin(an)*Math.cos(el)*d,aim.y+Math.sin(el)*d,aim.z+Math.cos(an)*Math.cos(el)*d);if(cam.position.y<.15)cam.position.y=.15;
  let sk=c.shake||0;if(c.hit!==undefined){const h=st-actT(s,c.hit);if(h>=0&&h<.5)sk+=1.6*(1-h/.5);}
  cam.position.x+=.012*wob(t*.9,1)*vh*.3+sk*.035*Math.sin(t*61);cam.position.y+=.012*wob(t*.8,5)*vh*.3+sk*.035*Math.sin(t*53+1);cam.lookAt(aim);cam.rotateZ((lerp(c.roll||0,c.rollTo??c.roll??0,k)+.25*wob(t*.5,8))*Math.PI/180);
  // lights follow the camera's side so faces always read
  const side=s.keySide||1;const dir=V(Math.sin(an+side*(s.keyAng??.75)),Q.L.low?.10:.62,Math.cos(an+side*(s.keyAng??.75))).normalize();const kl=Q.kl;kl.target.position.copy(aim);kl.position.copy(aim).addScaledVector(dir,18);const e=Math.max(4,vh*(W>H?1.05:.75));Object.assign(kl.shadow.camera,{left:-e,right:e,top:e,bottom:-e,near:1,far:50});kl.shadow.camera.updateProjectionMatrix();Q.rl.target.position.copy(aim);Q.rl.position.copy(aim).add(V(Math.sin(an+Math.PI-side*.7)*10,6,Math.cos(an+Math.PI-side*.7)*10));
  const fl=1+.05*Math.sin(t*13)+.03*Math.sin(t*29);kl.intensity=Q.L.kp*(s.light==='diya'||!s.light?fl:1);
  Q.D.forEach(b=>{const p=b.userData.p;b.position.set(aim.x+p[0]*(W>H?2.2:1)+.3*Math.sin(t*.5+p[3]),((p[1]+t*.12)%8)+aim.y-4,aim.z+p[2]);});
  R.render(Q.sc,cam);
  // comp
  cx.globalCompositeOperation='source-over';cx.globalAlpha=1;cx.filter='none';cx.drawImage(R.domElement,0,0,W,H);
  const bw=W/12|0,bh=H/12|0;if(!window.bl){window.bl=document.createElement('canvas');bl.width=bw;bl.height=bh;window.bx=bl.getContext('2d');}bx.globalCompositeOperation='source-over';bx.filter='brightness(.75) contrast(2.1) blur(3px)';bx.drawImage(out,0,0,bw,bh);cx.globalCompositeOperation='lighter';cx.globalAlpha=.30;cx.drawImage(bl,0,0,W,H);cx.globalAlpha=1;
  cx.globalCompositeOperation='multiply';const g=cx.createRadialGradient(W/2,H*.46,Math.min(W,H)*.45,W/2,H*.5,Math.max(W,H)*.66);g.addColorStop(0,'#fff');g.addColorStop(1,'#4a4458');cx.fillStyle=g;cx.fillRect(0,0,W,H);cx.globalCompositeOperation='source-over';
  let fade=0;if(s.fadeIn)fade=Math.max(fade,1-clamp(st/s.fadeIn));if(s.fadeOut)fade=Math.max(fade,clamp((st-(D-s.fadeOut-(s.hold||0)))/s.fadeOut));if(s.cutBlack!==undefined&&st>=actT(s,s.cutBlack))fade=1;if(fade>0){cx.fillStyle=`rgba(0,0,0,${fade})`;cx.fillRect(0,0,W,H);}
  // caption
  if(story.captions!==false){const cp=TL.caps.find(p=>t>=p.s-.02&&t<p.e);if(cp&&fade<.9){const wide=W>H,k=Math.min(W,H)/1080,fs=(story.capSize||(wide?54:58))*k;cx.font=`600 ${fs}px Cap`;cx.textAlign='center';cx.textBaseline='middle';cx.lineJoin='round';const rows=cp.rows,y0=(wide?(s.capTop?.10:.885):(s.capTop?.19:.735))*H-(rows.length-1)*fs*.6;rows.forEach((r,i)=>{const y=y0+i*fs*1.2;cx.lineWidth=11*k;cx.strokeStyle='#0c0608';cx.shadowColor='rgba(0,0,0,.6)';cx.shadowBlur=10*k;cx.strokeText(r,W/2,y);cx.shadowBlur=0;cx.fillStyle='#fff6e2';cx.fillText(r,W/2,y);});}}
  return 1;};
window.grab=(q=.93)=>out.toDataURL('image/jpeg',q);
window.ready=1;
