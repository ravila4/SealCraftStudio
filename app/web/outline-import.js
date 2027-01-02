/* Local outline tracing. The saved shape contains only bounded polygon coordinates. */
(function(root,factory){
 const api=factory(typeof module!=='undefined'?require('./model'):root.Seal);
 if(typeof module!=='undefined')module.exports=api;else root.OutlineImport=api;
})(globalThis,function(S){
'use strict';
const MAX_POINTS=S.MAX_CUSTOM_POINTS,MAX_SIDE=480,MAX_FILE=12*1024*1024;
const SEAL_SIDE=1600;
const sealScale=(w,h,svg)=>Math.min(svg?4:1,SEAL_SIDE/Math.max(w,h));
const fail=code=>{throw Error(code)};
const polygonArea=poly=>Math.abs(poly.reduce((sum,p,i)=>{const q=poly[(i+1)%poly.length];return sum+p[0]*q[1]-p[1]*q[0]},0))/2;

function foreground({width:w,height:h,data,svg=false},threshold){
 const edge=[],pad=svg?4:0;
 for(let x=pad;x<w-pad;x++)edge.push(pad*w+x,(h-pad-1)*w+x);
 for(let y=pad+1;y<h-pad-1;y++)edge.push(y*w+pad,y*w+w-pad-1);
 const transparent=edge.filter(i=>data[i*4+3]<32).length>edge.length/2;
 const median=k=>{const values=edge.map(i=>data[i*4+k]).sort((a,b)=>a-b);return values[Math.floor(values.length/2)]};
 const bg=[median(0),median(1),median(2)],mask=new Uint8Array(w*h);
 let maxContrast=0;
 for(let i=0;i<mask.length;i++){
  const j=i*4,a=data[j+3]/255,contrast=a*Math.max(Math.abs(bg[0]-data[j]),Math.abs(bg[1]-data[j+1]),Math.abs(bg[2]-data[j+2]));
  maxContrast=Math.max(maxContrast,contrast);
  if(transparent)mask[i]=Number(data[j+3]>=(threshold??128));
  else mask[i]=threshold==null?Math.round(contrast):Number(contrast>=threshold);
 }
 // On paper, use half the ink-to-paper contrast for seal scans. Outline
 // tracing supplies its own explicit threshold from the user.
 if(!transparent&&threshold==null){
  const cutoff=Math.max(40,Math.min(100,maxContrast/2));
  for(let i=0;i<mask.length;i++)mask[i]=Number(mask[i]>=cutoff);
 }
 // A solid SVG rectangle may fill its entire viewport.
 if(svg&&!transparent&&maxContrast<=2)for(let i=0;i<mask.length;i++)mask[i]=Number(data[i*4+3]>=(threshold??128));
 return mask;
}
function components(mask,w,h,visit){
 const queue=new Int32Array(mask.length);
 for(let i=0;i<mask.length;i++){
  if(!mask[i])continue;
  let head=0,tail=1;queue[0]=i;mask[i]=0;
  while(head<tail){
   const p=queue[head++],x=p%w,y=Math.floor(p/w);
   for(const q of [x?p-1:-1,x<w-1?p+1:-1,y?p-w:-1,y<h-1?p+w:-1]){
    if(q>=0&&mask[q]){mask[q]=0;queue[tail++]=q}
   }
  }
  visit(queue.subarray(0,tail));
 }
}
function largestComponent(mask,w,h){
 let best=[],second=0;
 components(mask,w,h,pixels=>{
  if(pixels.length>best.length){second=best.length;best=pixels.slice()}else second=Math.max(second,pixels.length);
 });
 if(best.length<24)fail('no-outline');
 if(second>=best.length*.18&&second>=24)fail('multiple');
 const component=new Uint8Array(w*h);for(const i of best)component[i]=1;
 return component;
}
function boundaries(mask,w,h){
 const stride=w+1,edges=new Map(),inside=(x,y)=>x>=0&&y>=0&&x<w&&y<h&&mask[y*w+x];
 let count=0;
 function edge(x,y,nx,ny){const a=y*stride+x,b=ny*stride+nx;const list=edges.get(a)||[];list.push(b);edges.set(a,list);if(++count>16000)fail('complex-outline')}
 for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(inside(x,y)){
  if(!inside(x,y-1))edge(x,y,x+1,y);
  if(!inside(x+1,y))edge(x+1,y,x+1,y+1);
  if(!inside(x,y+1))edge(x+1,y+1,x,y+1);
  if(!inside(x-1,y))edge(x,y+1,x,y);
 }
 const point=i=>[i%stride,Math.floor(i/stride)];
 const direction=(a,b)=>{const d=b-a;return d===1?0:d===stride?1:d===-1?2:3};
 const loops=[];
 while(edges.size){
  const first=edges.keys().next().value;let prev=null,current=first,loop=[];
  do{
   const list=edges.get(current);if(!list?.length||loop.length>count)fail('no-outline');
   loop.push(point(current));
   // Follow the right wall where diagonal pixels meet at a vertex.
   let index=0;
   if(prev!==null&&list.length>1){
    const incoming=direction(prev,current),turns=[1,0,3,2];
    index=list.map(b=>turns.indexOf((direction(current,b)-incoming+4)%4)).reduce((best,v,i,a)=>v<a[best]?i:best,0);
   }
   const next=list.splice(index,1)[0];if(!list.length)edges.delete(current);
   prev=current;current=next;
  }while(current!==first);
  loops.push(loop);
 }
 return loops;
}
function distance(p,a,b){
 const dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));
 return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);
}
function simplifyOpen(points,tolerance){
 const keep=new Set([0,points.length-1]),stack=[[0,points.length-1]];
 while(stack.length){
  const [a,b]=stack.pop();let max=tolerance,index=-1;
  for(let i=a+1;i<b;i++){const d=distance(points[i],points[a],points[b]);if(d>max){max=d;index=i}}
  if(index!==-1){keep.add(index);stack.push([a,index],[index,b])}
 }
 return points.filter((_,i)=>keep.has(i));
}
function normalize(loop){
 if(loop.length<3)fail('no-outline');
 const [l,t,r,b]=S.bounds(loop),w=r-l,h=b-t;
 if(Math.min(w,h)<8||Math.max(w,h)/Math.min(w,h)>10||polygonArea(loop)<w*h*.12)fail('no-outline');
 const scale=90/Math.max(w,h),cx=(l+r)/2,cy=(t+b)/2;
 const start=loop[0],opposite=loop.reduce((best,p,i)=>Math.hypot(p[0]-start[0],p[1]-start[1])>Math.hypot(loop[best][0]-start[0],loop[best][1]-start[1])?i:best,0);
 for(let tolerance=1;tolerance<=5;tolerance*=1.4){
  const points=[...simplifyOpen(loop.slice(0,opposite+1),tolerance).slice(0,-1),...simplifyOpen([...loop.slice(opposite),start],tolerance).slice(0,-1)]
   .map(([x,y])=>[+(50+(x-cx)*scale).toFixed(3),+(50+(y-cy)*scale).toFixed(3)]);
  if(S.validCustomOutline(points))return points;
 }
 fail('complex-outline');
}
function trace(image,threshold=65){
 const {width:w,height:h,data}=image;
 if(!Number.isInteger(w)||!Number.isInteger(h)||w<8||h<8||w>MAX_SIDE+8||h>MAX_SIDE+8||data?.length!==w*h*4||!Number.isFinite(threshold)||threshold<15||threshold>200)fail('invalid-image');
 const loops=boundaries(largestComponent(foreground(image,threshold),w,h),w,h);
 let best=[],largest=0;
 for(const loop of loops){
  const area=polygonArea(loop);
  if(area>largest){best=loop;largest=area}
 }
 return normalize(best);
}

