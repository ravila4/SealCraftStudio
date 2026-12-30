/* Seeded vector damage for a printed impression. Shapes only remove ink in a mask. */
(function(root,factory){
 const api=factory();
 if(typeof module!=='undefined')module.exports=api;else root.SealWear=api;
})(globalThis,function(){
'use strict';
const defaults={intensity:0,edge:.6,chips:.45,cracks:.4};
const settings=s=>({...defaults,...s.wearEffects});
const fmt=x=>Number(x.toFixed(3));
function random(key){
 let h=2166136261;
 for(const c of key)h=Math.imul(h^c.charCodeAt(0),16777619);
 return ()=>{h=(h+0x6d2b79f5)|0;let t=Math.imul(h^(h>>>15),1|h);t=(t+Math.imul(t^(t>>>7),61|t))^t;return ((t^(t>>>14))>>>0)/4294967296};
}
function perimeter(poly){
 let length=0,area=0;
 const edges=poly.map((a,i)=>{
  const b=poly[(i+1)%poly.length],len=Math.hypot(b[0]-a[0],b[1]-a[1]);
  area+=a[0]*b[1]-b[0]*a[1];
  length+=len;
  return {a,b,len,end:length};
 }).filter(e=>e.len>0);
 return u=>{
  const distance=u*length,e=edges.find(x=>distance<x.end)||edges.at(-1),t=(distance-e.end+e.len)/e.len;
  const angle=Math.atan2(e.b[1]-e.a[1],e.b[0]-e.a[0]);
  return {at:[e.a[0]+t*(e.b[0]-e.a[0]),e.a[1]+t*(e.b[1]-e.a[1])],angle,inward:angle+(area>=0?1:-1)*Math.PI/2};
 };
}
function blob(rand,sides,radius,aspect){
 return Array.from({length:sides},(_,i)=>{
  const a=(i+rand()*.7)*2*Math.PI/sides,r=radius*(.55+.45*rand());
  return [Math.cos(a)*r*aspect,Math.sin(a)*r];
 });
}
function blobMarkup(kind,shape,at,angle,k){
 const c=Math.cos(angle)*k,s=Math.sin(angle)*k;
 const points=shape.map(([x,y])=>[fmt(at[0]+x*c-y*s),fmt(at[1]+x*s+y*c)]);
 return '<path data-wear-kind="'+kind+'" d="M'+points.map(p=>p.join(' ')).join('L')+'Z" fill="black"/>';
}
// Sample complete outline segments, including curves and counter edges. The
// samples locate damage; the underlying editable source path stays intact.
const anchorsCache=new WeakMap();
function pathAnchors(path){
 const tokens=path.match(/[MLCQZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:e[-+]?\d+)?/gi)||[];
 const points=[];let i=0,from=null,start=null;
 const point=()=>[Number(tokens[i++]),Number(tokens[i++])];
 while(i<tokens.length){
  const cmd=tokens[i++];
  if(cmd==='M'){from=start=point();points.push(from);continue}
  if(!from)return [];
  let end,controls=[];
  if(cmd==='Z')end=start;
  else if(cmd==='L')end=point();
  else if(cmd==='Q'){controls=[point()];end=point()}
  else if(cmd==='C'){controls=[point(),point()];end=point()}
  else return [];
  for(const t of [.25,.5,.75,1]){
   const u=1-t;
   points.push(from.map((x,j)=>controls.length===2?u*u*u*x+3*u*u*t*controls[0][j]+3*u*t*t*controls[1][j]+t*t*t*end[j]:controls.length===1?u*u*x+2*u*t*controls[0][j]+t*t*end[j]:u*x+t*end[j]));
  }
  from=end;
 }
 return points.filter(p=>p.every(Number.isFinite));
}
function occurrenceAnchors(region){
 const m=region.placement,p=region.position,g=region.glyph;
 if(!m.valid||!g?.localOutline)return [];
 let points;
 if(m.legacyLoops)points=m.legacyLoops.flat();
 else{
  const f=m.fontFit;if(!f)return [];
  if(m.contourPath)points=pathAnchors(m.contourPath).map(([x,y])=>[f.x+x*f.k,f.y+y*f.k]);
  else{
   const o=g.localOutline;
   if(!anchorsCache.has(o))anchorsCache.set(o,pathAnchors(o.svg.centeredPathD));
   const theta=p.rotation*Math.PI/180,c=Math.cos(theta),sn=Math.sin(theta),sx=f.k*(f.stretch??1);
   points=anchorsCache.get(o).map(([x,y])=>[f.x+x*sx*c-y*f.k*sn,f.y+x*sx*sn+y*f.k*c]);
  }
 }
 if(m.stretchMatrix){
  const [a,b,c,d,e,f]=m.stretchMatrix;
  points=points.map(([x,y])=>[a*x+c*y+e,b*x+d*y+f]);
 }
 return points;
}
function crackMarkup(rand,at,heading,k){
 const walk=(start,angle,n)=>{
  const points=[start];
  for(let j=0;j<n;j++){
   angle+=(rand()-.5)*.85;
   const step=1.2+rand()*2.3,[x,y]=points.at(-1);
   points.push([x+step*Math.cos(angle),y+step*Math.sin(angle)]);
  }
  return points;
 };
 const main=walk(at,heading,5+Math.floor(rand()*6)),fork=2+Math.floor(rand()*(main.length-3));
 const branch=walk(main[fork],heading+(rand()<.5?-1:1)*(.5+rand()*.7),3+Math.floor(rand()*3));
 const width=(.12+rand()*.25)*k;
 const path=points=>'<path data-wear-kind="cracks" d="M'+points.map(p=>p.map(fmt).join(' ')).join('L')+'" fill="none" stroke="black" stroke-width="'+fmt(width)+'" stroke-linecap="round" stroke-linejoin="round"/>';
 return path(main)+(rand()<.55?path(branch):'');
}
function build(s,scene){
 const cfg=settings(s),level=kind=>cfg.intensity*cfg[kind];
 if(!cfg.intensity||!['edge','chips','cracks'].some(kind=>level(kind)>0))return '';
 const grow=(kind,rank)=>level(kind)>rank ? .45+.55*(level(kind)-rank)/(1-rank) : 0;
 const sample=perimeter(scene.border.outer||scene.face),parts=[];
 // Each type and occurrence has a fixed random stream. Turning up another
 // effect does not reshuffle its positions or shapes.
 for(const kind of ['edge','chips']){
  if(!level(kind))continue;
  const rimRand=random(s.wearSeed+'/'+kind+'/rim'),count=kind==='edge'?72:14;
  for(let i=0;i<count;i++){
   const {at,angle}=sample(rimRand()),radius=kind==='edge'?.35+1.1*rimRand()**2:1.5+3.8*rimRand()**1.6;
   const shape=blob(rimRand,kind==='edge'?8:6,radius,1+rimRand()*.8),k=grow(kind,rimRand()*.95);
   if(k)parts.push(blobMarkup(kind,shape,at,angle,k));
  }
  for(const r of scene.regions){
   const anchors=occurrenceAnchors(r);if(!anchors.length)continue;
   const rand=random(s.wearSeed+'/'+kind+'/'+r.id),n=kind==='edge'?28:4;
   // Use the actual fitted occurrence scale so short inscriptions can have
   // stronger marks without obliterating a crowded small character.
   const b=r.placement.rect,size=Math.min(b[2]-b[0],b[3]-b[1]),scale=Math.max(.25,Math.min(1,size/25));
   for(let i=0;i<n;i++){
    const at=anchors[Math.floor(rand()*anchors.length)],angle=rand()*2*Math.PI;
    const radius=(kind==='edge'?.18+.7*rand()**2:.65+1.7*rand())*scale;
    const shape=blob(rand,kind==='edge'?8:6,radius,1+rand()*.6),k=grow(kind,rand()*.95);
    if(k)parts.push(blobMarkup(kind,shape,at,angle,k));
   }
  }
 }
 if(level('cracks')){
  const rand=random(s.wearSeed+'/cracks/rim');
  for(let i=0;i<8;i++){
   const {at,inward}=sample(rand()),heading=inward+(rand()-.5)*.8,k=grow('cracks',i/8*.95);
   // Draw all walks so the later cracks remain fixed as intensity rises.
   const mark=crackMarkup(rand,at,heading,k||1);
   if(k)parts.push(mark);
  }
 }
 return parts.join('');
}
return {settings,build};
});
