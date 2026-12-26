// ==================================================================
//   T E C H   U N L O C K E D   |   Telegram @techunlockedai
//   Creator credit: keep this header. Everything below can be changed.
// ==================================================================
// Demo: "Chhathi Chappal" - original story, original cast
const PAIRS=[{base:'#8a4a24',strap:'#5a2a12',type:'juti'},{base:'#b3121f',strap:'#ffd23f'},{base:'#2b5fa8',strap:'#e8f0ff'},{base:'#e07a9a',strap:'#ffffff'},{base:'#6b7a3a',strap:'#2a2a1a'}];
const SPOT=[[-1.35,0,3.75],[0,0,3.75],[1.35,0,3.75],[-1.35,0,5.55],[0,0,5.55],[1.35,0,5.55]];
const row=n=>SPOT.slice(0,n).map((p,i)=>({type:'chappal',pos:p,rot:[0,180+(i*37%11)-5,0],scale:i===3?.8:1,o:PAIRS[i]}));
const OLD={type:'chappal',id:'old',pos:SPOT[5],rot:[0,172,0],scale:1.12,o:{base:'#15110f',strap:'#2a2522',sole:'#080606'}};
const T={dadiPos:[.0,.35,1.5],pihuPos:[0,.0,3.6]};
export default{
 characters:{
  pihu:{age:.2,skin:'gehua',face:{w:.80,h:1.0,jaw:.05,cheek:.09,chin:.03},eyes:{size:1.14,iris:'#4a2410'},nose:{len:.19,w:.9},freckles:6,blush:.7,mole:true,
    hair:{style:'do_pony',fringe:true,ribbon:'#ffd23f'},jewel:{bangles:['#e23a5a','#ffd23f']},dress:{type:'frock',base:'#d6246e',accent:'#ffe9c9',motif:'polka',border:'#ffd23f'}},
  dadi:{age:.92,skin:'gehua',face:{w:.74,h:1.08,jaw:.12},eyes:{size:1,iris:'#5a3418'},nose:{len:.29,w:1.15},glasses:true,bindi:{size:.065},jewel:{nath:'chhoti',bangles:['#a3122a','#f4ead6']},hair:{style:'jooda',color:'#cfccca'},
    head:{type:'pallu',base:'#f1e7d2',accent:'#cdb88e',motif:'buti',border:'#a3122a'},dress:{type:'saree',base:'#f1e7d2',accent:'#cdb88e',motif:'buti',border:'#a3122a',sleeve:'#a3122a'}},
  papa:{gender:'m',age:.5,skin:'saanwla',face:{w:.80,jaw:.04},moustache:'bada',hair:{style:'chhote'},eyes:{lash:false},dress:{type:'kurta',base:'#3f6f8f',accent:'#a8d0e0',motif:'patti',border:'#d9a13b'}},
  maa:{age:.4,skin:'gora',bindi:{size:.05},sindoor:true,hair:{style:'jooda',gajra:true},jewel:{nath:'badi',jhumka:true,haar:true},wrap:{base:'#e0902a',accent:'#a83a1a',motif:'bandhani',rolls:3},dress:{type:'lehenga',base:'#2f7a4a',accent:'#ffd98a',motif:'phool',border:'#e0902a'}},
  bhai:{gender:'m',age:.15,skin:'saanwla',scale:.86,face:{w:.82,h:.98,jaw:.02,cheek:.08},eyes:{size:1.1,lash:false},hair:{style:'chhote',part:false},dress:{type:'kurta',base:'#e6b83a',accent:'#fff2c0',motif:'checks',border:'#b5562d'}}
 },
 shots:[
  {at:0,set:'chaukhat',light:'diya',cam:{on:[0,4.5,2],size:12.6,ang:-6,angTo:5,el:3,push:.88},actors:[
    {id:'papa',pos:[-1.95,.35,.9],rot:6,expr:'neutral',look:[0,.1]},{id:'maa',pos:[2.05,.35,1],rot:-8,expr:'smile'},{id:'dadi',pos:[0,.35,1.9],expr:'smile'},{id:'bhai',pos:[-1.25,0,4.0],rot:8,expr:'laugh',pose:'wave'},{id:'pihu',pos:[1.05,0,4.0],rot:-6,expr:'smile',exprTo:'scared',exprAt:1.5,headTo:[-.1,0,.05],headAt:1.4}]},
  {at:'L2',set:'chaukhat',light:'raat',cam:{on:[0,4.4,0],size:10,ang:10,angTo:0,el:1,push:.62}},
  {at:'L2.3',set:'chaukhat',light:'raat',capTop:true,cam:{on:[-.4,.1,4.6],onTo:[1.2,.1,5.4],toAt:.9,toDur:1.5,size:6.4,ang:-8,angTo:8,el:46,push:.60},props:[...row(5),OLD]},
  {at:'L3',set:'chaukhat',light:'raat',cam:{on:'pihu',size:'cu',ang:16,push:.88},actors:[{id:'pihu',pos:[0,0,4.6],expr:'neutral',exprTo:'sad',exprAt:'L3.3',look:[.1,-.6],lookTo:[.25,.55],lookAt:.45,head:[.05,-.2,0],headTo:[.10,.10,.10],headAt:.35,pose:'hang',poseTo:'point',poseAt:.5}]},
  {at:'L4',set:'chaukhat',light:'diya',cam:{on:'dadi',size:'cu',ang:-16,el:-2,push:.88},setOpts:{open:.55},actors:[{id:'dadi',pos:[0,.35,1.6],expr:'smile',exprTo:'relieved',exprAt:'L4.5',look:[-.15,-.35],headTo:[-.05,-.12,-.10],headAt:.8,pose:'hang',poseTo:'stop',poseAt:'L4.4'}]},
  {at:'L5',set:'chaukhat',light:'raat',cam:{on:'pihu',size:3.2,ang:20,push:.86},actors:[{id:'pihu',pos:[0,0,4.6],expr:'sad',exprTo:'scared',exprAt:.9,look:[.2,.5],head:[.1,.08,-.06],headTo:[.05,.14,.04],pose:'chest'}]},
  {at:'L6',set:'chaukhat',light:'bhoot',setOpts:{open:.8},cam:{on:'dadi',size:'cu',ang:-8,angTo:4,el:-6,push:.66,rollTo:-4},actors:[{id:'dadi',pos:[0,.35,1.6],expr:'neutral',exprTo:'blank',exprAt:.7,look:[-.1,-.3],lookTo:[0,0],lookAt:.7,head:[-.12,-.1,0],headTo:[0,-.04,0],headAt:.6,noBlink:true,steady:true}]},
  {at:'L7',set:'chaukhat',light:'raat',cam:{on:'pihu',size:'ms',ang:-24,angTo:-10,el:4,push:.86},props:[{type:'lantern',id:'lt'}],actors:[{id:'pihu',pos:[-.6,0,7.4],rot:0,move:{to:[-.1,0,5.8],walk:true,dur:1.9},expr:'scared',look:[0,-.5],head:[0,-.15,0],pose:'lamp'}],
    do:({prop,char,t})=>{const h=char('pihu').handWorld(0);const l=prop('lt');l.position.copy(h);l.position.y-=.92;l.rotation.z=.08*Math.sin(t*5);}},
  {at:'L8a',set:'chaukhat',light:'raat',capTop:true,cam:{on:[-1.35,.1,3.8],size:4.6,ang:0,el:50,push:.95},props:row(5),
    do:c=>{const st=c.st,k=['L8a','L8b','L8c','L8d'].filter(x=>c.at(x)<=st+.02).length-1;const S=[[-1.35,3.8],[0,3.8],[1.35,3.8],[-1.35,5.55]];const p0=S[Math.max(0,k-1)],p1=S[k],q=c.ez((st-c.at(['L8a','L8b','L8c','L8d'][k]))/.22);const o=c.shot.cam.on;o[0]=c.lerp(p0[0],p1[0],q);o[2]=c.lerp(p0[1],p1[1],q);}},
  {at:'L8e',set:'chaukhat',light:'raat',capTop:true,cam:{on:[0,.1,5.5],onTo:[1.25,.1,4.7],toAt:.45,toDur:.5,size:5.4,ang:0,el:50,push:.88},props:[...row(5),{type:'nishaan',pos:[1.35,0,5.2]}]},
  {at:'L9',set:'chaukhat',light:'raat',cam:{on:'pihu',size:'cu',ang:-14,push:.80,hit:.05,rollTo:3},actors:[{id:'pihu',pos:[0,0,4.6],expr:'scared',exprTo:'shocked',exprAt:.05,look:[0,-.3],lookTo:[-.15,.5],lookAt:.12,head:[0,-.2,0],headTo:[-.05,.12,0],headAt:.05,headDur:.25,pose:'mouth',poseTo:'point',poseAt:'L9.1',tremble:1,tear:.5}]},
  {at:'L10',set:'chaukhat',light:'bhoot',setOpts:{open:1},cam:{on:'dadi',size:'full',ang:6,angTo:-3,el:-5,push:.60,dy:.2},actors:[{id:'dadi',pos:[0,.35,-1.2],move:{to:[0,.35,.3],dur:1.8},expr:'blank',exprTo:'smile',exprAt:.8,noBlink:true,steady:true,look:[0,-.1]}]},
  {at:'L11',set:'chaukhat',light:'bhoot',setOpts:{open:1},cam:{on:'dadi',size:'cu',ang:-10,el:-7,push:.84,rollTo:4},actors:[{id:'dadi',pos:[0,.35,1.2],expr:'smile',noBlink:true,steady:true,look:[-.05,-.15],head:[0,-.1,0],headTo:[0,.02,.22],headAt:.1,headDur:1.1}]},
  {at:'L11.3',set:'chaukhat',light:'raat',exposure:.78,capTop:true,cam:{on:[0,1.6,4.4],onTo:[0,.75,4.4],toDur:.7,size:4.2,ang:18,angTo:6,el:20,push:.70},props:[{type:'feet',pos:[0,0,4.4],o:{claws:true,skin:'#5a6488',payal:true,chappal:{base:'#15110f',strap:'#2a2522',sole:'#080606'},hem:{motif:'buti',base:'#f1e7d2',accent:'#cdb88e',border:'#a3122a'}}}]},
  {at:'L11.5+.62',set:'chaukhat',light:'bhoot',exposure:1.15,setOpts:{open:1},cam:{on:'dadi',size:3.3,ang:8,angTo:0,el:-4,push:.72,shake:.35,rollTo:-5},actors:[{id:'dadi',look2:GHOST(),pos:[0,.35,1.2],expr:'blank',exprTo:'evil',exprAt:.12,exprDur:.35,head:[.1,-.25,.1],headTo:[0,.0,-.12],headAt:.05}]},
  {at:'L12',set:'chaukhat',light:'raat',cam:{on:'pihu',size:2.9,ang:4,push:.84},actors:[{id:'pihu',pos:[0,0,4.6],expr:'shocked',exprTo:'cry',exprAt:1.5,look:[0,.05],lookTo:[.95,.0],lookAt:1.0,tear:true,tremble:1,shake:.5,pose:'scared'}]},
  {at:'L12.6+.32',set:'chaukhat',light:'laal',cam:{on:'pihu',size:6.4,ang:-8,angTo:2,el:-3,dy:1.05,push:.82},cutBlack:1.55,actors:[
    {id:'pihu',pos:[-.25,0,4.8],expr:'shocked',look:[.7,.3],tear:1,shake:1,pose:'scared',noBlink:true},
    {id:'dadi',look2:GHOST(),pos:[1.5,-.6,3.0],rot:-14,move:{to:[.42,.95,3.25],dur:.9},expr:'evil',head:[.1,-.1,.3],headTo:[-.25,-.15,.42],headAt:.3,pose:'reach',lean:.12}]}
 ],
 props:{nishaan:({THREE})=>{const g=new THREE.Group();const m=new THREE.MeshStandardMaterial({color:'#0c0a12',roughness:.08,transparent:true,opacity:.85});for(let i=0;i<4;i++){const s=i%2?1:-1;const sh=new THREE.Shape(new THREE.CatmullRomCurve3([[-.10,-.42],[.10,-.42],[.13,-.2],[.10,.0],[.19,.28],[.05,.42],[-.15,.36],[-.16,.1],[-.12,-.2]].map(p=>new THREE.Vector3(p[0]*s,p[1],0)),true).getPoints(40).map(p=>new THREE.Vector2(p.x,p.y)));const f=new THREE.Group();f.add(new THREE.Mesh(new THREE.ShapeGeometry(sh),m));for(let k=0;k<5;k++){const t=new THREE.Mesh(new THREE.CircleGeometry(.062-.007*k,14),m);t.position.set(s*(-.14+k*.078),.49-.02*k*k*.6,0);f.add(t);}f.rotation.x=-Math.PI/2;f.position.set(s*.26,.02,.5-i*.72);g.add(f);}return g;}}
};
function GHOST(){return{skin:'raakh',ghost:true,eyes:{size:1.08,iris:'#ffd23a',gap:.315,y:.10},nose:{len:.29,w:1.15},veins:true,fangs:true,claws:true,glasses:false,wide:true,jagged:true};}
