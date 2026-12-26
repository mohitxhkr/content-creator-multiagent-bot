// ==================================================================
//   T E C H   U N L O C K E D   |   Telegram @techunlockedai
//   Creator credit: keep this header. Everything below can be changed.
// ==================================================================
import * as THREE from '../vendor/three.module.min.js';
export { THREE };
export const V=(x=0,y=0,z=0)=>new THREE.Vector3(x,y,z);
export const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
export const lerp=(a,b,t)=>a+(b-a)*t;
export const smooth=(a,b,x)=>{const t=clamp((x-a)/(b-a));return t*t*(3-2*t);};
export const gauss=(x,s)=>Math.exp(-(x*x)/(s*s));
export function rng(seed){let s=0;for(const c of String(seed))s=(s*31+c.charCodeAt(0))>>>0;return()=>{s=(s+0x6D2B79F5)>>>0;let t=s;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};}
// smooth noise used for tiny always-alive motion
export const wob=(t,seed=0)=>Math.sin(t*1.13+seed*7.1)*.5+Math.sin(t*2.37+seed*3.3)*.3+Math.sin(t*.61+seed)*.4;
// keypoint curve [[x,y],...] monotone-ish cubic
export function curve(k){return x=>{const n=k.length;const up=k[0][0]<k[n-1][0];const K=up?k:[...k].reverse();if(x<=K[0][0])return K[0][1];if(x>=K[n-1][0])return K[n-1][1];let i=0;while(x>K[i+1][0])i++;const a=K[i],b=K[i+1],h=b[0]-a[0],t=(x-a[0])/h;const m=j=>{if(j<=0||j>=n-1)return 0;return (K[j+1][1]-K[j-1][1])/(K[j+1][0]-K[j-1][0]);};const m0=i==0?(b[1]-a[1])/h:m(i),m1=i==n-2?(b[1]-a[1])/h:m(i+1);const t2=t*t,t3=t2*t;return (2*t3-3*t2+1)*a[1]+(t3-2*t2+t)*h*m0+(-2*t3+3*t2)*b[1]+(t3-t2)*h*m1;};}

/* ---------- materials ---------- */
export const shade=(hex,f)=>{const c=new THREE.Color(hex);return c.multiplyScalar(f);};
export function mat(o={}){
  const {rim=.35,rimColor='#9db4ff',...p}=o;
  const m=new THREE.MeshStandardMaterial({roughness:.72,metalness:0,...p});
  m.onBeforeCompile=s=>{
    s.uniforms.uRim={value:rim};s.uniforms.uRimC={value:new THREE.Color(rimColor)};
    s.fragmentShader=s.fragmentShader.replace('#include <common>','#include <common>\nuniform float uRim;uniform vec3 uRimC;')
     .replace('#include <opaque_fragment>','float rf=pow(1.-clamp(dot(normalize(vViewPosition),normal),0.,1.),3.);outgoingLight+=uRimC*rf*uRim*(.25+diffuseColor.rgb)*(.5+.5*normal.y);\n#include <opaque_fragment>');};
  m.customProgramCacheKey=()=>'rim';
  return m;
}
export const glow=(c,k=1)=>{const m=new THREE.MeshBasicMaterial({color:new THREE.Color(c).multiplyScalar(k)});m.toneMapped=false;return m;};
export const gold=()=>mat({color:'#d9a13b',metalness:.55,roughness:.35,rim:.5,rimColor:'#ffe2a0',emissive:'#3a2205',emissiveIntensity:.6});

