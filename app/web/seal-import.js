/* Segment one seal at a time. Image coordinates use exclusive right and bottom edges. */
(function(root,factory){
 const api=typeof module!=='undefined'
  ?factory(require('./outline-import'),require('./model'),require('./creator'),require('./source-forms'))
  :factory(root.OutlineImport,root.Seal,root.Creator,root.SourceForms);
 if(typeof module!=='undefined')module.exports=api;else root.SealImport=api;
})(globalThis,function(O,S,C,A){
'use strict';

function extent(pixels,width){
 let left=width,top=Infinity,right=0,bottom=0;
 for(const i of pixels){
  const x=i%width,y=Math.floor(i/width);
  left=Math.min(left,x);right=Math.max(right,x+1);
  top=Math.min(top,y);bottom=Math.max(bottom,y+1);
 }
 return [left,top,right,bottom];
}

function projections(ink,w,h){
 const cols=new Uint16Array(w),rows=new Uint16Array(h);
 for(let i=0;i<ink.length;i++)if(ink[i]){
  cols[i%w]++;
  rows[Math.floor(i/w)]++;
 }
 return [cols,rows];
}

function rail(counts,length,worn,start=0){
 // A chipped edge may only reach full strength several pixels in.
 let n=start;
 while(n<counts.length&&counts[n]<length*(worn ? .48 : .65))n++;
 if(n-start>counts.length*(worn ? .08 : .035))return 0;
 while(n<counts.length&&counts[n]>=length*(worn ? .38 : .6))n++;
 return n;
}

// Prefer a rule that spans the face. A broad central gap can also separate forms.
function split(counts,length,irregular){
 // Rasterizing adjoining vector shapes can leave subpixel gaps at the joints.
 const size=counts.length,span=length-Math.floor(length*.005);
 const first=counts.findIndex(Boolean),last=counts.findLastIndex(Boolean);
 const lettering=last-first+1;
 let gap=null;
 for(let i=0;i<size*.68;i++){
  const full=counts[i]>=span;
  if(!full&&counts[i])continue;
  const start=i;
  while(i+1<size&&(full?counts[i+1]>=span:!counts[i+1]))i++;
  const width=i-start+1,at=(i+1+start)/2;
  if(at<size*.32||at>size*.68)continue;
  if(full&&width<=size*.06)return {at,width};
  if(full||start<=first||i>=last)continue;
  if(!irregular&&lettering<size*.6&&width<lettering*.2)continue;
  // Tight gutters in typeset seals are centred. Off-axis gaps can be radicals.
  const offset=Math.abs(at-size/2);
  const centered=offset<=Math.max(.5,size*.008,width*.15)&&width>=size*.028;
  // Broad or damaged rims leave less space for lettering and uneven columns.
  const narrow=irregular&&width>=Math.max(2,lettering*.015);
  const score=width-offset*.25;
  if((centered||narrow||width>=lettering*.09)&&(!gap||score>gap.score))gap={at,width:0,score};
 }
 return gap;
}

// On an intaglio seal, the strokes are gaps in a continuous ink field.
// Exclude the paper outside the impression, including chips along its edges.
function cutouts(ink,w,h){
 const marks=new Uint8Array(ink.length);
 const minArea=Math.max(3,ink.length/8000);
 O.components(ink.map(pixel=>1-pixel),w,h,pixels=>{
  if(pixels.length<minArea)return;
  const [l,t,r,b]=extent(pixels,w);
  if(l===0||t===0||r===w||b===h)return;
  for(const i of pixels)marks[i]=1;
 });
 return marks.includes(1)?marks:null;
}

function roundFace(ink,w,h){
 if(Math.abs(w-h)>.05*w||Math.min(w,h)<24)return false;
 // Sample the circumference and reject rectangular fields with ink outside it.
 for(let j=0;j<64;j++){
  const angle=j*Math.PI/32;
  const at=r=>ink[Math.floor((.5+r*Math.sin(angle))*h)*w+Math.floor((.5+r*Math.cos(angle))*w)];
  if(!at(.5-1/w))return false;
  if(Math.abs(Math.sin(angle))>.5&&Math.abs(Math.cos(angle))>.5&&at(.55))return false;
 }
 return true;
}

function candidate(mask,stride,box,frame,worn=false){
 const [left,top,right,bottom]=box,w=right-left,h=bottom-top;
 const ink=new Uint8Array(w*h);
 for(let y=0;y<h;y++)ink.set(mask.subarray((y+top)*stride+left,(y+top)*stride+right),y*w);
 const circle=!!frame&&roundFace(ink,w,h);
 let cuts=frame&&frame.length>=ink.length*(circle ? .45 : .6)?cutouts(ink,w,h):null;
 let border=0,corner=0,insideWidth=w,insideHeight=h,double=false;
 if(cuts)ink.set(cuts);
 else if(circle){
  border=Math.round(frame.length/(Math.PI*w));
  if(!border||border>w*.1)return null;
  for(const i of frame)ink[(Math.floor(i/stride)-top)*w+i%stride-left]=0;
  if(!ink.includes(1))return null;
 }
 else if(frame||worn){
  const [cols,rows]=projections(ink,w,h);
  const edges=[[cols,h],[cols.slice().reverse(),h],[rows,w],[rows.slice().reverse(),w]];
  let rails=edges.map(([counts,length])=>rail(counts,length,worn));
  if(!rails.every(n=>n>0&&n<Math.min(w,h)*(worn ? .2 : .12)))return null;
  // Four unrelated short strokes can also reach opposite sides of the ink box.
  if(worn&&edges.filter(([counts,length],i)=>counts.subarray(0,rails[i]).some(n=>n>=length*.7)).length<2)return null;
  border=rails.slice().sort((a,b)=>a-b)[1];
  const inset=ink.indexOf(1);
  corner=worn||inset>Math.min(w,h)*.2?0:Math.max(0,inset-border/2);
  const second=edges.map(([counts,length],i)=>rail(counts,length,false,rails[i]+1));
  double=second.every((n,i)=>n>rails[i]+1&&n<=rails[i]+Math.min(w,h)*.065);
  if(double)rails=second;
  const [west,east,north,south]=rails;
  insideWidth-=west+east;insideHeight-=north+south;
  const radius=Math.min(Math.min(w,h)*.16,corner+Math.max(...rails)*1.5);
  for(let i=0;i<ink.length;i++)if(ink[i]){
   const x=i%w,y=Math.floor(i/w);
   const inCorner=!worn&&corner&&Math.min(x,w-x)<radius&&Math.min(y,h-y)<radius;
   if(inCorner||x<west||x>=w-east||y<north||y>=h-south)ink[i]=0;
  }
  // On an uneven impression the average border width leaves isolated slivers.
  const fringe=Math.max(2,Math.min(w,h)*.04);
  O.components(ink.slice(),w,h,pixels=>{
   let touches=false;
   for(const i of pixels){
    const x=i%w,y=Math.floor(i/w);
    const distance=Math.min(x-west,w-east-1-x,y-north,h-south-1-y);
    if(distance>=fringe)return;
    if(!distance)touches=true;
   }
   if(touches)for(const i of pixels)ink[i]=0;
  });
  if(ink.reduce((a,b)=>a+b,0)>insideWidth*insideHeight*.4){
   const [cx,cy]=projections(ink,w,h);
   const full=(counts,length)=>counts.filter(n=>n>length*.85).length;
   if(full(cx,insideHeight)>insideWidth*.1&&full(cy,insideWidth)>insideHeight*.1){
    cuts=cutouts(ink,w,h);
    if(cuts)ink.set(cuts);
   }
  }
 }
 const [innerCols,innerRows]=projections(ink,w,h);
 const irregular=worn||border>=Math.min(w,h)*.04;
 const vertical=split(innerCols,insideHeight,irregular),horizontal=split(innerRows,insideWidth,irregular);
 if(vertical?.width||horizontal?.width){
  for(let i=0;i<ink.length;i++){
   const onColumn=vertical?.width&&Math.abs(i%w+.5-vertical.at)<vertical.width/2;
   const onRow=horizontal?.width&&Math.abs(Math.floor(i/w)+.5-horizontal.at)<horizontal.width/2;
   if(onColumn||onRow)ink[i]=0;
  }
 }
 const layout=vertical?(horizontal?'quarter':'side'):(horizontal?'stack':'single');
 return {ink,box,w,h,border,corner,layout,intaglio:!!cuts,double,circle,
  splitX:vertical?vertical.at/w:.5,splitY:horizontal?horizontal.at/h:.5,
  dividerX:vertical?.width||0,dividerY:horizontal?.width||0};
}

// Keep native curves only when their rendered ink accounts for a complete region.
// Other SVG constructs still use the same sanitized image and tracing as PNG.
function absolutePath(d,matrix){
 const tokens=d.match(/[MLHVQCZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:e[-+]?\d+)?/gi)||[];
 if(tokens.join('')!==d.replace(/[\s,]+/g,''))return '';
 const result=[];
 let x=0,y=0,i=0;
 const round=n=>Number(n.toFixed(4));
 while(i<tokens.length){
  const cmd=tokens[i++];
  if(!/^[MLHVQCZ]$/.test(cmd))return '';
  result.push(cmd==='H'||cmd==='V'?'L':cmd);
  if(cmd==='Z')continue;
  const count=cmd==='C'?3:cmd==='Q'?2:1;
  for(let j=0;j<count;j++){
   if(cmd!=='V')x=Number(tokens[i++]);
   if(cmd!=='H')y=Number(tokens[i++]);
   if(!Number.isFinite(x)||!Number.isFinite(y))return '';
   const point=matrix.transformPoint({x,y});
   result.push(round(point.x),round(point.y));
  }
 }
 return result.join(' ');
}

function vectorPaths(image,seal){
 const {root,box:[x,y,width,height]}=image.vector;
 const factor=Math.min(image.width/width,image.height/height);
 const base=new DOMMatrix().translate(-seal.box[0],-seal.box[1]).scale(factor).translate(-x,-y);
 const paths=[],groups=new Map();
 for(const node of root.querySelectorAll('path')){
  const chain=[];
  for(let parent=node;parent;parent=parent.parentElement)chain.unshift(parent);
  const attr=name=>node.closest('['+name+']')?.getAttribute(name);
  const matrix=base.scale(1);
  for(const element of chain){
   const transforms=element.transform?.baseVal;
   if(transforms?.numberOfItems)matrix.multiplySelf(transforms.consolidate().matrix);
  }
  const path=absolutePath(node.getAttribute('d')||'',matrix);
  if(!path)continue;
  let stroke=0;
  if(attr('stroke')&&attr('stroke')!=='none'){
   if(attr('fill')!=='none'||attr('stroke-linecap')!=='round')continue;
   const unit=node.hasAttribute('vector-effect')?1:Math.hypot(matrix.a,matrix.b);
   stroke=Number(attr('stroke-width')||1)*unit;
  }
  const label=attr('aria-label')||'';
  const candidate={path,stroke,label:Array.from(label).length===1?label:''};
  const group=node.closest('g[aria-label]');
  if(!group||!candidate.label){paths.push(candidate);continue}
  const prior=groups.get(group);
  if(!prior)groups.set(group,candidate);
  else if(stroke===prior.stroke)prior.path+=' '+path;
  else paths.push(candidate);
 }
 return [...groups.values(),...paths];
}

function matchVector(seal,part,[l,t,r,b]){
 const [left,top,right,bottom]=part.box;
 const width=right-left,height=bottom-top;
 const canvas=document.createElement('canvas');
 canvas.width=width;canvas.height=height;
 const ctx=canvas.getContext('2d',{willReadFrequently:true});
 ctx.translate(-left,-top);
 ctx.lineCap='round';ctx.lineJoin='round';
 for(const candidate of seal.paths){
  const {path,stroke}=candidate;
  const numbers=path.split(' ').map(Number).filter(Number.isFinite);
  // A compound path may paint exactly the expected ink within this crop
  // while also carrying the neighbouring character outside it.
  if(numbers.some((v,i)=>i%2?v<t||v>b:v<l||v>r))continue;
  if(numbers[0]<left-1||numbers[0]>right+1||numbers[1]<top-1||numbers[1]>bottom+1)continue;
  try{A.customGlyph({character:'?',path,stroke})}catch{continue}
  ctx.clearRect(left,top,width,height);
  if(stroke){ctx.lineWidth=stroke;ctx.stroke(new Path2D(path))}
  else ctx.fill(new Path2D(path),'evenodd');
  const data=ctx.getImageData(0,0,width,height).data;
  let total=0,diff=0;
  for(let i=0;i<width*height;i++){
   const original=seal.ink[(top+Math.floor(i/width))*seal.w+left+i%width];
   const source=data[i*4+3]>=128;
   if(original||source)total++;
   if(!!original!==source)diff++;
  }
  if(total&&diff/total<.06)return {...part,...candidate};
 }
 return part;
}

// The mask rounds a faint edge to a whole pixel. Measure coverage on both
// sides of the rim so a one-pixel rounding error doesn't move a second border.
function borderCoverage({data,width,height},{box:[l,t,r,b],border}){
 const samples=[];
 const alpha=(x,y)=>x<0||x>=width||y<0||y>=height?0:data[4*(y*width+x)+3]/255;
 for(const f of [.25,.5,.75]){
  const x=Math.floor(l+(r-l)*f),y=Math.floor(t+(b-t)*f);
  for(const at of [i=>alpha(l+i,y),i=>alpha(r-1-i,y),i=>alpha(x,t+i),i=>alpha(x,b-1-i)]){
   let sum=0;
   for(let i=-1;i<=border;i++)sum+=at(i);
   if(Math.abs(sum-border)<1)samples.push(sum);
  }
 }
 return samples.sort((a,b)=>a-b)[Math.floor(samples.length/2)]??border;
}

function detectSeals(image,threshold){
 const {width,height,data}=image,mask=O.foreground(image,threshold),found=[];
 // A tightly cropped opaque border can cover all four edges of a transparent PNG.
 let transparent=0,dark=0;
 const light=i=>Math.min(data[i],data[i+1],data[i+2])>220;
 for(let i=0;i<data.length;i+=4){
  if(data[i+3]<32)transparent++;
  else if(!light(i))dark++;
 }
 if(transparent>width*height*.1){
  const painted=dark>(mask.length-transparent)*.5;
  for(let i=0;i<mask.length;i++)mask[i]=Number(data[4*i+3]>=(threshold??128)&&(!painted||!light(4*i)));
 }
 if(!mask.includes(1))return [];
 const [cols,rows]=projections(mask,width,height);
 const inkBounds=[cols.findIndex(n=>n>height*.04),rows.findIndex(n=>n>width*.04),
  cols.findLastIndex(n=>n>height*.04)+1,rows.findLastIndex(n=>n>width*.04)+1];
 const [l,t,r,b]=inkBounds;
 let framedArea=0;
 O.components(mask.slice(),width,height,pixels=>{
  if(pixels.length<64)return;
  const box=extent(pixels,width);
  if(box[2]-box[0]<width*.1||box[3]-box[1]<height*.1)return;
  if(found.some(({box:[l,t,r,b]})=>box[0]>=l&&box[1]>=t&&box[2]<=r&&box[3]<=b))return;
  if((box[2]-box[0])*(box[3]-box[1])<(r-l)*(b-t)*.04)return;
  const seal=candidate(mask,width,box,pixels);
  if(!seal)return;
  framedArea+=seal.w*seal.h;
  if(seal.ink.includes(1))found.push(seal);
 });
 // A boxed radical or enclosed stroke can mimic a small complete seal.
 if(!framedArea||framedArea<(r-l)*(b-t)*.35){
  found.length=0;
  const worn=l>=0&&t>=0&&candidate(mask,width,inkBounds,null,true);
  const seal=worn||candidate(mask,width,[0,0,width,height],null);
  if(seal.ink.includes(1))found.push(seal);
 }
 for(const seal of found){
  if(transparent&&seal.border&&!seal.circle)seal.borderWidth=borderCoverage(image,seal);
  if(!image.vector)continue;
  seal.paths=vectorPaths(image,seal);
  if(image.vector.singleLayer&&!seal.dividerX&&!seal.dividerY)seal.layout='single';
 }
 return found;
}

function traceRegion(seal,[l,t,r,b]){
 const {ink,w}=seal,width=r-l,height=b-t;
 const region=new Uint8Array(width*height);
 for(let y=t;y<b;y++)region.set(ink.subarray(y*w+l,y*w+r),(y-t)*width);
 const contours=[];
 let left=r,top=b,right=l,bottom=t;
 for(const loop of O.boundaries(region,width,height)){
  if(O.polygonArea(loop)<2)continue;
  const points=O.simplifyOpen([...loop,loop[0]],.75).slice(0,-1);
  if(points.length<3||!O.polygonArea(points))continue;
  const coords=points.map(([x,y])=>{
   x+=l;y+=t;
   left=Math.min(x,left);right=Math.max(x,right);
   top=Math.min(y,top);bottom=Math.max(y,bottom);
   return x+' '+y;
  });
  contours.push('M'+coords.join('L')+'Z');
 }
 if(!contours.length)throw Error('empty-region');
 const part={box:[left,top,right,bottom],path:contours.join(''),stroke:0};
 return seal.paths?matchVector(seal,part,[l,t,r,b]):part;
}

function traceForms(seal,layout=seal.layout,splitX=seal.splitX,splitY=seal.splitY){
 const {w,h}=seal,x=Math.round(w*splitX),y=Math.round(h*splitY);
 const columns=['side','quarter'].includes(layout)?[[x,w],[0,x]]:[[0,w]];
 const rows=['stack','quarter'].includes(layout)?[[0,y],[y,h]]:[[0,h]];
 return columns.flatMap(([l,r])=>rows.map(([t,b])=>traceRegion(seal,[l,t,r,b])));
}


function compose(seal,parts,characters){
 const forms=parts.map(({path,stroke},i)=>A.customGlyph({character:characters[i],path,stroke}));
 const state=C.create([],characters.join(''));
 const {w,h,border,corner,layout,splitX,splitY,dividerX,dividerY}=seal;
 // With no physical rim, a padded page already includes the editor's 5% margins.
 const padded=!border&&!seal.intaglio&&parts.every(({box:[l,t,r,b]})=>
  l>=w*.05&&r<=w*.95&&t>=h*.05&&b<=h*.95);
 const scale=(padded?100:90)/(Math.max(w,h)-border);
 const width=S.clamp((w-border)*scale/90*100,70,100);
 const height=S.clamp((h-border)*scale/90*100,70,100);
 Object.assign(state,{layout,order:'colRTL',orderExplicit:true,splitX,splitY,
  gap:0,curveFit:0,weight:0,preset:'custom',wear:0,borderVariation:0,
  borderKind:seal.double?'double':border?'single':'none',border:S.clamp((seal.borderWidth??border)*scale,.2,3),
  dividerX:Math.min(3,dividerX*scale),dividerY:Math.min(3,dividerY*scale)});
 if(seal.circle)state.shape='circle';
 else state.faceEdits.square={width,height,corner:S.clamp(corner/Math.min(w,h)*100,0,22)};
 if(seal.intaglio)C.setPolarity(state,'white');
 state.positions.forEach((p,i)=>{
  C.assign(p,forms[i],false);
  p.scale=1;
 });
 // Translate the source coordinates into the editor's existing size and offset controls.
 for(const region of C.scene(state,forms).regions){
  const {position,placement,glyph,poly}=region,fit=placement.fontFit;
  if(!fit?.valid)throw Error('empty-region');
  const [cx,cy]=glyph.localOutline.svg.center,[l,t,r,b]=S.bounds(poly);
  position.scale=S.clamp(scale/fit.k,.45,1.3);
  position.dx=S.clamp((50+(cx-w/2)*scale-fit.x)*3/(r-l),-1,1);
  position.dy=S.clamp((50+(cy-h/2)*scale-fit.y)*3/(b-t),-1,1);
 }
 return {state,forms};
}

return {detectSeals,traceForms,compose,decode:file=>O.locallyDecode(file,{seal:true})};
});
