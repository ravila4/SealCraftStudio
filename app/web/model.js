/* Pure model and SVG geometry; no DOM, network, or data mutation. */
(function(root,factory){const m=factory();if(typeof module!=='undefined')module.exports=m;else root.Seal=m})(globalThis,function(){
const clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const ellipse=(rx,ry)=>Array.from({length:96},(_,i)=>[50+rx*Math.cos(i*Math.PI/48),50+ry*Math.sin(i*Math.PI/48)]);
// The HKUST item records a two-lobed impression with marks in both lobes.
// This geometric interpretation does not trace or measure the source specimen.
// Each cubic is monotone in y and stays on its own side of the centreline.
function gourdOutline(p){
 const t=5,b=95,w=p.waist,u=p.upper,l=p.lower,n=p.neck;
 const uy=t+(w-t)*.49,ly=w+(b-w)*.53;
 const points=[[50,t]];
 function cubic(a,c,d){const q=points.at(-1);for(let j=1;j<=10;j++){const v=j/10,k=1-v;points.push([0,1].map(i=>k*k*k*q[i]+3*k*k*v*a[i]+3*k*v*v*c[i]+v*v*v*d[i]));}}
 cubic([50+u*.59,t],[50+u,uy-(uy-t)*.55],[50+u,uy]);
 cubic([50+u,uy+(w-uy)*.53],[50+n,w-(w-uy)*.35],[50+n,w]);
 cubic([50+n,w+(ly-w)*.36],[50+l,ly-(ly-w)*.55],[50+l,ly]);
 cubic([50+l,ly+(b-ly)*.55],[50+l*.58,b],[50,b]);
 return [...points,...points.slice(1,-1).reverse().map(([x,y])=>[100-x,y])];
}
// Original procedural smooth fish: monotone nose-to-neck body, rounded
// tail tip and concave fork. Samples are bounded polygon geometry shared
// by fitting, clip and preview, not a traced historic specimen.
function fishOutline(p){
 const span=p.tailBase-4,h=p.body/100,x=f=>4+span*f,y=f=>50-f*h,tip=50-p.fan,neck=p.tailBase;
 const upper=[[4,50]];function cubic(a,b,z,n=12){const start=upper.at(-1);for(let i=1;i<=n;i++){const t=i/n,u=1-t;upper.push([0,1].map(k=>u*u*u*start[k]+3*u*u*t*a[k]+3*u*t*t*b[k]+t*t*t*z[k]))}}
 cubic([x(.04),y(13)],[x(.23),y(31)],[x(.46),y(31)]);
 cubic([x(.68),y(31)],[x(.88),y(22)],[neck,y(10)]);
 cubic([neck+4,y(12)],[88,tip+4],[92,tip+1]);
 cubic([94,tip],[94,tip+1],[94,tip+3],6);
 cubic([93,tip+11],[88,44],[87,50]);
 return [...upper,...upper.slice(1,-1).reverse().map(([a,b])=>[a,100-b])];
}
const SHAPES=['square','rectangle','circle','oval','gourd','fish','hex'];
const faceFields={
 width:{min:70,max:100,initial:100,unit:'%'},height:{min:70,max:100,initial:100,unit:'%'},
 upper:{min:24,max:41,initial:30},lower:{min:24,max:42,initial:39},neck:{min:9,max:20,initial:13},waist:{min:39,max:54,initial:46},
 body:{min:75,max:115,initial:110,unit:'%'},tailBase:{min:65,max:77,initial:73},fan:{min:19,max:39,initial:28},
 length:{min:70,max:100,initial:100,unit:'%'},ratio:{min:32,max:92,initial:60,unit:'%'},corner:{min:0,max:22,initial:8,unit:'%'}
};
function faceKeys(shape){if(shape==='rectangle')return ['length','ratio','corner'];return ['width','height',...(shape==='square'?['corner']:shape==='gourd'?['upper','lower','neck','waist']:shape==='fish'?['body','tailBase','fan']:[])];}
// Orientation is a separate preset with its own saved proportions. Starting
// values are design choices informed by the two inspected impressions, not measurements.
const rectangleOrientation=s=>s.dimensions&&s.dimensions.width!==s.dimensions.height?(s.dimensions.width>s.dimensions.height?'landscape':'portrait'):s.rectOrientation==='landscape'?'landscape':'portrait';
function setRectangleOrientation(s,orientation){
 if(!['portrait','landscape'].includes(orientation))return false;
 if(rectangleOrientation(s)===orientation)return false;s.rectOrientation=orientation;return true;
}
function faceKey(s,shape=s.shape){return shape==='rectangle'?'rectangle:'+rectangleOrientation(s):shape;}
function hasFaceEdits(s){return !!s.faceEdits?.[faceKey(s)]}
function defaultFace(shape,orientation){const p=Object.fromEntries(faceKeys(shape).map(k=>[k,faceFields[k].initial]));if(shape==='square')p.corner=0;if(shape==='rectangle'&&orientation==='landscape'){p.ratio=72;p.corner=6}return p;}
function faceParams(s,shape=s.shape){return {...defaultFace(shape,rectangleOrientation(s)),...s.faceEdits?.[faceKey(s,shape)]};}
function roundedBox(w,h,corner){
 const l=50-w/2,r=50+w/2,t=50-h/2,b=50+h/2,radius=Math.min(w,h)*corner/100,poly=[];
 if(radius===0)poly.push([l,t],[r,t],[r,b],[l,b]);
 else for(const [cx,cy,angle] of [[r-radius,t+radius,-90],[r-radius,b-radius,0],[l+radius,b-radius,90],[l+radius,t+radius,180]]){
  for(let i=0;i<=8;i++){const a=(angle+i*90/8)*Math.PI/180;poly.push([cx+radius*Math.cos(a),cy+radius*Math.sin(a)])}
 }
 return {poly,radius};
}
function rectangleGeometry(s,p){
 const orientation=rectangleOrientation(s),long=90*p.length/100,short=long*p.ratio/100;
 const w=orientation==='portrait'?short:long,h=orientation==='portrait'?long:short,r=50+w/2,b=50+h/2;
 const {poly,radius}=roundedBox(w,h,p.corner);
 const handles=orientation==='portrait'?[{key:'ratio',point:[r,50]},{key:'length',point:[50,b]}]:[{key:'length',point:[r,50]},{key:'ratio',point:[50,b]}];
 return {poly,params:p,orientation,width:w,height:h,radius,handles};
}
function transformFace([x,y],p){return [50+(x-50)*p.width/100,50+(y-50)*p.height/100];}
function rawFaceGeometry(s,shape=s.shape){
 const p=faceParams(s,shape);if(shape==='rectangle')return rectangleGeometry(s,p);if(shape==='custom')return {poly:s.customOutline.map(q=>transformFace(q,p)),params:p,handles:[]};const base=shape==='square'?[[5,5],[95,5],[95,95],[5,95]]:shape==='circle'?ellipse(45,45):shape==='oval'?ellipse(34,45):shape==='gourd'?gourdOutline(p):shape==='fish'?fishOutline(p):[[27,5],[73,5],[96,50],[73,95],[27,95],[4,50]];
 const poly=shape==='square'?roundedBox(90*p.width/100,90*p.height/100,p.corner).poly:base.map(q=>transformFace(q,p));
 // Handle locations are in face coordinates. Native sliders expose every
 // parameter; handles only move the named profile feature, not glyphs.
 const handles=shape==='gourd'?[
 {key:'upper',point:[50+p.upper,5+(p.waist-5)*.49]},
 {key:'neck',point:[50+p.neck,p.waist]},
 {key:'lower',point:[50+p.lower,p.waist+(95-p.waist)*.53]}
 ]:shape==='fish'?[
 {key:'body',point:[4+43*(p.tailBase-4)/69,50-31*p.body/100]},
 {key:'tailBase',point:[p.tailBase,50-10*p.body/100]},
 {key:'fan',point:[94,50-p.fan]}
 ]:[];
 return {poly,params:p,waist:transformFace([50,p.waist??50],p)[1],fishCut:transformFace([p.tailBase??73,50],p)[0],handles:handles.map(h=>({...h,point:transformFace(h.point,p)}))};
}
// Physical dimensions describe the SVG page and nominal seal footprint.
function validDimensions(width,height){
 return [width,height].every(n=>Number.isFinite(n)&&n>=1&&n<=500)&&Math.max(width,height)/Math.min(width,height)<=10;
}
function dimensionFrame(s){
 if(!s.dimensions)return null;
 const {width,height}=s.dimensions,scale=90/Math.max(width,height),w=width*scale,h=height*scale;
 return [50-w/2,50-h/2,w,h];
}
function faceGeometry(s,shape=s.shape){
 const g=rawFaceGeometry(s,shape),frame=dimensionFrame(s);
 if(!frame)return g;
 const [l,t,r,b]=bounds(g.poly),pad=s.borderKind==='none'?0:(s.border??1.6)/2+.42;
 const w=frame[2]-2*pad,h=frame[3]-2*pad,sx=w/(r-l),sy=h/(b-t);
 const tx=x=>frame[0]+pad+(x-l)*sx,ty=y=>frame[1]+pad+(y-t)*sy;
 return {...g,poly:shape==='square'?roundedBox(w,h,g.params.corner).poly:g.poly.map(([x,y])=>[tx(x),ty(y)]),width:w,height:h,
  ...(g.waist!==undefined?{waist:ty(g.waist)}:{}),...(g.fishCut!==undefined?{fishCut:tx(g.fishCut)}:{}),
  params:{...g.params,...(g.params.width!==undefined?{width:g.params.width*sx,height:g.params.height*sy}:{})},
  handles:g.handles.map(h=>({...h,point:[tx(h.point[0]),ty(h.point[1])]}))};
}
function setDimensions(s,width,height){
 if(!validDimensions(width,height))return {ok:false,reason:'range'};
 const dimensions={width,height},candidate={...s,dimensions};
 const reason=validateFace(faceGeometry(candidate).poly);
 if(reason)return {ok:false,reason};
 const changed=s.dimensions?.width!==width||s.dimensions?.height!==height;
 if(changed)s.dimensions=dimensions;
 return {ok:true,changed};
}
function faceHandlePatch(s,key,x,y){
 const p=faceParams(s);
 if(s.shape==='rectangle'){
  const portrait=rectangleOrientation(s)==='portrait',long=portrait?y:x,short=portrait?x:y;
  if(key==='length')return {length:Math.round((long-50)*200/90)};
  if(key==='ratio')return {ratio:Math.round((short-50)*200/(90*p.length/100))};
  return {};
 }
 const u=50+(x-50)*100/p.width,v=50+(y-50)*100/p.height,round=Math.round;
 if(s.shape==='gourd'){
  if(key==='upper'||key==='lower')return {[key]:round(u-50)};
  if(key==='neck')return {neck:round(u-50),waist:round(v)};
 }
 if(s.shape==='fish'){
  if(key==='body')return {body:round((50-v)*100/31)};
  if(key==='tailBase')return {tailBase:round(u)};
  if(key==='fan')return {fan:round(50-v)};
 }
 return {};
}
// Validate actual rendered contour (not merely the control values).
// Reject contacts, crossing non-neighbour edges, degeneracy and frame clipping.
function validateFace(poly){
 if(!Array.isArray(poly)||poly.length<3||poly.some(q=>!Array.isArray(q)||q.length!==2||q.some(v=>!Number.isFinite(v))))return 'invalid';
 if(poly.some(q=>q.some(v=>v<2||v>98)))return 'frame';
 const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
 const on=(a,b,c)=>Math.abs(cross(a,b,c))<1e-7&&c.every((v,k)=>v>=Math.min(a[k],b[k])-1e-7&&v<=Math.max(a[k],b[k])+1e-7);
 function intersects(a,b,c,d){const x=cross(a,b,c),y=cross(a,b,d),z=cross(c,d,a),w=cross(c,d,b);return x*y<0&&z*w<0||on(a,b,c)||on(a,b,d)||on(c,d,a)||on(c,d,b)}
 for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length];if(Math.hypot(a[0]-b[0],a[1]-b[1])<1e-7)return 'invalid';
  for(let j=i+2;j<poly.length;j++){if(i===0&&j===poly.length-1)continue;if(intersects(a,b,poly[j],poly[(j+1)%poly.length]))return 'crossing'}
 }
 return area(poly)>1?null:'invalid';
}
const MAX_CUSTOM_POINTS=192;
function validCustomOutline(poly){
 return Array.isArray(poly)&&poly.length<=MAX_CUSTOM_POINTS&&validateFace(poly)===null;
}
function setFace(s,patch){
 const params=faceParams(s),keys=faceKeys(s.shape);
 for(const [k,v] of Object.entries(patch)){const f=faceFields[k];if(!keys.includes(k)||!Number.isFinite(v)||v<f.min||v>f.max)return {ok:false,reason:'range'};params[k]=v}
 const candidate={...s,faceEdits:{...s.faceEdits,[faceKey(s)]:params}};
 const reason=validateFace(faceGeometry(candidate).poly);
 if(reason)return {ok:false,reason};
 const changed=keys.some(k=>params[k]!==faceParams(s)[k]);
 if(changed)s.faceEdits=candidate.faceEdits;
 return {ok:true,changed};
}
function resetFace(s){if(!hasFaceEdits(s))return false;const edits={...s.faceEdits};delete edits[faceKey(s)];s.faceEdits=edits;return true}
const faces=Object.fromEntries(SHAPES.map(shape=>[shape,faceGeometry({shape}).poly]));
const modes=n=>n===1?['single']:n===2?['side','stack']:n===3?['asym','asymTop','columns']:n===4?['quarter','columns','stack']:['grid','wide','tall'];
// The extra composition is specific to the circular eight-position face.
const paired=s=>s.shape==='circle'&&s.positions.length===8&&s.layout==='paired';
const contourModes=s=>['circle','oval','gourd'].includes(s.shape)&&[2,4,8].includes(s.positions.length)?['embrace','flow']:[];
const availableModes=s=>[...contourModes(s),...modes(s.positions.length),...(s.shape==='circle'&&s.positions.length===8?['paired']:[])];
// Keep both saved two-lobe variants readable, but offer only one equivalent
// contour arrangement at a time. A reopened offset design retains its card.
const selectableModes=s=>availableModes(s).filter(layout=>
 s.shape!=='gourd'||s.positions.length!==2||layout!==(s.layout==='flow'?'embrace':'flow'));