/* ---------- dynamic grid / tube ---------- */
export function gridGeo(nu,nv,closedU=false){
  const g=new THREE.BufferGeometry();const N=(nu+1)*(nv+1);
  g.setAttribute('position',new THREE.BufferAttribute(new Float32Array(N*3),3));
  const uv=new Float32Array(N*2);const idx=[];
  for(let j=0;j<=nv;j++)for(let i=0;i<=nu;i++){const k=j*(nu+1)+i;uv[k*2]=i/nu;uv[k*2+1]=j/nv;if(i<nu&&j<nv){const a=k,b=k+1,c=k+nu+1,d=c+1;idx.push(a,b,d,a,d,c);}}
  g.setAttribute('uv',new THREE.BufferAttribute(uv,2));g.setIndex(idx);g.userData={nu,nv};return g;
}
export function gridSet(g,fn,seamU=false){const {nu,nv}=g.userData,p=g.attributes.position;const o=[0,0,0];
  for(let j=0;j<=nv;j++)for(let i=0;i<=nu;i++){fn(i/nu,j/nv,o,i,j);p.setXYZ(j*(nu+1)+i,o[0],o[1],o[2]);}
  p.needsUpdate=true;g.computeVertexNormals();
  if(seamU){const n=g.attributes.normal;for(let j=0;j<=nv;j++){const a=j*(nu+1),b=a+nu;const x=n.getX(a)+n.getX(b),y=n.getY(a)+n.getY(b),z=n.getZ(a)+n.getZ(b),l=Math.hypot(x,y,z)||1;n.setXYZ(a,x/l,y/l,z/l);n.setXYZ(b,x/l,y/l,z/l);}}
  g.computeBoundingSphere();return g;}
const _t=V(),_n=V(),_b=V(),_u=V();
// tube through pts with radius function; flat squashes along `up`
export function tubeSet(g,pts,rad,o={}){const {flat=1,up=V(0,0,1)}=o;const n=pts.length-1;
  const F=pts.map((p,i)=>{_t.copy(pts[Math.min(n,i+1)]).sub(pts[Math.max(0,i-1)]).normalize();_n.copy(up).addScaledVector(_t,-up.dot(_t));if(_n.lengthSq()<1e-5)_n.set(1,0,0).addScaledVector(_t,-_t.x);_n.normalize();_b.crossVectors(_t,_n);return[_n.clone(),_b.clone()];});
  return gridSet(g,(u,v,q,i,j)=>{const a=u*Math.PI*2,p=pts[j],r=typeof rad==='function'?rad(v):rad;const c=Math.cos(a)*r*flat,s=Math.sin(a)*r;const f=F[j];q[0]=p.x+f[0].x*c+f[1].x*s;q[1]=p.y+f[0].y*c+f[1].y*s;q[2]=p.z+f[0].z*c+f[1].z*s;},true);}
export function tube(pts,rad,m,seg=10,o){const g=gridGeo(seg,pts.length-1);tubeSet(g,pts,rad,o);return new THREE.Mesh(g,m);}
export function spline(pts,n=16){return new THREE.CatmullRomCurve3(pts).getPoints(n);}
export function ball(r,m,sx=1,sy=1,sz=1,seg=20){const b=new THREE.Mesh(new THREE.SphereGeometry(r,seg,Math.max(8,seg*.7|0)),m);b.scale.set(sx,sy,sz);return b;}
export function box(w,h,d,m){return new THREE.Mesh(new THREE.BoxGeometry(w,h,d),m);}
export function cyl(a,b,h,m,s=20){return new THREE.Mesh(new THREE.CylinderGeometry(a,b,h,s),m);}
export function at(o,x,y,z,rx=0,ry=0,rz=0){o.position.set(x,y,z);o.rotation.set(rx,ry,rz);return o;}