const NS='http://www.w3.org/2000/svg';
const shapes=new Set(['g','path','polygon','polyline','rect','circle','ellipse','line']);
const presentation=new Set(['fill','stroke','fill-rule','stroke-linecap','stroke-linejoin','stroke-width','stroke-miterlimit','stroke-dasharray','stroke-dashoffset','opacity','fill-opacity','stroke-opacity']);
const geometry=new Set(['x','y','x1','y1','x2','y2','width','height','rx','ry','cx','cy','r','points','d','transform']);
const numeric=/^[-+\d.eE,\s]+$/;
function safeValue(key,value){
 if(value.length>(key==='d'?100000:4000))fail('unsupported-svg');
 if(key==='fill'||key==='stroke')return /^(?:#[\da-f]{3,8}|[a-z]+|rgba?\([\d.,%\s]+\))$/i.test(value);
 if(key==='fill-rule')return /^(nonzero|evenodd)$/.test(value);
 if(key==='stroke-linejoin')return /^(round|miter|bevel)$/.test(value);
 if(key==='stroke-linecap')return /^(round|butt|square)$/.test(value);
 if(key==='stroke-dasharray'&&value==='none')return true;
 if(key==='d'&&!/^[MLHVCSQTAZmlhvcsqtaz\d.eE,+\-\s]+$/.test(value))return false;
 if(key==='transform'&&!/^(?:(?:matrix|translate|scale|rotate|skewX|skewY)\([-+\d.eE,\s]+\)[,\s]*)+$/.test(value))return false;
 if(key!=='d'&&key!=='transform'&&!numeric.test(value))return false;
 return (value.match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?/gi)||[]).every(n=>Number.isFinite(+n)&&Math.abs(+n)<=1000000);
}
// Studio exports put the editable paths in a hidden layer. Rebuild just their
// geometry and run it through the same whitelist as any other seal. Never pass
// through the source document's masks, references or editor metadata.
function studioPaths(source){
 const nodes=source.querySelectorAll('*');
 if(nodes.length>2048)fail('unsupported-svg');
 const tags=new Set(['g','path','title','desc','metadata','defs','clipPath','mask','use','circle']);
 for(const node of [source,...nodes]){
  if(node!==source&&(node.namespaceURI!==NS||!tags.has(node.localName)))fail('unsupported-svg');
  for(const {localName:key,value} of node.attributes){
   if(/^on/i.test(key)||key==='href'&&!/^#seal-[\w-]+$/.test(value))fail('unsupported-svg');
  }
 }
 const svg=source.ownerDocument.createElementNS(NS,'svg');
 const layers=source.querySelectorAll('#seal-controls > g[data-position]');
 if(!layers.length||layers.length>12)fail('unsupported-svg');
 function append(path){
  if(!path)fail('unsupported-svg');
  const el=source.ownerDocument.createElementNS(NS,'path');
  for(const {name,value} of path.attributes){
   if(geometry.has(name)||presentation.has(name))el.setAttribute(name,value);
  }
  svg.append(el);
  return el;
 }
 const cut=layers[0].getAttribute('data-polarity')==='white';
 if(cut){
  append(source.querySelector('#seal-face-clip path')).setAttribute('fill','#a63027');
  const clearance=source.querySelector('#seal-field-clearance path[stroke]');
  if(clearance)append(clearance).setAttribute('stroke','white');
 }
 for(const layer of layers){
  if(layer.getAttribute('data-polarity')!==(cut?'white':'red'))fail('unsupported-svg');
  const path=layer.querySelector('path'),el=append(path);
  const transforms=[];
  for(let node=path;node!==layer;node=node.parentElement){
   if(node.hasAttribute('transform'))transforms.unshift(node.getAttribute('transform'));
  }
  if(transforms.length)el.setAttribute('transform',transforms.join(' '));
  el.setAttribute('aria-label',layer.getAttribute('data-character')||'');
  if(cut){
   if(el.getAttribute('fill')!=='none')el.setAttribute('fill','white');
   if(el.hasAttribute('stroke'))el.setAttribute('stroke','white');
  }
 }
 for(const path of source.querySelectorAll('#seal-border path,#seal-divider-x path,#seal-divider-y path'))append(path);
 return svg;
}
function safeSvg(text,seal=false){
 if(typeof text!=='string'||text.length>256000||/<!DOCTYPE|<!ENTITY/i.test(text))fail('unsupported-svg');
 const doc=new DOMParser().parseFromString(text,'image/svg+xml'),source=doc.documentElement;
 if(doc.querySelector('parsererror')||source.localName!=='svg'||source.namespaceURI!==NS)fail('unsupported-svg');
 const view=source.getAttribute('viewBox')?.trim().split(/[\s,]+/).map(Number);
 const length=k=>{const v=source.getAttribute(k)||'';return /^\d+(?:\.\d+)?(?:px)?$/.test(v)?parseFloat(v):NaN};
 const box=view||[0,0,length('width'),length('height')];
 if(box.length!==4||!box.every(n=>Number.isFinite(n)&&Math.abs(n)<=1000000)||box[2]<=0||box[3]<=0||Math.max(box[2],box[3])/Math.min(box[2],box[3])>10)fail('unsupported-svg');
 const clean=doc.implementation.createDocument(NS,'svg',null),root=clean.documentElement;
 const factor=seal?sealScale(box[2],box[3],false):MAX_SIDE/Math.max(box[2],box[3]);
 const width=Math.max(1,Math.round(box[2]*factor)),height=Math.max(1,Math.round(box[3]*factor));
 root.setAttribute('viewBox',box.join(' '));root.setAttribute('width',width);root.setAttribute('height',height);
 let count=0;
 function copy(node,target,isRoot=false){
  if(++count>512)fail('unsupported-svg');
  const styles=[];
  for(const attr of node.attributes){
   const key=attr.localName,value=attr.value.trim();
   if(attr.namespaceURI==='http://www.w3.org/2000/xmlns/'||key==='id'||isRoot&&['viewBox','width','height','version','preserveAspectRatio'].includes(key))continue;
   if(attr.namespaceURI)fail('unsupported-svg');
   if(seal&&key==='role'&&value==='img')continue;
   if(seal&&key==='aria-label'&&value.length<=64){target.setAttribute(key,value);continue}
   if(seal&&key==='vector-effect'&&value==='non-scaling-stroke'){target.setAttribute(key,value);continue}
   if(key==='style'){
    for(const decl of value.split(';').filter(x=>x.trim())){
     const [name,val,...rest]=decl.split(':').map(x=>x.trim());
     if(rest.length||!presentation.has(name)||!val||!safeValue(name,val))fail('unsupported-svg');
     styles.push([name,val]);
    }
   }else if((presentation.has(key)||!isRoot&&geometry.has(key))&&safeValue(key,value))target.setAttribute(key,value);
   else fail('unsupported-svg');
  }
  for(const [name,value] of styles)target.setAttribute(name,value);
  for(const child of node.children){
   if(child.namespaceURI===NS&&['title','desc','metadata'].includes(child.localName))continue;
   if(child.namespaceURI!==NS||!shapes.has(child.localName))fail('unsupported-svg');
   const el=clean.createElementNS(NS,child.localName);target.append(el);copy(child,el);
  }
 }
 const studio=seal&&source.querySelector('#seal-controls')&&source.querySelector('#seal-face');
 copy(studio?studioPaths(source):source,root,true);
 if(!root.children.length)fail('unsupported-svg');
 if(seal){
  // Canvas draws the SVG at the tracing resolution. Non-scaling strokes use
  // device pixels, so carry their intrinsic width into that viewport explicitly.
  const zoom=sealScale(width,height,true);
  for(const path of root.querySelectorAll('[vector-effect]')){
   const weight=Number(path.closest('[stroke-width]')?.getAttribute('stroke-width')||1);
   if(!Number.isFinite(weight)||weight<0||weight>SEAL_SIDE)fail('unsupported-svg');
   path.setAttribute('stroke-width',weight*zoom);
  }
 }
 const singleLayer=!!studio&&root.querySelectorAll('path[aria-label]').length===1;
 return {text:new XMLSerializer().serializeToString(clean),width,height,...(seal?{root,box,singleLayer}:{})};
}
function rasterHeader(bytes){
 const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),n=bytes.length;
 const string=(offset,len)=>String.fromCharCode(...bytes.subarray(offset,offset+len));
 function result(width,height,type){
  if(width<8||height<8||Math.max(width,height)>12000||width*height>24000000)fail('invalid-image');
  return {width,height,type};
 }
 if(n>=24&&[137,80,78,71,13,10,26,10].every((b,i)=>bytes[i]===b)&&v.getUint32(8)===13&&string(12,4)==='IHDR')
  return result(v.getUint32(16),v.getUint32(20),'image/png');
 if(n>=4&&bytes[0]===255&&bytes[1]===216){
  let offset=2;
  while(offset+4<=n&&bytes[offset++]===255){
   while(bytes[offset]===255)offset++;
   const marker=bytes[offset++];if(marker===0xda||marker===0xd9)break;
   if(offset+2>n)break;
   const length=v.getUint16(offset);if(length<2||offset+length>n)break;
   if([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker)&&length>=8)
    return result(v.getUint16(offset+5),v.getUint16(offset+3),'image/jpeg');
   offset+=length;
  }
 }
 if(n>=30&&string(0,4)==='RIFF'&&string(8,4)==='WEBP'){
  const kind=string(12,4),u24=i=>bytes[i]+bytes[i+1]*256+bytes[i+2]*65536;
  if(kind==='VP8X'&&!(bytes[20]&2))return result(1+u24(24),1+u24(27),'image/webp');
  if(kind==='VP8 '&&bytes[23]===157&&bytes[24]===1&&bytes[25]===42)return result(v.getUint16(26,true)&0x3fff,v.getUint16(28,true)&0x3fff,'image/webp');
  if(kind==='VP8L'&&bytes[20]===47){const bits=v.getUint32(21,true);return result(1+(bits&0x3fff),1+((bits>>>14)&0x3fff),'image/webp')}
 }
 fail('invalid-file');
}
async function locallyDecode(file,{seal=false}={}){
 if(!file||file.size<1||file.size>MAX_FILE)fail('invalid-file');
 const ext=file.name.split('.').pop().toLowerCase();
 let bitmap,svg=false,url=null,safe;
 try{
  if(ext==='svg'||file.type==='image/svg+xml'){
   safe=safeSvg(await file.text(),seal);svg=true;
   url=URL.createObjectURL(new Blob([safe.text],{type:'image/svg+xml'}));
   bitmap=new Image();bitmap.src=url;await bitmap.decode();
  }else{
   const header=rasterHeader(new Uint8Array(await file.arrayBuffer()));
   if(seal&&header.type!=='image/png')fail('invalid-file');
   bitmap=await createImageBitmap(new Blob([file],{type:header.type}));
  }
  const w=bitmap.width,h=bitmap.height;
  if(w<8||h<8||w*h>24000000)fail('invalid-image');
  const scale=seal?sealScale(w,h,svg):Math.min(1,MAX_SIDE/Math.max(w,h));
  const canvas=document.createElement('canvas'),pad=svg&&!seal?4:0;
  canvas.width=Math.max(1,Math.round(w*scale))+2*pad;canvas.height=Math.max(1,Math.round(h*scale))+2*pad;
  const ctx=canvas.getContext('2d',{willReadFrequently:true});ctx.drawImage(bitmap,pad,pad,canvas.width-2*pad,canvas.height-2*pad);
  const pixels=ctx.getImageData(0,0,canvas.width,canvas.height);
  pixels.svg=svg&&!seal;
  if(seal&&svg)pixels.vector=safe;
  return pixels;
 }finally{if(url)URL.revokeObjectURL(url);bitmap?.close?.()}
}
return {MAX_POINTS,MAX_FILE,trace,safeSvg,rasterHeader,locallyDecode,foreground,components,boundaries,simplifyOpen,polygonArea};
});
