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

function rail(counts,length){
 let n=0;
 while(n<counts.length&&counts[n]>=length*.65)n++;
 return n;
}

// Prefer a rule that spans the face. A broad central gap can also separate forms.
function split(counts,length){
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
  if(width>=lettering*.09&&(!gap||width>gap.gap))gap={at,width:0,gap:width};
 }
 return gap;
}

// On an intaglio seal, the strokes are gaps in a continuous ink field.
// Exclude the paper outside the impression, including chips along its edges.
function cutouts(ink,w,h){
 const marks=new Uint8Array(ink.length);
 const minArea=Math.max(2,ink.length/100000);
 O.components(ink.map(pixel=>1-pixel),w,h,pixels=>{
  if(pixels.length<minArea)return;
  const [l,t,r,b]=extent(pixels,w);
  if(l===0||t===0||r===w||b===h)return;
  for(const i of pixels)marks[i]=1;
 });
 return marks.includes(1)?marks:null;
}

function candidate(mask,stride,box,frame){
 const [left,top,right,bottom]=box,w=right-left,h=bottom-top;
 const ink=new Uint8Array(w*h);
 for(let y=0;y<h;y++)ink.set(mask.subarray((y+top)*stride+left,(y+top)*stride+right),y*w);
 const cuts=frame&&frame.length>=ink.length*.6?cutouts(ink,w,h):null;
 let border=0,corner=0,insideWidth=w,insideHeight=h;
 if(cuts)ink.set(cuts);
 else if(frame){
  const [cols,rows]=projections(ink,w,h);
  const rails=[rail(cols,h),rail(cols.slice().reverse(),h),rail(rows,w),rail(rows.slice().reverse(),w)];
  if(!rails.every(n=>n>0&&n<Math.min(w,h)*.12))return null;
  border=rails.slice().sort((a,b)=>a-b)[1];
  corner=Math.max(0,ink.indexOf(1)-border/2);
  const [west,east,north,south]=rails;
  insideWidth-=west+east;insideHeight-=north+south;
  const radius=corner+border*1.5;
  for(const i of frame){
   const x=i%stride-left,y=Math.floor(i/stride)-top;
   const inCorner=Math.min(x,w-x)<radius&&Math.min(y,h-y)<radius;
   if(inCorner||x<west||x>=w-east||y<north||y>=h-south)ink[y*w+x]=0;
  }
 }
 const [innerCols,innerRows]=projections(ink,w,h);
 const vertical=split(innerCols,insideHeight),horizontal=split(innerRows,insideWidth);
 if(vertical?.width||horizontal?.width){
  for(let i=0;i<ink.length;i++){
   const onColumn=vertical?.width&&Math.abs(i%w+.5-vertical.at)<vertical.width/2;
   const onRow=horizontal?.width&&Math.abs(Math.floor(i/w)+.5-horizontal.at)<horizontal.width/2;
   if(onColumn||onRow)ink[i]=0;
  }
 }
 const layout=vertical?(horizontal?'quarter':'side'):(horizontal?'stack':'single');
 return {ink,box,w,h,border,corner,layout,intaglio:!!cuts,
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

function detectSeals(image,threshold=100){
 const {width,height,data}=image,mask=O.foreground(image,threshold),found=[];
 // A tightly cropped opaque border can cover all four edges of a transparent PNG.
 let transparent=0;
 for(let i=3;i<data.length;i+=4)if(data[i]<32)transparent++;
 if(transparent>width*height*.1){
  for(let i=0;i<mask.length;i++)mask[i]=Number(data[4*i+3]>=threshold);
 }
 let framed=false;
 O.components(mask.slice(),width,height,pixels=>{
  if(pixels.length<64)return;
  const box=extent(pixels,width);
  if(box[2]-box[0]<width*.1||box[3]-box[1]<height*.1)return;
  if(found.some(({box:[l,t,r,b]})=>box[0]>=l&&box[1]>=t&&box[2]<=r&&box[3]<=b))return;
  const seal=candidate(mask,width,box,pixels);
  if(!seal)return;
  framed=true;
  if(seal.ink.includes(1))found.push(seal);
 });
 if(!framed&&mask.includes(1))found.push(candidate(mask,width,[0,0,width,height],null));
 if(image.vector)for(const seal of found)seal.paths=vectorPaths(image,seal);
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
 const scale=90/(Math.max(w,h)-border);
 const width=S.clamp((w-border)*scale/90*100,70,100);
 const height=S.clamp((h-border)*scale/90*100,70,100);
 Object.assign(state,{layout,order:'colRTL',orderExplicit:true,splitX,splitY,
  gap:0,curveFit:0,weight:0,preset:'custom',wear:0,borderVariation:0,
  borderKind:border?'single':'none',border:S.clamp(border*scale,.2,3),
  dividerX:Math.min(3,dividerX*scale),dividerY:Math.min(3,dividerY*scale)});
 state.faceEdits.square={width,height,corner:S.clamp(corner/Math.min(w,h)*100,0,22)};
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