/* ---------- painted textures ---------- */
const cache={};
export function canvasTex(key,w,h,draw,rep){const k=key+(rep||'');if(cache[k])return cache[k];const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d');draw(x,w,h,rng(key));const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=4;if(rep)t.repeat.set(...rep);return cache[k]=t;}
export function speckle(x,w,h,r,n,a,s=3){for(let i=0;i<n;i++){x.fillStyle=r()>.5?`rgba(255,240,220,${a*r()})`:`rgba(0,0,0,${a*r()})`;x.beginPath();x.ellipse(r()*w,r()*h,s*r()*3+.5,s*r()*2+.5,r()*3,0,7);x.fill();}}
const col=(c,f)=>'#'+shade(c,f).getHexString();
/* fabric motifs: buti, bandhani, leheriya, checks, patti, phool, plain  */
export function fabric(motif,base,accent,rep=[6,6]){return canvasTex(`f_${motif}_${base}_${accent}`,256,256,(x,w,h,r)=>{
  x.fillStyle=base;x.fillRect(0,0,w,h);
  x.globalAlpha=.045;for(let i=0;i<h;i+=3){x.fillStyle=i%6?'#000':'#fff';x.fillRect(0,i,w,1);}for(let i=0;i<w;i+=3){x.fillStyle=i%6?'#000':'#fff';x.fillRect(i,0,1,h);}x.globalAlpha=1;
  x.fillStyle=x.strokeStyle=accent;x.lineWidth=5;
  const buti=(cx,cy,s)=>{x.save();x.translate(cx,cy);x.scale(s,s);x.beginPath();x.moveTo(0,30);x.bezierCurveTo(-34,20,-22,-20,8,-32);x.bezierCurveTo(2,-14,26,-4,20,12);x.bezierCurveTo(16,28,6,30,0,30);x.lineWidth=5;x.stroke();x.beginPath();x.arc(0,8,7,0,7);x.fill();x.restore();};
  if(motif==='buti'){buti(64,64,1);buti(192,192,1);}
  if(motif==='phool')for(const[cx,cy]of[[64,64],[192,192]]){for(let i=0;i<6;i++){x.beginPath();x.ellipse(cx+Math.cos(i*1.047)*17,cy+Math.sin(i*1.047)*17,13,8,i*1.047,0,7);x.fill();}x.fillStyle=base;x.beginPath();x.arc(cx,cy,7,0,7);x.fill();x.fillStyle=accent;}
  if(motif==='bandhani')for(let i=0;i<8;i++)for(let j=0;j<8;j++){x.beginPath();x.arc(i*32+16+(j%2)*16,j*32+16,(i+j)%3?4:7,0,7);x.lineWidth=3;x.stroke();}
  if(motif==='leheriya'){x.lineWidth=9;for(let k=-1;k<8;k++){x.beginPath();for(let i=0;i<=16;i++){const px=i*16,py=k*42+(i%4<2?i%4:4-i%4)*13;i?x.lineTo(px,py):x.moveTo(px,py);}x.stroke();}}
  if(motif==='checks'){x.globalAlpha=.55;for(let i=0;i<4;i++){x.fillRect(i*64+20,0,14,h);x.fillRect(0,i*64+20,w,14);}x.globalAlpha=1;}
  if(motif==='patti')for(let i=0;i<4;i++)x.fillRect(i*64+24,0,12,h);
  if(motif==='polka')for(const[cx,cy]of[[64,64],[192,192]]){x.beginPath();x.arc(cx,cy,24,0,7);x.fill();}
  speckle(x,w,h,r,160,.05);
 },rep);}
export const brick=(a='#8c3f2a',m='#3a1a14',rep=[2,2])=>canvasTex('brick'+a+m,1024,1024,(x,w,h,r)=>{x.fillStyle=m;x.fillRect(0,0,w,h);for(let j=0;j<12;j++)for(let i=-1;i<7;i++){const bw=w/6,bh=h/12,px=i*bw+(j%2)*bw/2,py=j*bh,f=.72+((i*7+j*13+(i<0?42:0))%9+9)%9*.055;x.fillStyle=col(a,f);x.beginPath();x.roundRect(px+4,py+4,bw-8,bh-8,7);x.fill();if(i===-1||i===6)0;x.fillStyle='rgba(255,220,180,.08)';x.fillRect(px+8,py+6,bw-16,6);}speckle(x,w,h,r,1800,.13,4);},rep);
export const plaster=(a='#2f7f86',rep=[1,1])=>canvasTex('pl'+a,1024,1024,(x,w,h,r)=>{x.fillStyle=a;x.fillRect(0,0,w,h);for(let i=0;i<90;i++){const g=x.createRadialGradient(0,0,0,0,0,1);x.save();x.translate(r()*w,r()*h);const s=40+r()*170;x.scale(s,s*(.4+r()));const d=r()>.5?'255,250,230':'0,10,20';g.addColorStop(0,`rgba(${d},.10)`);g.addColorStop(1,`rgba(${d},0)`);x.fillStyle=g;x.fillRect(-1,-1,2,2);x.restore();}
  for(let i=0;i<9;i++){let px=r()*w,py=r()*h;x.fillStyle=col(a,.55);x.beginPath();for(let k=0;k<10;k++){const an=k/10*6.28,s=14+r()*42;x.lineTo(px+Math.cos(an)*s,py+Math.sin(an)*s*.7);}x.fill();}
  x.strokeStyle='rgba(0,0,0,.35)';x.lineWidth=2;for(let i=0;i<10;i++){let px=r()*w,py=r()*h;x.beginPath();x.moveTo(px,py);for(let k=0;k<8;k++)x.lineTo(px+=(r()-.5)*60,py+=r()*40);x.stroke();}speckle(x,w,h,r,2200,.09,3);},rep);
export const wood=(a='#5b3018',rep=[1,1])=>canvasTex('wd'+a,512,1024,(x,w,h,r)=>{for(let i=0;i<4;i++){x.fillStyle=col(a,.8+r()*.4);x.fillRect(i*128,0,128,h);x.fillStyle='rgba(0,0,0,.6)';x.fillRect(i*128,0,5,h);}for(let i=0;i<210;i++){x.strokeStyle=r()>.4?'rgba(0,0,0,.20)':'rgba(255,210,150,.11)';x.lineWidth=1+r()*3;let px=r()*w,py=r()*h;x.beginPath();x.moveTo(px,py);x.bezierCurveTo(px+8,py+80,px-8,py+170,px+3,py+150+r()*220);x.stroke();}speckle(x,w,h,r,500,.12);},rep);
export const stone=(a='#5f5a55',rep=[2,2])=>canvasTex('st'+a,1024,1024,(x,w,h,r)=>{x.fillStyle=col(a,.35);x.fillRect(0,0,w,h);for(let j=0;j<4;j++)for(let i=-1;i<4;i++){const s=256,px=i*s+(j%2)*128,py=j*s;x.fillStyle=col(a,.8+(((i+4)%4*5+j*3)%7)*.06);x.beginPath();x.roundRect(px+5,py+5,s-10,s-10,14);x.fill();}speckle(x,w,h,r,3000,.12,5);},rep);
export const mitti=(a='#7a4a2c',rep=[2,2])=>canvasTex('mi'+a,1024,1024,(x,w,h,r)=>{x.fillStyle=a;x.fillRect(0,0,w,h);speckle(x,w,h,r,5000,.14,7);x.strokeStyle='rgba(255,220,170,.10)';for(let i=0;i<160;i++){x.lineWidth=1+r()*2;x.beginPath();x.arc(r()*w,r()*h,20+r()*60,r()*6,r()*6+1);x.stroke();}},rep);
export function glowSprite(color,size,op=.8){const t=canvasTex('gl'+color,128,128,(x)=>{const g=x.createRadialGradient(64,64,0,64,64,64);const c=new THREE.Color(color).getStyle().match(/\d+/g).join(',');g.addColorStop(0,`rgba(${c},1)`);g.addColorStop(.25,`rgba(${c},.45)`);g.addColorStop(1,`rgba(${c},0)`);x.fillStyle=g;x.fillRect(0,0,128,128);});const s=new THREE.Sprite(new THREE.SpriteMaterial({map:t,blending:THREE.AdditiveBlending,depthWrite:false,transparent:true,opacity:op}));s.scale.set(size,size,1);return s;}