const effectiveLayout=s=>s.layout==='paired'&&!paired(s)?'wide':s.layout;
function tokens(s){
 const out=[];for(const c of s){if(/\s/u.test(c))continue;if(/[\uFE00-\uFE0F\u{E0100}-\u{E01EF}]/u.test(c)){if(!out.length)throw Error('selector');out[out.length-1]+=c}else out.push(c)}
 if(!out.length||out.length>12)throw Error('length');return out;
}
// Word separators are inscription data, not engraved positions. Automatic
// left-to-right order applies to Latin letters, digits and basic punctuation.
const inscriptionText=s=>s.inscriptionText??s.positions.map(p=>p.char).join('');
const latinText=text=>/\p{Script=Latin}/u.test(text)&&/^[\p{Script=Latin}\p{M}0-9\s.,'’\-]+$/u.test(text);
const suggestedOrder=text=>latinText(text)?'rowLTR':'colRTL';
function wordRows(s){const text=inscriptionText(s);if(s.order==='colRTL'||!latinText(text)||!['circle','oval','square','rectangle'].includes(s.shape))return null;const words=text.trim().split(/\s+/u);if(words.length<2||words.length>4)return null;const counts=words.map(w=>tokens(w).length);return counts.every(k=>k<=5)&&counts.reduce((a,b)=>a+b,0)===s.positions.length?counts:null;}
function create(text='王安'){
 const s={shape:'square',rectOrientation:'portrait',faceEdits:{},layout:'side',order:'colRTL',orderExplicit:false,inscriptionText:text,splitX:.5,splitY:.5,gap:1,border:1.6,curveFit:.85,borderVariation:0,borderSeed:1,guides:true,positions:[],next:1,active:null};
 return inscription(s,text);
}
// A match is identity, not merely an index. Ordered edit alignment preserves
// contextual anchors; if characters have been reordered beyond the LCS,
// literal matching preserves all unique occurrences and asks about repeats.
function feasible(plan,chosen){
 const a=plan.old,b=plan.tokens,n=a.length,m=b.length;
 if(plan.mode==='literal'){
  const used=new Set();
  for(const [j,id] of Object.entries(chosen)){
   if(id===null)continue;const q=a.find(p=>p.id===id);
   if(!q||q.char!==b[j]||used.has(id))return false;used.add(id);
  }
  for(const c of new Set(b)){
   const old=a.filter(p=>p.char===c),js=b.map((x,j)=>x===c?j:-1).filter(j=>j>=0),target=Math.min(old.length,js.length);
   const assigned=js.filter(j=>Object.hasOwn(chosen,j)&&chosen[j]!==null).length,unset=js.filter(j=>!Object.hasOwn(chosen,j)).length;
   if(assigned>target||assigned+Math.min(unset,old.length-assigned)<target)return false;
  }return true;
 }
 // Constrained LCS. A specified existing id must be matched; null must be
 // skipped. Unspecified slots can use any match that still reaches max reuse.
 const d=Array.from({length:n+1},()=>Array(m+1).fill(-Infinity));d[n][m]=0;
 for(let i=n;i>=0;i--)for(let j=m;j>=0;j--){
  if(i===n&&j===m)continue;let best=-Infinity;
  if(i<n)best=Math.max(best,d[i+1][j]);
  if(j<m&&(!Object.hasOwn(chosen,j)||chosen[j]===null))best=Math.max(best,d[i][j+1]);
  if(i<n&&j<m&&a[i].char===b[j]&&(!Object.hasOwn(chosen,j)||chosen[j]===a[i].id))best=Math.max(best,1+d[i+1][j+1]);
  d[i][j]=best;
 }return d[0][0]===plan.target;
}
function planInscription(s,text){
 if(typeof text!=='string'||text.length>64)throw Error('length');const ts=tokens(text),old=s.positions.map(({id,char})=>({id,char})),n=old.length,m=ts.length;
 const d=Array.from({length:n+1},()=>Array(m+1).fill(0));
 for(let i=n-1;i>=0;i--)for(let j=m-1;j>=0;j--)d[i][j]=old[i].char===ts[j]?1+d[i+1][j+1]:Math.max(d[i+1][j],d[i][j+1]);
 const target=[...new Set(ts)].reduce((sum,c)=>sum+Math.min(old.filter(p=>p.char===c).length,ts.filter(x=>x===c).length),0);
 const plan={old,tokens:ts,text,target,mode:d[0][0]===target?'ordered':'literal',forced:{},options:[],ambiguous:[]};
 for(let j=0;j<m;j++){
  const choices=[...old.filter(p=>p.char===ts[j]).map(p=>p.id),null].filter(id=>feasible(plan,{[j]:id}));
  plan.options.push(choices);
  if(choices.length===1)plan.forced[j]=choices[0];else plan.ambiguous.push(j);
 }
 return plan;
}
function matchOptions(plan,chosen,j){
 const rest={...plan.forced,...chosen};delete rest[j];
 return plan.options[j].filter(id=>feasible(plan,{...rest,[j]:id}));
}
function overrideWeight(p){
 const defaultScale=p.autoForm===undefined?.9:.94;
 return Number(!!p.nodes||Object.keys(p.variantNodes||{}).length>0)*8+Number(p.variant!=='balanced')*3+Number(p.scale!==defaultScale||p.rotation!==0||p.dx!==0||p.dy!==0||p.lobeFill!=null)*3+Number(p.autoForm===false||!!p.pendingFont)*4+Number(p.polarity!=='red')*2+Number(!!p.glyph);
}
// A suggestion, not silent identity resolution. Favor edited old instances
// where a deletion makes retention choices necessary; preserve maximum reuse.
function suggestMatches(plan,chosen={},positions=[]){
 const map={...plan.forced,...chosen};
 if(!feasible(plan,map))return null;
 const used=()=>new Set(Object.values(map).filter(x=>x!==null));
 const ranked=plan.old.map((p,i)=>({id:p.id,i,weight:overrideWeight(positions.find(q=>q.id===p.id)||{variant:'balanced',scale:.9,rotation:0,dx:0,dy:0,polarity:'red'})})).sort((a,b)=>b.weight-a.weight||a.i-b.i);
 for(const q of ranked){
  if(q.weight<=1||used().has(q.id))continue;
  const js=plan.ambiguous.filter(j=>!Object.hasOwn(map,j)&&plan.options[j].includes(q.id)).sort((a,b)=>Math.abs(a-q.i)-Math.abs(b-q.i)||a-b);
  for(const j of js)if(feasible(plan,{...map,[j]:q.id})){map[j]=q.id;break}
 }
 for(let j=0;j<plan.tokens.length;j++)if(!Object.hasOwn(map,j)){
  const opts=plan.options[j].slice().sort((a,b)=>a===null?1:b===null?-1:Math.abs(plan.old.findIndex(q=>q.id===a)-j)-Math.abs(plan.old.findIndex(q=>q.id===b)-j));
  const id=opts.find(id=>feasible(plan,{...map,[j]:id}));if(id===undefined)return null;map[j]=id;
 }
 return map;
}
function newFormProposals(s,plan,map,gs){
 const out={},kept=plan.tokens.map((x,j)=>position(s,map[j])).filter(Boolean);
 for(let j=0;j<plan.tokens.length;j++)if(map[j]===null){
  const character=plan.tokens[j],eligible=g=>g.character===character&&g.record.fields['Reading status']==='source_label';
  const prior=kept.find(p=>p.char===character&&gs.some(g=>g.id===p.glyph&&eligible(g)));
  const g=prior?gs.find(g=>g.id===prior.glyph):gs.find(eligible);
  if(g)out[j]={glyph:g.id,variant:prior?.variant||'balanced',fromId:prior?.id||null};
 }
 return out;
}
function applyWithNewForms(s,plan,chosen,gs,fillNew=false){
 const map={...plan.forced,...chosen},proposals=fillNew?newFormProposals(s,plan,map,gs):{};
 applyInscription(s,plan,chosen);
 for(const [j,q] of Object.entries(proposals)){const p=s.positions[j];p.glyph=q.glyph;p.variant=q.variant;}
 return {state:s,filled:Object.keys(proposals).length};
}
function applyInscription(s,plan,chosen={}){
 if(JSON.stringify(s.positions.map(({id,char})=>({id,char})))!==JSON.stringify(plan.old))throw Error('stale text plan');
 const map={...plan.forced,...chosen};
 if(plan.tokens.some((x,j)=>!Object.hasOwn(map,j)||!plan.options[j].includes(map[j]))||!feasible(plan,map))throw Error('resolve matches');
 const byId=new Map(s.positions.map(p=>[p.id,p]));
 const prevActive=s.active;
 s.positions=plan.tokens.map((c,i)=>map[i]!==null?byId.get(map[i]):{id:'p'+s.next++,char:c,glyph:null,variant:'balanced',nodes:null,variantNodes:{},polarity:'red',scale:.9,rotation:0,dx:0,dy:0});
 s.inscriptionText=plan.text??plan.tokens.join('');if(!s.orderExplicit)s.order=suggestedOrder(s.inscriptionText);
 if(!availableModes(s).includes(s.layout))s.layout=modes(s.positions.length)[0];
 if(!s.positions.some(p=>p.id===prevActive))s.active=s.positions[0].id;
 return s;
}
function inscription(s,text){
 const plan=planInscription(s,text);
 if(plan.ambiguous.length)throw Error('ambiguous inscription');
 return applyInscription(s,plan);
}
const clone=v=>JSON.parse(JSON.stringify(v));
function remember(s,history,label){
 history.push({label,state:clone(s)});if(history.length>60)history.shift();
}
function undo(s,history){
 const entry=history.pop();if(!entry)return null;
 const next=s.next;for(const key of Object.keys(s))if(!Object.hasOwn(entry.state,key))delete s[key];Object.assign(s,clone(entry.state));s.next=Math.max(next,s.next);return entry.label;
}
function position(s,id=s.active){return s.positions.find(p=>p.id===id)}
function select(s,g){const p=position(s);if(!g||p.char!==g.character||g.record.fields['Reading status']!=='source_label')return false;p.glyph=g.id;p.variant='balanced';p.nodes=null;p.variantNodes={};return true}
function reject(s){const p=position(s);p.glyph=null;p.nodes=null;p.variantNodes={};}
function chooseVariant(p,v){
 if(!['soft','balanced','strict'].includes(v))throw Error('variant');
 if(v===p.variant)return;
 p.variantNodes??={};if(p.nodes)p.variantNodes[p.variant]=clone(p.nodes);else delete p.variantNodes[p.variant];
 p.variant=v;p.nodes=p.variantNodes[v]?clone(p.variantNodes[v]):null;
}
function resetNodes(p){p.nodes=null;if(p.variantNodes)delete p.variantNodes[p.variant];}
function savedNodes(p,v){return v===p.variant?p.nodes:p.variantNodes?.[v]||null;}
function editNode(p,g,loop,index,x,y){
 if(p.glyph!==g.id)throw Error('identity');
 if(!p.nodes)p.nodes=g.variants[p.variant].loops.map(l=>l.map(q=>q.slice()));
 if(!p.nodes[loop]?.[index]||!Number.isFinite(x)||!Number.isFinite(y))throw Error('node');
 p.nodes[loop][index]=[clamp(x,0,g.size[0]),clamp(y,0,g.size[1])];
}
function bounds(poly){const xs=poly.map(p=>p[0]),ys=poly.map(p=>p[1]);return [Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]}
function clip(poly,axis,cut,sign){
 let out=[];for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length],inside=p=>sign*(p[axis]-cut)>=-1e-8;
  if(inside(a))out.push(a);
  if(inside(a)!==inside(b)){let t=(cut-a[axis])/(b[axis]-a[axis]);out.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])])}
 }return out;
}
function intersectRect(poly,r){return [[0,r[0],1],[1,r[1],1],[0,r[2],-1],[1,r[3],-1]].reduce((a,[axis,v,sign])=>clip(a,axis,v,sign),poly)}
function inPoly(p,poly){
 let inside=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){
  const a=poly[i],b=poly[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside;
 }return inside;
}
function area(poly){return Math.abs(poly.reduce((a,q,i)=>{const r=poly[(i+1)%poly.length];return a+q[0]*r[1]-q[1]*r[0]},0))/2}
function areaCut(poly,axis,f){
 const b=bounds(poly);let lo=b[axis],hi=b[axis+2];
 if(f<=0)return lo;if(f>=1)return hi;
 const target=area(poly)*f;
 for(let i=0;i<22;i++){const mid=(lo+hi)/2;if(area(clip(poly,axis,mid,-1))<target)lo=mid;else hi=mid}
 return (lo+hi)/2;
}
// Shape-specific templates allocate whole lobes or body-weighted rows
// before fitting glyphs. The full face is still partitioned (including tail).
// Layout keys are stable across face changes; their visual labels describe
// the geometry for the selected face.
function clipLine(poly,slope,intercept,sign){
 const signed=p=>sign*(p[1]-slope*(p[0]-50)-intercept);
 let out=[];for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length],u=signed(a),v=signed(b);
  if(u>=-1e-8)out.push(a);
  if((u>=-1e-8)!==(v>=-1e-8)){const f=u/(u-v);out.push([a[0]+f*(b[0]-a[0]),a[1]+f*(b[1]-a[1])])}
 }return out;
}
function layoutLabel(shape,n,layout){
 if(shape==='gourd'&&n>1){
  const names=n===2?{side:'offsetLobes',stack:'twoLobes'}:n===3?{asym:'topOneBottomTwo',asymTop:'topTwoBottomOne',columns:'lowerOffset'}:n===4?{quarter:'twoEach',columns:'oneThreeFan',stack:'oneThreeBand'}:{grid:'lobeGrid',wide:'lobeFan',tall:'lobeRows'};
  return names[layout]||layout;
 }
 if(shape==='fish'&&n>1){
  const names=n===2?{side:'bodyPair',stack:'bodyStack'}:n===3?{asym:'bodyAsym',asymTop:'bodyFan',columns:'bodyThree'}:n===4?{quarter:'bodyFour',columns:'bodyBand',stack:'bodyDiamond'}:{grid:'bodyGrid',wide:'bodyRows',tall:'bodyDiamond'};
  return names[layout]||layout;
 }
 return layout;
}
const warp=(f,m)=>f<=.5?2*f*m:m+2*(f-.5)*(1-m);
function balancedRows(n,cols){
 const rows=Math.ceil(n/cols),base=Math.floor(n/rows),extra=n%rows;
 // Favor the middle for the extra cell in a tapered outline.
 const out=Array(rows).fill(base);
 const order=Array.from({length:rows},(_,i)=>i).sort((a,b)=>Math.abs(a-(rows-1)/2)-Math.abs(b-(rows-1)/2)||a-b);
 for(let i=0;i<extra;i++)out[order[i]]++;
 return out;
}
function shapeCells(s){
 const n=s.positions.length,geometry=faceGeometry(s),face=geometry.poly,regions=[];
 const add=(poly,tier,row,col,count)=>regions.push({poly,rect:bounds(poly),tier,row,col,fromRight:count-1-col});
 // Within each row use area quantiles from the usable support polygon.
 // Fish support excludes the narrow tail; the final cell still includes it.
 // Apply the physical divider gap after computing the partition.
 function rows(poly,counts,tier,support=poly){
  const total=counts.reduce((a,b)=>a+b,0),[l,t,r,b]=bounds(poly),balanceX=.5+(s.splitX-.5)*.55,balanceY=.5+(s.splitY-.5)*.55;
  let prior=0;
  for(let j=0;j<counts.length;j++){
   const k=counts[j],top=j===0?t:areaCut(support,1,warp(prior/total,balanceY)),bottom=j===counts.length-1?b:areaCut(support,1,warp((prior+k)/total,balanceY));prior+=k;
   const row=intersectRect(poly,[l,top,r,bottom]), usable=intersectRect(support,[l,top,r,bottom]);
   const reference=area(usable)>1?usable:row, cuts=[l,...Array.from({length:k-1},(_,i)=>areaCut(reference,0,warp((i+1)/k,balanceX))),r];
   for(let i=0;i<k;i++){
    const gap=Math.min(s.gap/2,(cuts[i+1]-cuts[i])/7,(bottom-top)/7);
    const rect=[cuts[i]+(i?gap:0),top+(j?gap:0),cuts[i+1]-(i<k-1?gap:0),bottom-(j<counts.length-1?gap:0)];
    add(intersectRect(poly,rect),tier,j,i,k);
   }
  }
 }
 // Column-first lobe partitions keep reading columns continuous rather than
 // forcing a final short two-character band into the taper. Each strip gets
 // area in proportion to its occurrence count, then splits within that strip.
 function lobeColumns(poly,counts,tier,support=poly,regularity=0){
  const total=counts.reduce((a,b)=>a+b,0),[l,t,r,b]=bounds(poly),balanceX=.5+(s.splitX-.5)*.55,balanceY=.5+(s.splitY-.5)*.55;
  const columnCut=(count,index)=>(1-regularity)*areaCut(support,0,warp(count/total,balanceX))+regularity*(l+(r-l)*warp(index/counts.length,balanceX));
  let prior=0;
  for(let col=0;col<counts.length;col++){
   const k=counts[col],left=col===0?l:columnCut(prior,col),right=col===counts.length-1?r:columnCut(prior+k,col+1);prior+=k;
   const strip=intersectRect(support,[left,t,right,b]);
   const cuts=[t,...Array.from({length:k-1},(_,i)=>{
    const f=warp((i+1)/k,balanceY);
    return (1-regularity)*areaCut(strip,1,f)+regularity*(t+(b-t)*f);
   }),b];
   for(let row=0;row<k;row++){
    const gap=Math.min(s.gap/2,(right-left)/7,(cuts[row+1]-cuts[row])/7);
    add(intersectRect(poly,[left+(col?gap:0),cuts[row]+(row?gap:0),right-(col<counts.length-1?gap:0),cuts[row+1]-(row<k-1?gap:0)]),tier,row,col,counts.length);
   }
  }
 }
 const balancedLobe=k=>k===1?[1]:k===2?[1,1]:k===3?[1,2]:k===4?[2,2]:k===5?[2,3]:[2,2,2];
 const [l,t,r,b]=bounds(face);
 if(s.shape==='gourd'){
  const waist=geometry.waist+(s.splitY-.5)*24*geometry.params.height/100,slope=n===2&&['side','flow'].includes(s.layout)?(s.layout==='flow'?.30+(s.splitX-.5)*.45:s.fitVersion==='affine1'?.20+(s.splitX-.5)*.45:.48+(s.splitX-.5)*.7)*geometry.params.height/geometry.params.width:0;
  const gap=s.gap*Math.sqrt(1+slope*slope)/2;
  const upper=clipLine(face,slope,waist-gap,-1),lower=clipLine(face,slope,waist+gap,1);
  let a,z;
  if(n===2){a=[1];z=[1]}
  else if(n===3){a=s.layout==='asymTop'?[2]:[1];z=s.layout==='asymTop'?[1]:s.layout==='columns'?[1,1]:[2]}
  else if(n===4){if(s.layout==='columns'){lobeColumns(upper,[1],0);lobeColumns(lower,[1,2],1)}else{a=s.layout==='quarter'?[2]:[1];z=s.layout==='quarter'?[2]:[3]}}
  else {
   // For dense inscriptions, adapt suggested lobe counts to the actual
   // edited areas. The small fixed arrangements keep their explicit meaning.
   // The order and position records remain unchanged when a count changes.
   const fraction=area(upper)/(area(upper)+area(lower));
   if(s.layout==='flow'&&n===8){
    if(s.order==='colRTL'){
     // Fixed vertical dividers within each lobe keep each reading column
     // continuous. The larger lower lobe receives five occurrences.
     lobeColumns(upper,[1,2],0);
     // Give the central occurrence its own uninterrupted column, with
     // two shorter columns following the shoulders of the lower lobe.
     lobeColumns(lower,[2,1,2],1,lower,.65);
    }else{a=[1,2];z=[2,3]}
   }else if(s.layout==='grid'&&s.order==='colRTL'){
    // Balanced is a deliberate equal-count composition: 8 becomes 4+4
    // with two consistent columns in each lobe. Odd counts favor the larger
    // lower lobe. Alternative fan/row presets remain area-weighted.
    const top=Math.floor(n/2);lobeColumns(upper,balancedLobe(top),0);lobeColumns(lower,balancedLobe(n-top),1);
   }else if(s.layout==='grid'){
   const top=Math.floor(n/2);a=balancedRows(top,Math.min(3,top));z=balancedRows(n-top,Math.min(3,n-top));
   }else{
   const top=clamp(Math.round(n*(fraction+(s.layout==='wide'?.045:s.layout==='tall'?-.035:0))),1,n-1),bottom=n-top;
   a=balancedRows(top,Math.min(s.layout==='grid'?3:2,top));
   z=s.layout==='wide'&&bottom===6?[1,3,2]:balancedRows(bottom,s.layout==='tall'?2:3);
   }
  }
  if(a&&z){rows(upper,a,0);rows(lower,z,1);}
 }else{
  const support=intersectRect(face,[l,t,geometry.fishCut-geometry.params.width/100,b]);
  if(n===3&&s.layout==='asym'){
   // Full right body + tail, left body divided into two.
   const x=areaCut(support,0,.52+(s.splitX-.5)*.45),gap=s.gap/2;
   const left=intersectRect(face,[l,t,x-gap,b]),right=intersectRect(face,[x+gap,t,r,b]);
   const sy=areaCut(left,1,.5+(s.splitY-.5)*.55);
   add(intersectRect(left,[l,t,x-gap,sy-gap]),0,0,0,2);
   add(intersectRect(left,[l,sy+gap,x-gap,b]),0,1,0,2);
   add(right,0,0,1,2);
  }else if(n>=5&&s.layout==='grid'&&s.order==='colRTL'){
   // Concentrate text in sustained columns across the body instead of four
   // narrow columns running into the taper. Tail remains part of the field.
   const cols=n<=9?3:4,counts=Array(cols).fill(Math.floor(n/cols));
   const center=Array.from({length:cols},(_,i)=>i).sort((a,b)=>Math.abs(a-(cols-1)/2)-Math.abs(b-(cols-1)/2));
   for(let i=0;i<n%cols;i++)counts[center[i]]++;
   lobeColumns(face,counts,0,support);
  }else{
   let counts=n===2?(s.layout==='stack'?[1,1]:[2]):
    n===3?(s.layout==='asymTop'?[1,2]:[3]):
    n===4?(s.layout==='quarter'?[2,2]:s.layout==='columns'?[4]:[1,2,1]):
    s.layout==='grid'?balancedRows(n,Math.ceil(n/2)):
    s.layout==='wide'?balancedRows(n,3):n>=8?[Math.floor(n/4),n-2*Math.floor(n/4),Math.floor(n/4)]:balancedRows(n,3);
   rows(face,counts,0,support);
  }
 }
 // A gourd's lobe order is explicit: upper first, then lower; apply the
 // chosen reading order independently within each lobe. Logical column
 // numbers are aligned from the right for uneven rows.
 const cmp=(a,b)=>a.tier-b.tier||(s.order==='colRTL'?a.fromRight-b.fromRight||a.row-b.row:s.order==='rowRTL'?a.row-b.row||a.fromRight-b.fromRight:a.row-b.row||a.col-b.col);
 regions.sort(cmp);
 return regions.map((q,i)=>({...q,id:s.positions[i].id,index:i,position:s.positions[i]}));
}
// Rectangle layouts start from the actual proportions, not a transformed
// square. A bounded, shape-only grid heuristic is stable across glyph edits.
function rectanglePlan(s,layout=s.layout){
 const n=s.positions.length,g=faceGeometry(s,'rectangle'),portrait=g.orientation==='portrait';
 if(layout==='wide'&&wordRows(s))return wordRows(s);
 const same=(r,c)=>Array(r).fill(c);
 if(n===1)return [1];
 if(n===2)return (layout==='side')===portrait?[1,1]:[2];
 if(n===3)return layout==='columns'?(portrait?[1,1,1]:[3]):layout==='asymTop'?[1,2]:null;
 if(n===4)return layout==='quarter'?[2,2]:layout==='columns'?[4]:[1,1,1,1];
 const candidates=[];
 const score=counts=>{
  const rows=counts.length,uneven=counts.some(k=>k!==counts[0]);
  // Equal-area row allocation: taller rows have more slots. The nominal
  // aspect target is a design heuristic. Penalize extreme one-row/column
  // density and favor coherent grids, without inventing a craft rule.
  return Math.max(...counts.map(k=>Math.abs(Math.log((g.width/k)/(g.height*k/n)/.8))))+(uneven?.24:0)+(rows===1||rows===n?.38:0);
 };
 const add=(counts,base)=>{if(!candidates.some(q=>q.counts.join()===counts.join()))candidates.push({rows:counts.length,counts,score:score(counts),base});};
 for(let rows=1;rows<=n;rows++){
  const base=Math.floor(n/rows),extra=n%rows,counts=same(rows,base);
  const center=Array.from({length:rows},(_,i)=>i).sort((a,b)=>Math.abs(a-(rows-1)/2)-Math.abs(b-(rows-1)/2)||a-b);
  if(rows===3&&extra===2){counts[0]++;counts[2]++}else for(let j=0;j<extra;j++)counts[center[j]]++;
  add(counts,true);
  // Unequal bands are meaningful alternatives in a wide rectangle (e.g. 3+5).
  // Offer both arrangements when they fit, rather than privileging one order.
  if(rows>=2&&base>=3){for(const direction of [-1,1]){const q=counts.slice();q[0]+=direction;q[rows-1]-=direction;add(q,false);}}
 }
 candidates.sort((a,b)=>a.score-b.score||a.rows-b.rows);
 const best=candidates.find(c=>c.base),rest=candidates.filter(c=>c!==best);
 if(layout==='grid')return best.counts;
 return (layout==='wide'?rest[0]:rest[1]).counts;
}
function rectangleCells(s){
 const face=faceGeometry(s).poly,[l,t,r,b]=bounds(face),w=r-l,h=b-t,n=s.positions.length,regions=[];
 const push=(rect,row,col,count)=>{const gap=Math.min(s.gap/2,(rect[2]-rect[0])/7,(rect[3]-rect[1])/7),rr=[rect[0]+(rect[0]>l+1e-7?gap:0),rect[1]+(rect[1]>t+1e-7?gap:0),rect[2]-(rect[2]<r-1e-7?gap:0),rect[3]-(rect[3]<b-1e-7?gap:0)];
  regions.push({rect:rr,poly:intersectRect(face,rr),row,col,fromRight:count-1-col,tier:0});
 };
 const counts=rectanglePlan(s);
 if(!counts){const x=l+w*s.splitX,y=t+h*s.splitY;push([l,t,x,y],0,0,2);push([l,y,x,b],1,0,2);push([x,t,r,b],0,1,2);}
 else{
  let prior=0;
  for(let j=0;j<counts.length;j++){
   const k=counts[j],top=t+h*warp(prior/n,s.splitY),bottom=t+h*warp((prior+k)/n,s.splitY);prior+=k;
   for(let i=0;i<k;i++)push([l+w*warp(i/k,s.splitX),top,l+w*warp((i+1)/k,s.splitX),bottom],j,i,k);
  }
 }
 regions.sort((a,b)=>s.order==='colRTL'?a.fromRight-b.fromRight||a.row-b.row:s.order==='rowRTL'?a.row-b.row||a.fromRight-b.fromRight:a.row-b.row||a.col-b.col);
 return regions.map((q,i)=>({...q,id:s.positions[i].id,index:i,position:s.positions[i]}));
}
function pairedCells(s){
 const {poly:face}=faceGeometry(s),[l,t,r,b]=bounds(face),w=r-l,h=b-t;
 const safeInset=Math.max(1.8,s.border/2+1.05);
 const inner=face.map(([x,y])=>[50+(x-50)*(w/2-safeInset)/(w/2),50+(y-50)*(h/2-safeInset)/(h/2)]);
 // Area-balanced columns offset the smaller circular cap at the sides;
 // a modest extra inner separation keeps adjacent contours distinguishable.
 const cuts=[l,...[.25,.5,.75].map(f=>{const z=warp(f,s.splitX);return .35*areaCut(face,0,z)+.65*(l+w*z)}),r],mid=t+h*s.splitY;
 const regions=[];
 for(let col=0;col<4;col++)for(let row=0;row<2;row++){
  const a=cuts[col],z=cuts[col+1],top=row?mid:t,bottom=row?b:mid,g=Math.min(s.gap/2,(z-a)/7,(bottom-top)/7);
  const rect=[a+(col?g:0),top+(row?g:0),z-(col<3?g:0),bottom-(row?0:g)];
  const poly=intersectRect(face,rect);
  const safe=intersectRect(inner,[rect[0]+.45,rect[1]+.45,rect[2]-.45,rect[3]-.45]);
  regions.push({poly,rect,row,col,fromRight:3-col,tier:0,curvePoly:safe});
 }
 regions.sort((a,b)=>s.order==='colRTL'?a.fromRight-b.fromRight||a.row-b.row:s.order==='rowRTL'?a.row-b.row||a.fromRight-b.fromRight:a.row-b.row||a.col-b.col);
 return regions.map((q,i)=>({...q,id:s.positions[i].id,index:i,position:s.positions[i]}));
}
function contourCells(s){
 const n=s.positions.length,alternate=s.layout==='flow';
 if(s.shape==='gourd'){
  const layout=n===2?(alternate?'flow':'stack'):n===4?(alternate?'stack':'quarter'):(alternate?'flow':'grid');
  return shapeCells({...s,layout});
 }
 if(!alternate||n===2)return cells({...s,layout:n===2?(alternate?'stack':'side'):n===4?'quarter':s.shape==='oval'?'grid':'wide'});
 // A broad middle band and two narrower shoulders. Transpose for column reading.
 const face=faceGeometry(s).poly,[l,t,r,b]=bounds(face),vertical=s.order==='colRTL',axis=vertical?0:1;
 const counts=n===4?[1,2,1]:[2,4,2],regions=[];
 let prior=0;
 for(let band=0;band<counts.length;band++){
  const k=counts[band],balance=vertical?s.splitX:s.splitY;
  const start=band===0?(vertical?l:t):areaCut(face,axis,warp(prior/n,balance));
  prior+=k;
  const end=band===2?(vertical?r:b):areaCut(face,axis,warp(prior/n,balance));
  const strip=intersectRect(face,vertical?[start,t,end,b]:[l,start,r,end]);
  const cuts=[vertical?t:l,...Array.from({length:k-1},(_,i)=>areaCut(strip,1-axis,warp((i+1)/k,vertical?s.splitY:s.splitX))),vertical?b:r];
  for(let i=0;i<k;i++){
   const gap=Math.min(s.gap/2,(end-start)/7,(cuts[i+1]-cuts[i])/7);
   const a=start+(band?gap:0),z=end-(band<2?gap:0),u=cuts[i]+(i?gap:0),v=cuts[i+1]-(i<k-1?gap:0);
   const rect=vertical?[a,u,z,v]:[u,a,v,z];
   regions.push({rect,poly:intersectRect(face,rect),band,i});
  }
 }
 regions.sort((a,b)=>vertical?b.band-a.band||a.i-b.i:a.band-b.band||(s.order==='rowRTL'?b.i-a.i:a.i-b.i));
 return regions.map((q,i)=>({...q,id:s.positions[i].id,index:i,position:s.positions[i]}));
}
function cells(s){
 if(contourModes(s).includes(s.layout))return contourCells(s);
 if(paired(s))return pairedCells(s);
 if(s.layout==='paired')s={...s,layout:effectiveLayout(s)};
 const n=s.positions.length;if(s.shape==='rectangle')return rectangleCells(s);if(n>1&&['gourd','fish'].includes(s.shape))return shapeCells(s);
 const face=faceGeometry(s).poly, [l,t,r,b]=bounds(face),w=r-l,h=b-t;
 const x=l+w*s.splitX,y=t+h*s.splitY;
 const A=(a,c,d,e)=>[a,c,d,e];let rs=[];
 if(n===1)rs=[A(l,t,r,b)];
 else if(s.layout==='side')rs=[A(l,t,x,b),A(x,t,r,b)];
 else if(s.layout==='stack'){const wy=f=>t+h*(f<=.5?2*f*s.splitY:s.splitY+2*(f-.5)*(1-s.splitY));rs=Array.from({length:n},(_,i)=>A(l,wy(i/n),r,wy((i+1)/n)));}
 else if(s.layout==='asym')rs=[A(l,t,x,y),A(l,y,x,b),A(x,t,r,b)];
 else if(s.layout==='asymTop')rs=[A(l,t,r,y),A(l,y,x,b),A(x,y,r,b)];
 else if(s.layout==='quarter')rs=[A(l,t,x,y),A(l,y,x,b),A(x,t,r,y),A(x,y,r,b)];
 else if(s.layout==='columns')rs=Array.from({length:n},(_,i)=>A(l+w*i/n,t,l+w*(i+1)/n,b));
 else if(s.order!=='colRTL'){
  // Horizontal bands for odd counts avoid sorting cells from unequal
  // vertical strips by a fictitious common row. Keep manual order and IDs.
  const cols=s.layout==='wide'?Math.min(4,n):s.layout==='tall'?2:Math.ceil(Math.sqrt(n)),counts=s.layout==='wide'&&wordRows(s)||balancedRows(n,cols);let prior=0;
  for(let j=0;j<counts.length;j++){
   const k=counts[j],top=j===0?t:areaCut(face,1,warp(prior/n,s.splitY)),bottom=j===counts.length-1?b:areaCut(face,1,warp((prior+k)/n,s.splitY));prior+=k;const band=intersectRect(face,[l,top,r,bottom]);
   const cuts=[l,...Array.from({length:k-1},(_,i)=>areaCut(band,0,warp((i+1)/k,s.splitX))),r];
   for(let i=0;i<k;i++){const rect=A(cuts[i],top,cuts[i+1],bottom);rect.col=i;rect.row=j;rs.push(rect)}
  }
 }else {
  const cols=s.layout==='wide'?Math.min(4,n):s.layout==='tall'?(n===8?3:2):n===8?2:Math.ceil(Math.sqrt(n)),base=Math.floor(n/cols),extra=n%cols;
  const warp=(f,m)=>f<=.5?2*f*m:m+2*(f-.5)*(1-m);
  const counts=Array.from({length:cols},(_,i)=>base+(i<extra?1:0)),adapt=s.fitVersion==='affine1'&&['square','circle'].includes(s.shape)&&n>=5;
  // In uneven vertical bands, allocate a greater share of the actual face
  // to the fuller column; preserve the original order and band counts.
  const partition=i=>adapt?.75*counts.slice(0,i).reduce((a,b)=>a+b,0)/n+.25*i/cols:i/cols;
  for(let i=0;i<cols;i++){
   const k=counts[i],cx=areaCut(face,0,warp(partition(i),s.splitX)),ex=areaCut(face,0,warp(partition(i+1),s.splitX));
   // Equal-area partitions within the actual slice; curved faces do not
   // inherit empty corner cells from a rectangular bounding box.
   const strip=intersectRect(face,[cx,t,ex,b]);
   for(let j=0;j<k;j++){
    const top=j===0?t:areaCut(strip,1,warp(j/k,s.splitY)),bottom=j===k-1?b:areaCut(strip,1,warp((j+1)/k,s.splitY));
    const rect=A(cx,top,ex,bottom);rect.col=i;rect.row=j;rs.push(rect);
   }
  }
 }
 const cmp=(a,b)=>a.col!==undefined?(s.order==='colRTL'?(b.col-a.col||a.row-b.row):s.order==='rowRTL'?(a.row-b.row||b.col-a.col):(a.row-b.row||a.col-b.col)):s.order==='colRTL'?(b[0]-a[0]||a[1]-b[1]):s.order==='rowRTL'?(a[1]-b[1]||b[0]-a[0]):(a[1]-b[1]||a[0]-b[0]);
 rs.sort(cmp);
 return rs.map((rct,i)=>{
  // Gap applied only at internal joins; outer edge retains actual face contour.
  const g=Math.min(s.gap/2,(rct[2]-rct[0])/6,(rct[3]-rct[1])/6), rr=[rct[0]+(rct[0]>l+1e-7?g:0),rct[1]+(rct[1]>t+1e-7?g:0),rct[2]-(rct[2]<r-1e-7?g:0),rct[3]-(rct[3]<b-1e-7?g:0)];
 return {id:s.positions[i].id,index:i,position:s.positions[i],rect:rr,poly:intersectRect(face,rr),row:rct.row,col:rct.col};
 });
}
// Classify the sequence actually returned by cells(), without moving any
// occurrence. A conventional row/column must be spatially separated from
// its neighbors and its members must progress along the secondary axis.
function readingPlan(s){
 const regions=cells(s),tiers=s.shape==='gourd'&&regions.length>1?[0,1]:[null];
 const groupsFor=(items,kind)=>{
  const axis=kind==='columns'?0:1,other=1-axis,reverse=kind==='rowsRTL',eps=1e-7;
  const groups=[];
  for(const item of items){
   const r=item.rect,last=groups.at(-1),prev=last?.items.at(-1)?.rect;
   const progresses=prev&&(reverse?prev[other]>=r[other+2]-eps:prev[other+2]<=r[other]+eps);
   if(last&&progresses&&Math.max(last.lo,r[axis])<Math.min(last.hi,r[axis+2])-eps){
    last.items.push(item);last.lo=Math.max(last.lo,r[axis]);last.hi=Math.min(last.hi,r[axis+2]);
   }else groups.push({items:[item],lo:r[axis],hi:r[axis+2]});
  }
  for(let i=1;i<groups.length;i++){
   const a=groups[i-1].items,b=groups[i].items;
   const separated=kind==='columns'?Math.min(...a.map(r=>r.rect[axis]))>=Math.max(...b.map(r=>r.rect[axis+2]))-eps:
    Math.max(...a.map(r=>r.rect[axis+2]))<=Math.min(...b.map(r=>r.rect[axis]))+eps;
   if(!separated)return null;
  }
  return groups.map(g=>g.items.map(r=>r.index+1));
 };
 return tiers.map(tier=>{
  const items=tier===null?regions:regions.filter(r=>r.tier===tier);
  if(items.length===1)return {tier,kind:'single',groups:[[items[0].index+1]]};
  const preferred=s.order==='colRTL'?'columns':s.order==='rowRTL'?'rowsRTL':'rowsLTR';
  const candidates=[preferred,...['columns','rowsRTL','rowsLTR'].filter(k=>k!==preferred)];
  const conventional=candidates.map(kind=>({kind,groups:groupsFor(items,kind)})).filter(q=>q.groups);
  if(conventional.length){
   // A single horizontal or vertical line should be described as such.
   const chosen=conventional.find(q=>q.groups.length===1)||conventional[0];
   return {tier,...chosen};
  }
  if(s.order==='colRTL'&&items.every(r=>Number.isInteger(r.fromRight)&&Number.isInteger(r.row))){
   const columns=[];
   for(const item of items){
    const last=columns.at(-1);
    if(last?.key===item.fromRight)last.items.push(item);
    else columns.push({key:item.fromRight,items:[item]});
   }
   if(columns.every((g,i)=>(!i||g.key>columns[i-1].key)&&g.items.every((r,j)=>!j||r.row>g.items[j-1].row)))
    return {tier,kind:'staggeredColumns',groups:columns.map(g=>g.items.map(r=>r.index+1))};
  }
  return {tier,kind:'numbered',groups:items.map(r=>[r.index+1])};
 });
}
// Entire axis-aligned bounding rectangle must be within region. Boundary
// intrusion test catches concavities even when all four corners are inside.
function segmentHitsRect(a,b,r){
 let lo=0,hi=1;
 for(let axis=0;axis<2;axis++){
  const d=b[axis]-a[axis],mn=r[axis],mx=r[axis+2];
  if(Math.abs(d)<1e-9){if(a[axis]<=mn||a[axis]>=mx)return false;continue;}
  let ta=(mn-a[axis])/d,tb=(mx-a[axis])/d;if(ta>tb)[ta,tb]=[tb,ta];
  lo=Math.max(lo,ta);hi=Math.min(hi,tb);if(lo>=hi)return false;
 }
 return hi>lo;
}
function containsRect(poly,r){
 if(![[r[0],r[1]],[r[2],r[1]],[r[2],r[3]],[r[0],r[3]]].every(p=>inPoly(p,poly)))return false;
 return !poly.some((a,i)=>segmentHitsRect(a,poly[(i+1)%poly.length],r));
}
function fit(region,bbox,p,requiredMargin=null){
 if(region.poly.length<3)return {x:50,y:50,k:0,angle:0,bbox,rect:[50,50,50,50],valid:false};
 const [l,t,r,b]=bounds(region.poly),w=bbox[2]-bbox[0],h=bbox[3]-bbox[1],rad=p.rotation*Math.PI/180;
 const rw=Math.abs(Math.cos(rad))*w+Math.abs(Math.sin(rad))*h,rh=Math.abs(Math.sin(rad))*w+Math.abs(Math.cos(rad))*h;
 const rect=(x,y,k,margin)=>[x-rw*k/2-margin,y-rh*k/2-margin,x+rw*k/2+margin,y+rh*k/2+margin];
 let margin=requiredMargin??Math.min(1.4,(r-l)/9,(b-t)/9);
 const valid=(x,y,k)=>containsRect(region.poly,rect(x,y,k,margin));
 let best={k:0,x:(l+r)/2,y:(t+b)/2};
 for(let pass=0;pass<2;pass++){
 const steps=pass?24:10;if(pass){if(best.k>0)break;if(requiredMargin===null)margin=.08;}
 for(let j=1;j<steps;j++)for(let i=1;i<steps;i++){
  const x=l+(r-l)*i/steps,y=t+(b-t)*j/steps;if(!valid(x,y,0))continue;
  let lo=0,hi=Math.min((r-l)/rw,(b-t)/rh);
  for(let q=0;q<12;q++){const k=(lo+hi)/2;if(valid(x,y,k))lo=k;else hi=k}
  const central=(x-(l+r)/2)**2+(y-(t+b)/2)**2,prev=(best.x-(l+r)/2)**2+(best.y-(t+b)/2)**2;
  if(lo>best.k+.001||Math.abs(lo-best.k)<=.001&&central<prev)best={x,y,k:lo};
 }}
 const k=best.k*p.scale;let dx=p.dx*(r-l)/5,dy=p.dy*(b-t)/5,f=1;
 while(f>.001&&!valid(best.x+dx*f,best.y+dy*f,k))f/=2;
 // At maximum fitted size, even a fractional nudge can violate the margin.
 // Retain the stored requested nudge, use the valid centered placement and report the limit.
 if(!valid(best.x+dx*f,best.y+dy*f,k))f=0;
 const x=best.x+dx*f,y=best.y+dy*f;
 return {x,y,k,angle:rad,bbox,rect:rect(x,y,k,0),valid:k>0&&valid(x,y,k),offsetLimited:f<1&&(p.dx!==0||p.dy!==0)};
}
function verticalSpan(poly,x){
 const ys=[];
 for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length],d=b[0]-a[0];
  if(x<Math.min(a[0],b[0])-1e-8||x>Math.max(a[0],b[0])+1e-8)continue;
  if(Math.abs(d)<1e-8){ys.push(a[1],b[1]);continue;}
  const t=clamp((x-a[0])/d,0,1);ys.push(a[1]+(b[1]-a[1])*t);
 }
 return ys.length?[Math.min(...ys),Math.max(...ys)]:null;
}
function fitPaired(region,bb,p,blend){
 const poly=region.curvePoly,safe=poly?.length>=3?fit({...region,poly},bb,p):null;
 // Both ends of the blend stay inside the inset polygon, including at
 // zero contour fit. A fallback is explicit if no safe inset fit exists.
 if(!safe?.valid)return {...fit(region,bb,p),curveLimited:true};
 const base=safe;if(blend<=0)return base;
 const [l,t,r,b]=bounds(poly),w=bb[2]-bb[0],h=bb[3]-bb[1],c=Math.cos(base.angle),sn=Math.sin(base.angle);
 const rw=Math.abs(c)*w+Math.abs(sn)*h,rh=Math.abs(sn)*w+Math.abs(c)*h;
 if(rw<=0||rh<=0)return {...base,curveLimited:true};
 // Don't map to singular cap tips: inset from the first/last x of the
 // safe polygon, and require a nonzero vertical span throughout.
 const minSpan=(b-t)*.24,nearEdge=(a,z)=>{
  let x=a+(z-a)*.01;for(let i=0;i<20;i++){const span=verticalSpan(poly,x);if(span&&span[1]-span[0]>=minSpan)return x;x+=(z-x)*.08}return x;
 };
 const xl=nearEdge(l,(l+r)/2),xr=nearEdge(r,(l+r)/2);
 if(xr<=xl||!verticalSpan(poly,xl)||!verticalSpan(poly,xr))return {...base,curveLimited:true};
 const scale=p.scale,limit=(1-scale)/2,dx=clamp(p.dx*.14,-limit,limit),dy=clamp(p.dy*.14,-limit,limit);
 return {...base,curve:{poly,xl,xr,rw,rh,scale,dx,dy,blend},offsetLimited:(blend<1&&base.offsetLimited)||(Math.abs(dx-p.dx*.14)>1e-8||Math.abs(dy-p.dy*.14)>1e-8)};
}
const fmt=n=>Number(n.toFixed(3));
function polyPath(poly){return poly.length?'M'+poly.map(q=>q.map(fmt).join(' ')).join('L')+'Z':''}
function loopsPath(loops){return loops.map(polyPath).join('')}
function transformed(loops,fit){
 const b=fit.bbox,cx=(b[0]+b[2])/2,cy=(b[1]+b[3])/2,c=Math.cos(fit.angle),s=Math.sin(fit.angle);
 const rotate=([x,y])=>[(x-cx)*c-(y-cy)*s,(x-cx)*s+(y-cy)*c];
 const map=q=>{
  const [x,y]=rotate(q),ax=fit.x+fit.k*x,ay=fit.y+fit.k*y;
  if(!fit.curve)return [ax,ay];
  const f=fit.curve,u=.002+.996*clamp(.5+f.scale*x/f.rw+f.dx,0,1),v=.002+.996*clamp(.5+f.scale*y/f.rh+f.dy,0,1),xx=f.xl+(f.xr-f.xl)*u;
  const span=verticalSpan(f.poly,xx),yy=span[0]+(span[1]-span[0])*v;
  return [ax+(xx-ax)*f.blend,ay+(yy-ay)*f.blend];
 };
 if(!fit.curve)return loops.map(l=>l.map(map));
 // Nonlinear mapping of an entire contour, not a bounding-box crop.
 // Subdivide edges in source coordinates so the mapped polygon follows
 // the continuous map; convex blending keeps each vertex/segment inside.
 const f=fit.curve;
 return loops.map(l=>l.flatMap((a,i)=>{const b=l[(i+1)%l.length],ra=rotate(a),rb=rotate(b),steps=Math.max(1,Math.ceil(Math.max(Math.abs(rb[0]-ra[0])/f.rw,Math.abs(rb[1]-ra[1])/f.rh)/.018));return Array.from({length:steps},(_,j)=>map([a[0]+(b[0]-a[0])*j/steps,a[1]+(b[1]-a[1])*j/steps]))}));
}
// Bounded deterministic ring variation, separate from source paths and face.
// Circle only; no detection, white overlay, damage to glyphs or random rerender.
function circleExample(gs){
 const s=create('王安福王安福王安');Object.assign(s,{shape:'circle',layout:'paired',order:'colRTL',curveFit:.85,gap:.6,border:1.6,borderVariation:.5,borderSeed:1,guides:false});
 for(const p of s.positions){s.active=p.id;const g=gs.find(g=>g.character===p.char&&g.record.fields['Reading status']==='source_label');if(g)select(s,g);p.scale=.95;}
 s.active=s.positions[0].id;return s;
}
function borderGeometry(s){
 const face=faceGeometry(s).poly,amount=s.shape==='circle'?clamp(s.borderVariation||0,0,1):0;
 if(!s.border||!amount)return null;
 let seed=(s.borderSeed||1)>>>0;
 const rand=()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296*2-1;};
 const knots=Array.from({length:24},()=>[rand(),rand()]);
 const noise=(i,k)=>{const x=i*knots.length/face.length,j=Math.floor(x),v=x-j,u=v*v*(3-2*v);return knots[j%knots.length][k]*(1-u)+knots[(j+1)%knots.length][k]*u;};
 const [l,t,r,b]=bounds(face),rx=(r-l)/2,ry=(b-t)/2;
 const ring=sign=>face.map(([x,y],i)=>{const nx=(x-50)/(rx*rx),ny=(y-50)/(ry*ry),len=Math.hypot(nx,ny),jitter=.42*amount*noise(i,0),half=s.border/2*(1+.18*amount*noise(i,1)),d=jitter+sign*half;return [x+d*nx/len,y+d*ny/len]});
 return {outer:ring(1),inner:ring(-1)};
}
function composition(s,gs){
 const regions=cells(s).map(region=>{
  const p=region.position,g=gs.find(q=>q.id===p.glyph&&q.character===p.char);
  const loops=g?(p.nodes||g.variants[p.variant].loops):null, bb=loops?bounds(loops.flat()):[0,0,70,100];
  const placement=paired(s)?fitPaired(region,bb,p,clamp(s.curveFit??1,0,1)):fit(region,bb,p);
  const projected=loops&&placement.valid?transformed(loops,placement):null;
  // For shaped placement use actual projected bounds in size warnings.
  if(projected&&placement.curve)placement.rect=bounds(projected.flat());
  return {...region,glyph:g,loops,placement,ink:projected?loopsPath(projected):''};
 });
 const red='#ac3528', paths=regions.map(r=>{
  const p=r.position,shape=polyPath(r.poly),id=p.id;
  // A missing glyph isn't manufactured: negative region is still blank red.
  // In a negative region glyph contours are appended to the same compound
  // path and parity removes ink, including nested hole contours.
  return p.polarity==='white'?'<path data-position="'+id+'" data-polarity="white" d="'+shape+r.ink+'" fill="'+red+'" fill-rule="evenodd"/>':
         (r.ink?'<path data-position="'+id+'" data-polarity="red" d="'+r.ink+'" fill="'+red+'" fill-rule="evenodd"/>':'');
 }).join('');
 const ring=borderGeometry(s);
 const border=ring?'<path data-border="true" d="'+polyPath(ring.outer)+polyPath(ring.inner)+'" fill="'+red+'" fill-rule="evenodd"/>':s.border?'<path data-border="true" d="'+polyPath(faceGeometry(s).poly)+'" fill="none" stroke="'+red+'" stroke-width="'+s.border+'" stroke-linejoin="round"/>':'';
 const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" aria-label="Local seal composition">'+paths+border+'</svg>';
 return {regions,svg,face:faceGeometry(s).poly};
}
return {create,inscription,planInscription,matchOptions,applyInscription,applyWithNewForms,suggestMatches,newFormProposals,overrideWeight,feasible,remember,undo,position,select,reject,chooseVariant,resetNodes,savedNodes,editNode,faces,SHAPES,faceFields,faceKeys,faceParams,faceGeometry,validDimensions,dimensionFrame,setDimensions,faceHandlePatch,rectangleOrientation,setRectangleOrientation,hasFaceEdits,rectanglePlan,validateFace,validCustomOutline,MAX_CUSTOM_POINTS,setFace,resetFace,modes,availableModes,selectableModes,effectiveLayout,paired,borderGeometry,circleExample,layoutLabel,tokens,inscriptionText,latinText,suggestedOrder,wordRows,cells,readingPlan,inPoly,containsRect,fit,composition,polyPath,loopsPath,bounds,transformed,clamp};
});
