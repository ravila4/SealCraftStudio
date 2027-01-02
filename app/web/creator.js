/* SealCraft studio scene engine.
   - One-click visual starting looks (Sealie Regular v1.4.0 + LXGW WenKai Regular v1.530).
   - Preserves both adaptive affine1 (default) and legacy fitVersion behavior.
   - Baseline-aligned typographic fitting for pure Latin horizontal inscriptions (0% CJK impact).
   - Independent editable border and per-occurrence vector paths with transparent knockouts.
   Local source-linked outlines are explicit per-occurrence choices. */
(function(root,factory){
 const a=factory(typeof module!=='undefined'?require('./model'):root.Seal,typeof module!=='undefined'?require('./wear'):root.SealWear);
 if(typeof module!=='undefined')module.exports=a;else root.Creator=a;
})(globalThis,function(S,Wear){
'use strict';

const readings=(typeof module!=='undefined'?require('./traditional'):globalThis.Traditional).readings;
const STYLES=['sealie','wenkai'],SHAPES=['square','rectangle','circle','oval','gourd','fish'],BORDERS=['single','double','broken','none'],DEFAULT_LOBE_FILL=.28;

const PRESETS=[
 {id:'sealie-classic',group:'sealie',style:'sealie',polarity:'red',borderKind:'single',border:1.6,borderVariation:.18,wear:.06,weight:.12,gap:1.0,curveFit:.72,ink:'#a63027'},
 {id:'sealie-intaglio',group:'sealie',style:'sealie',polarity:'white',borderKind:'single',border:1.1,borderVariation:.24,wear:.22,weight:.08,gap:.9,curveFit:.72,ink:'#9c2a22'},
 {id:'sealie-bold',group:'sealie',style:'sealie',polarity:'red',borderKind:'single',border:2.2,borderVariation:.28,wear:.14,weight:.36,gap:.8,curveFit:.78,ink:'#95221b'},
 {id:'sealie-slender',group:'sealie',style:'sealie',polarity:'red',borderKind:'single',border:1.0,borderVariation:.08,wear:0,weight:0,gap:1.3,curveFit:.65,ink:'#b1392f'},
 {id:'wenkai-classic',group:'wenkai',style:'wenkai',polarity:'red',borderKind:'double',border:1.4,borderVariation:.12,wear:0,weight:.14,gap:1.1,curveFit:.65,ink:'#a63027'},
 {id:'wenkai-intaglio',group:'wenkai',style:'wenkai',polarity:'white',borderKind:'single',border:1.1,borderVariation:.14,wear:.12,weight:.08,gap:1.0,curveFit:.65,ink:'#9e2b23'}
];
const PRESET_IDS=PRESETS.map(p=>p.id);
const getPreset=id=>PRESETS.find(p=>p.id===id)||null;

const clone=v=>JSON.parse(JSON.stringify(v)),clamp=S.clamp,esc=x=>String(x).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g,'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'}[c]));
const signed=p=>p.reduce((v,a,i)=>{const b=p[(i+1)%p.length];return v+a[0]*b[1]-b[0]*a[1]},0)/2;
const cross=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
function tidy(p){return p.filter((q,i)=>Math.hypot(q[0]-p[(i+p.length-1)%p.length][0],q[1]-p[(i+p.length-1)%p.length][1])>1e-7)}
function convex(p){if(p.length<3)return false;const sign=Math.sign(signed(p));return p.every((a,i)=>sign*cross(a,p[(i+1)%p.length],p[(i+2)%p.length])>=-1e-6)}
function clipEdge(poly,a,b,side,dist=0){
 const len=Math.hypot(b[0]-a[0],b[1]-a[1]);if(len<1e-8)return poly;
 const v=p=>side*cross(a,b,p)/len-dist,out=[];
 for(let i=0;i<poly.length;i++){const p=poly[i],q=poly[(i+1)%poly.length],u=v(p),w=v(q);
  if(u>=-1e-8)out.push(p);
  if((u>=-1e-8)!==(w>=-1e-8)){const t=u/(u-w);out.push([p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t])}
 }return tidy(out);
}
function clipConvex(poly,outline,dist=0){if(!convex(outline))return [];const side=Math.sign(signed(outline));for(let i=0;i<outline.length&&poly.length;i++)poly=clipEdge(poly,outline[i],outline[(i+1)%outline.length],side,dist);return poly}
const inset=(poly,d)=>clipConvex(poly,poly,d);
function distance(p,a,b){const x=b[0]-a[0],y=b[1]-a[1],t=clamp(((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y||1),0,1);return Math.hypot(p[0]-a[0]-x*t,p[1]-a[1]-y*t)}
const edgeDistance=(p,poly)=>Math.min(...poly.map((a,i)=>distance(p,a,poly[(i+1)%poly.length])));

function recommend(s){
 const n=s.positions.length,modes=S.availableModes(s);
 if(S.wordRows(s)&&modes.includes('wide'))return 'wide';
 if(modes.includes('embrace')&&!S.latinText(S.inscriptionText(s)))return n===8?'flow':'embrace';
 if(s.shape==='circle'&&n===8)return 'paired';
 if(s.shape==='gourd'&&n===2)return 'stack';
 if(s.shape==='custom'){
  const [l,t,r,b]=S.bounds(S.faceGeometry(s).poly),tall=b-t>(r-l)*1.15;
  if(n===2&&tall)return 'stack';
  if(n>4&&tall&&modes.includes('tall'))return 'tall';
 }
 return S.modes(n)[0];
}

function styleGlyph(gs,c,style,preferredSealieCp=null){
 if(style==='sealie'){
  if(preferredSealieCp!=null){
   const exact=gs.find(g=>g.character===c&&g.workKey==='sealie'&&g.localOutline?.ok&&g.localOutline.codePoint===preferredSealieCp);
   if(exact)return exact;
  }
  return gs.find(g=>g.character===c&&g.workKey==='sealie'&&g.localOutline?.ok&&g.provenance?.bundledKey==='sealie')||null;
 }
 if(style==='wenkai'){
  return gs.find(g=>g.character===c&&g.workKey==='wenkai'&&g.localOutline?.ok&&g.provenance?.bundledKey==='wenkai')||null;
 }
 return null;
}

function assign(p,g,auto=true){
 if(g&&g.character!==p.char)p.resolved=g.character;
 else delete p.resolved;
 p.glyph=g?.id||null;p.variant='balanced';p.nodes=null;p.variantNodes={};
 p.autoForm=auto;p.fontStatus=null;p.fontFailure=null;delete p.pendingFont;delete p.sourceForm;delete p.customForm;delete p.legacyRef;
}
function pinned(p){return !!p.pendingFont||!!p.sourceForm||!!p.legacyRef||p.autoForm===false}
function editedOccurrence(p){return !!p.weightOffset||hasStretch(p)||pinned(p)||p.sealieCp!=null||p.scale!==.94||p.rotation!==0||p.dx!==0||p.dy!==0||p.lobeFill!=null||p.polarity!=='red'}

function applyStyle(s,style,gs){
 if(!STYLES.includes(style))throw Error('unknown style');
 s.style=style;
 for(const p of s.positions){
  if(pinned(p))continue;
  assign(p,styleGlyph(gs,p.char,style,style==='sealie'?p.sealieCp:null),true);
 }
 return s;
}

function applyPreset(s,presetId,gs){
 const preset=getPreset(presetId);if(!preset)throw Error('unknown style');
 s.preset=preset.id;s.weight=preset.weight;
 return s;
}
function applyFont(s,selection,forms){
 s.fontChoice=clone(selection);
 s.style=STYLES.includes(selection.key)?selection.key:'local';
 s.positions.forEach((p,i)=>{
  delete p.sealieCp;
  const g=forms[i];
  assign(p,g&&readings(p.char).includes(g.character)?g:null,true);
 });
 return s;
}

function create(gs=[],text='王安',presetId='sealie-classic'){
 const s=S.create(text);
 const preset=getPreset(presetId)||PRESETS[0];
 Object.assign(s,{
  preset:preset.id,style:preset.style,fitVersion:'affine1',layoutPrefs:{},
  curveFit:preset.curveFit,border:preset.border,borderVariation:preset.borderVariation,
  borderSeed:1,borderKind:preset.borderKind,wear:preset.wear,wearSeed:17,
  weight:preset.weight,gap:preset.gap,ink:preset.ink,guides:false
 });
 for(const p of s.positions){
  p.scale=.94;p.polarity=preset.polarity;
  assign(p,styleGlyph(gs,p.char,s.style),true);
 }
 return s;
}

function setShape(s,shape){
 if(!SHAPES.includes(shape)&&!(shape==='custom'&&S.validCustomOutline(s.customOutline)))throw Error('unknown face');
 s.layoutPrefs[s.shape+':'+s.positions.length]=s.layout;
 s.shape=shape;
 const old=s.layoutPrefs[shape+':'+s.positions.length];
 s.layout=S.availableModes(s).includes(old)?old:recommend(s);
 if(s.borderKind==='double'&&!convex(S.faceGeometry(s).poly))s.borderKind='single';
 return s;
}
function setCustomOutline(s,points){
 if(!S.validCustomOutline(points))throw Error('invalid-outline');
 const trial=clone(s);trial.customOutline=clone(points);
 delete trial.faceEdits.custom;
 setShape(trial,'custom');
 trial.layout=recommend(trial);trial.layoutPrefs['custom:'+trial.positions.length]=trial.layout;
 if(S.validateFace(S.faceGeometry(trial).poly))throw Error('invalid-outline');
 Object.assign(s,trial);
 return s;
}
function setLayout(s,layout){if(!S.availableModes(s).includes(layout))throw Error('layout');s.layout=layout;s.layoutPrefs[s.shape+':'+s.positions.length]=layout;return s}
function customLocalWorkflow(s,gs){return s.style==='local'&&s.positions.some(p=>p.pendingFont||gs.some(g=>g.id===p.glyph&&g.localOutline&&!g.provenance?.bundledDefault))}

function setText(s,plan,map,gs,replaceTemplate=false){
 const old=new Set(s.positions.map(p=>p.id)),n=s.positions.length,customLocal=customLocalWorkflow(s,gs);
 const defaultPol=polarity(s)==='white'?'white':'red';
 const slots=s.positions;
 if(replaceTemplate)s.positions=[];
 S.applyInscription(s,plan,map);
 for(const [i,p] of s.positions.entries()){
  if(!old.has(p.id)){
   p.scale=.94;p.polarity=replaceTemplate&&slots[i]?slots[i].polarity:defaultPol;
   assign(p,s.fontChoice?null:customLocal?null:styleGlyph(gs,p.char,s.style),!!s.fontChoice||!customLocal);
  }
 }
 if(n!==s.positions.length){const prior=s.layoutPrefs[s.shape+':'+s.positions.length];s.layout=S.availableModes(s).includes(prior)?prior:recommend(s)}
 return s;
}

function choose(s,gs,id){
 const g=gs.find(q=>q.id===id),p=S.position(s);
 if(!g||!readings(p.char).includes(g.character))return false;
 if(p.glyph===id)return true;
 if(g.provenance?.bundledKey==='sealie'){
  p.sealieCp=g.localOutline.codePoint;
  assign(p,g,true);
 }else{
  assign(p,g,false);
  if(g.legacyRef){p.legacyRef=clone(g.legacyRef);p.variant=g.legacyVariant}
 }
 return true;
}
function autoForm(s,gs){const p=S.position(s);delete p.sealieCp;assign(p,styleGlyph(gs,p.char,s.style),true)}
function setPolarity(s,k){if(!['red','white','mixed'].includes(k))throw Error('polarity');s.positions.forEach((p,i)=>p.polarity=k==='mixed'?(i%2?'white':'red'):k)}
function polarity(s){return s.positions.every(p=>p.polarity==='red')?'red':s.positions.every(p=>p.polarity==='white')?'white':'mixed'}
// Reset placement, size and rotation while preserving polarity and the chosen form.
function resetSize(p){p.scale=.94;delete p.stretchX;delete p.stretchY;delete p.stretchUnlocked}
function resetPlacement(p){resetSize(p);Object.assign(p,{rotation:0,dx:0,dy:0});delete p.lobeFill}

function random(seed){let a=seed>>>0;return ()=>{a=(Math.imul(a,1664525)+1013904223)>>>0;return a/4294967296}}
function hash(str){let n=2166136261;for(const c of str)n=Math.imul(n^c.charCodeAt(0),16777619);return n>>>0}

function borderPlan(s,face){
 const n=face.length,rng=random(s.borderSeed),knots=Array.from({length:16},()=>rng()*2-1),amt=clamp(s.borderVariation,0,1),width=s.borderKind==='none'?0:s.border;
 const jitter=face.map(([x,y],i)=>{const u=i*knots.length/n,j=Math.floor(u),v=u-j,k=v*v*(3-2*v),d=(knots[j%knots.length]*(1-k)+knots[(j+1)%knots.length]*k)*.38*amt,len=Math.hypot(x-50,y-50)||1;return [x+(x-50)*d/len,y+(y-50)*d/len]});
 const outer=S.validateFace(jitter)===null?jitter:face,limited=outer!==jitter;
 const inner=s.borderKind==='double'&&width>0?inset(face,width+1.1):null;
 const doubleOK=!!inner&&inner.length>=3&&S.validateFace(inner)===null;
 const clearance=width===0?.65:doubleOK?width+1.1+width*.29+.95:width/2+.95;
 return {outer,inner:doubleOK?inner:null,width,clearance,limited,doubleLimited:s.borderKind==='double'&&!doubleOK&&width>0};
}

function lobeCores(r){
 if(convex(r.poly))return [r.poly];
 const [l,t,z,b]=S.bounds(r.poly),side=Math.sign(signed(r.poly)),out=[];
 let core=[[l,t],[z,t],[z,b],[l,b]];
 for(let i=0;i<r.poly.length&&core.length;i++)core=clipEdge(core,r.poly[i],r.poly[(i+1)%r.poly.length],side);
 if(core.length>=3&&convex(core))out.push(core);
 for(let f=.02;f<=.38;f+=.02){
  const upper=r.tier===0||r.tier==null&&r.index===0,y=upper?b-(b-t)*f:t+(b-t)*f;
  const cap=clipEdge(r.poly,[l,y],[z,y],upper?-1:1);
  if(cap.length>=3&&convex(cap)){out.push(cap);break}
 }
 return out;
}

const pointCache=new WeakMap();
function hull(points){
 const sorted=points.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]).filter((q,i,all)=>!i||q[0]!==all[i-1][0]||q[1]!==all[i-1][1]);
 if(sorted.length<3)return sorted;
 const half=seq=>{const result=[];for(const q of seq){while(result.length>=2&&cross(result.at(-2),result.at(-1),q)<=0)result.pop();result.push(q)}return result.slice(0,-1)};
 return [...half(sorted),...half(sorted.slice().reverse())];
}
function fontPoints(o){
 if(pointCache.has(o))return pointCache.get(o);
 const d=o.svg.centeredPathD;
 if(!/^[MLCQZ\d.\-+eE\s]+$/.test(d))return null;
 const ns=(d.match(/[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:e[-+]?\d+)?/gi)||[]).map(Number);
 if(ns.length<6||ns.length%2||ns.some(v=>!Number.isFinite(v)))return null;
 const points=hull(Array.from({length:ns.length/2},(_,i)=>[ns[i*2],ns[i*2+1]]));pointCache.set(o,points);return points;
}

function fitFontCore(core,r,p,points,stretch,margin,face=null,innerMargin=margin){
 const angle=p.rotation*Math.PI/180,c=Math.cos(angle),sn=Math.sin(angle),side=Math.sign(signed(core));
 const uv=points.map(([x,y])=>[x*stretch*c-y*sn,x*stretch*sn+y*c]),[l,t,z,b]=S.bounds(uv),cb=S.bounds(core);
 const edges=core.map((a,i)=>{const b=core[(i+1)%core.length],len=Math.hypot(b[0]-a[0],b[1]-a[1]);if(len<1e-8)return null;const support=uv.reduce((min,q)=>Math.min(min,side*((b[0]-a[0])*q[1]-(b[1]-a[1])*q[0])/len),Infinity);const external=face&&edgeDistance([(a[0]+b[0])/2,(a[1]+b[1])/2],face)<1e-5;return {a,b,support,len,margin:face&&!external?innerMargin:margin}}).filter(Boolean);
 const feasible=k=>{let q=core;for(const e of edges){q=clipEdge(q,e.a,e.b,side,e.margin-k*e.support);if(q.length<3)return []}return q};
 let lo=0,hi=Math.min((cb[2]-cb[0])/(z-l),(cb[3]-cb[1])/(b-t));
 if(!Number.isFinite(hi)||hi<=0)return null;
 for(let i=0;i<20;i++){const k=(lo+hi)/2;if(feasible(k).length>=3)lo=k;else hi=k}
 const centers=feasible(lo);if(lo<=0||centers.length<3)return null;
 const mean=axis=>centers.reduce((sum,q)=>sum+q[axis],0)/centers.length,baseX=mean(0),baseY=mean(1),k=lo*p.scale;
 const rb=S.bounds(r.poly),dx=p.dx*(rb[2]-rb[0])/5,dy=p.dy*(rb[3]-rb[1])/5;
 const valid=(x,y)=>edges.every(e=>side*cross(e.a,e.b,[x,y])/e.len+k*e.support>=e.margin-1e-7);
 let f=1;while(f>.001&&!valid(baseX+dx*f,baseY+dy*f))f/=2;if(!valid(baseX+dx*f,baseY+dy*f))f=0;
 const x=baseX+dx*f,y=baseY+dy*f;if(!valid(x,y))return null;
 if(face){const outline=hull(uv.map(([u,v])=>[x+k*u,y+k*v]));if(outline.some(q=>!S.inPoly(q,face)||edgeDistance(q,face)<margin-1e-5)||face.some(q=>edgeDistance(q,outline)<margin-1e-5))return null;}
 return {x,y,k,angle,stretch,rect:[x+k*l,y+k*t,x+k*z,y+k*b],valid:true,offsetLimited:f<1&&(p.dx!==0||p.dy!==0),core,innerMargin:face?innerMargin:margin,outerMargin:margin};
}

function fitGourdCore(r,p,points,stretch,margin,face=null,innerMargin=margin){
 let best=null;
 const support=hull(points);
 for(const core of lobeCores(r)){
  const candidate=fitFontCore(core,r,p,support,stretch,margin,face,innerMargin)||(face?fitFontCore(core,r,p,support,stretch,margin):null);
  if(!candidate)continue;
  const a=candidate.rect,score=(a[2]-a[0])*(a[3]-a[1]);
  if(!best||score>best.score)best={...candidate,score};
 }
 return best;
}

function boundedStretch(r,w,h,fill,low=.82,high=1.42){
 const [l,t,z,b]=S.bounds(r.poly);
 return 1+clamp(fill,0,1)*(clamp((z-l)/(b-t)*h/w,low,high)-1);
}

function adaptiveFit(s){return s.fitVersion==='affine1'&&['square','circle','gourd','oval','rectangle','fish','custom'].includes(s.shape)&&s.positions.length>=1}

// Map each complete contour through an upright, monotone coordinate map.
// Both endpoints of the blend occupy the same convex inset. Horizontal
// distances remain positive at every height, including through counters.
function contourPlacement(s,r,g,border,face,points,margin,innerMargin){
 const p=r.position,o=g.localOutline,angle=p.rotation*Math.PI/180,c=Math.cos(angle),sn=Math.sin(angle);
 const rotate=([x,y])=>[x*c-y*sn,x*sn+y*c];
 const [a,d,z,e]=S.bounds(points.map(rotate)),w=z-a,h=e-d;
 if(!(w>0&&h>0))return null;
 let best=null;
 for(const core of lobeCores(r)){
  let safe=core;
  const side=Math.sign(signed(core));
  for(let i=0;i<core.length&&safe.length>=3;i++){
   const A=core[i],B=core[(i+1)%core.length];
   const outer=edgeDistance([(A[0]+B[0])/2,(A[1]+B[1])/2],face)<1e-5;
   safe=clipEdge(safe,A,B,side,outer?margin:Math.max(innerMargin,margin*.72));
  }
  if(safe.length<3)continue;
  const [l,t,right,b]=S.bounds(safe);
  const transposed=safe.map(([x,y])=>[y,x]),span=y=>polySpanY(transposed,y);
  // Trim extreme tips so narrow shoulders never collapse a stroke.
  const minWidth=(right-l)*.40;
  const edge=(from,to)=>{for(let i=0;i<40;i++){const y=from+(to-from)*i/40,q=span(y);if(q&&q[1]-q[0]>=minWidth)return y}return to};
  const top=edge(t,(t+b)/2),bottom=edge(b,(t+b)/2);
  if(bottom<=top)continue;
  const base=fitFontCore(safe,r,p,points,1,0);
  if(!base)continue;
  const score=(right-l)*(bottom-top);
  if(!best||score>best.score)best={safe,span,top,bottom,base,score};
 }
 if(!best)return null;
 const {span,top,bottom,base}=best,blend=clamp(p.lobeFill??s.curveFit,0,1);
 const map=q=>{
  const [x,y]=rotate(q),u=.5+((x-a)/w-.5)*p.scale,v=.5+((y-d)/h-.5)*p.scale;
  const yy=top+(bottom-top)*v,[left,right]=span(yy),xx=left+(right-left)*u;
  return [(1-blend)*(base.x+base.k*x)+blend*xx,(1-blend)*(base.y+base.k*y)+blend*yy];
 };
 const tokens=o.svg.centeredPathD.match(/[MLCQZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)(?:e[-+]?\d+)?/gi);
 const loops=[];let loop=null,current=null,start=null,i=0;
 const point=()=>[Number(tokens[i++]),Number(tokens[i++])];
 const segment=(end,control=null,control2=null)=>{
  const from=current,dist=Math.hypot(end[0]-from[0],end[1]-from[1])+(control?Math.hypot(control[0]-from[0],control[1]-from[1]):0)+(control2?Math.hypot(control2[0]-control[0],control2[1]-control[1]):0);
  const steps=Math.max(control?4:1,Math.ceil(dist/(Math.min(w,h)*.025)));
  for(let j=1;j<=steps;j++){const t=j/steps,u=1-t;loop.push(map(from.map((v,k)=>control2?u*u*u*v+3*u*u*t*control[k]+3*u*t*t*control2[k]+t*t*t*end[k]:control?u*u*v+2*u*t*control[k]+t*t*end[k]:u*v+t*end[k])))}
  current=end;
 };
 while(i<tokens.length){
  const cmd=tokens[i++];
  if(cmd==='M'){current=start=point();loop=[map(current)];loops.push(loop)}
  else if(cmd==='L')segment(point());
  else if(cmd==='Q'){const control=point();segment(point(),control)}
  else if(cmd==='C'){const control=point(),control2=point();segment(point(),control,control2)}
  else if(cmd==='Z'){segment(start);loop.pop()}
  else return null;
 }
 const rect=S.bounds(loops.flat()),x=(rect[0]+rect[2])/2,y=(rect[1]+rect[3])/2;
 if(!loops.length||!loops.every(loop=>loop.every(q=>q.every(Number.isFinite)&&S.inPoly(q,r.poly)&&S.inPoly(q,face))))return null;
 return {contours:loops,valid:true,limited:false,mode:'contour-font',rect,fontFit:{x,y,k:1,stretch:1,angle,valid:true,rect},contourPath:S.loopsPath(loops.map(loop=>loop.map(q=>[q[0]-x,q[1]-y])))};
}

// Original polygon fit for the recovered square legacy composition. Keep
// the original coordinates (including its contour warp) for lossless reopen.
const weightFor=(s,p)=>s.weight+(p.weightOffset??0);
function legacySourcePlacement(s,r,g,border,face){
 const p=r.position,loops=g.legacyLoops,bb=S.bounds(loops.flat()),w=bb[2]-bb[0],h=bb[3]-bb[1],weight=Math.max(0,weightFor(s,p))/2;
 const safe=clipConvex(inset(r.poly,.55+weight),face,border.clearance+weight);
 const usable=safe.length>=3&&Math.abs(signed(safe))>1,base=S.fit(usable?{...r,poly:safe}:r,bb,p);
 if(!base.valid||!usable)return {valid:false,limited:true,mode:'no-fit',rect:base.rect};
 let result=S.transformed(loops,base),limited=base.offsetLimited;
 const blend=clamp(s.curveFit,0,1),span=x=>polySpanY(safe,x);
 if(blend>0){
  const [l,t,z,b]=S.bounds(safe);
  const nearEdge=(a,end,min)=>{let x=a+(end-a)*.015;for(let i=0;i<28;i++){const y=span(x);if(y&&y[1]-y[0]>=min)return x;x+=(end-x)*.075}return x};
  const xl=nearEdge(l,(l+z)/2,(b-t)*.23),xr=nearEdge(z,(l+z)/2,(b-t)*.23);
  if(xr-xl>.3&&span(xl)&&span(xr)){
   const cx=(bb[0]+bb[2])/2,cy=(bb[1]+bb[3])/2,c=Math.cos(base.angle),sn=Math.sin(base.angle);
   const rw=Math.abs(c)*w+Math.abs(sn)*h,rh=Math.abs(sn)*w+Math.abs(c)*h;
   const rotate=([x,y])=>[(x-cx)*c-(y-cy)*sn,(x-cx)*sn+(y-cy)*c];
   const limit=(1-p.scale)/2,dx=clamp(p.dx*.14,-limit,limit),dy=clamp(p.dy*.14,-limit,limit);
   limited=limited||Math.abs(dx-p.dx*.14)>1e-6||Math.abs(dy-p.dy*.14)>1e-6;
   const map=q=>{const [x,y]=rotate(q),u=.003+.994*clamp(.5+p.scale*x/rw+dx,0,1),v=.003+.994*clamp(.5+p.scale*y/rh+dy,0,1),xx=xl+(xr-xl)*u,[lo,hi]=span(xx),yy=lo+(hi-lo)*v;return [base.x+base.k*x+(xx-base.x-base.k*x)*blend,base.y+base.k*y+(yy-base.y-base.k*y)*blend]};
   result=loops.map(L=>L.flatMap((a,i)=>{const b=L[(i+1)%L.length],u=rotate(a),v=rotate(b),steps=Math.max(1,Math.ceil(Math.max(Math.abs(v[0]-u[0])/rw,Math.abs(v[1]-u[1])/rh)/.022));return Array.from({length:steps},(_,j)=>map([a[0]+(b[0]-a[0])*j/steps,a[1]+(b[1]-a[1])*j/steps]))}));
  }
 }
 return {legacyLoops:result,valid:true,limited,mode:'legacy-source',rect:S.bounds(result.flat())};
}
function fontPlacement(s,r,g,border,face){
 if(g.legacyLoops&&s.fitVersion==='legacy'&&s.shape==='square'&&s.layout==='side')return legacySourcePlacement(s,r,g,border,face);
 const p=r.position,o=g.localOutline,[w,h]=[o.svg.localWidth,o.svg.localHeight],bb=[-w/2,-h/2,w/2,h/2];
 const weight=Math.max(0,weightFor(s,p));
 const margin=border.clearance+weight/2+.45;
 const innerMargin=Math.max(.55,s.gap/2)+weight/2;
 const points=o.svg.stroke?null:fontPoints(o);
 let fallback=null;
 if(points?.length>=3&&['embrace','flow'].includes(s.layout)){
  const placement=contourPlacement(s,r,g,border,face,points,margin,innerMargin);
  if(placement)return placement;
 }
 if(points?.length>=3&&(adaptiveFit(s)||(['circle','fish','gourd','oval'].includes(s.shape)&&s.positions.length>1))){
  const fill=s.shape==='gourd'&&p.lobeFill!=null?p.lobeFill:s.curveFit;
  const stretch=s.positions.length>1||['gourd','fish','oval','rectangle'].includes(s.shape)?boundedStretch(r,w,h,fill,.82,1.42):1;
  const fit=fitGourdCore(r,p,points,stretch,margin,face,innerMargin);
  if(fit){
   // A traced concavity can leave a tiny convex kernel even when a large
   // rectangle fits elsewhere in the same region.
   if(s.shape==='custom'&&!convex(r.poly))fallback=S.fit(r,bb,p,margin);
   const area=q=>(q.rect[2]-q.rect[0])*(q.rect[3]-q.rect[1]);
   const safeFallback=fallback?.valid&&S.containsRect(face,fallback.rect.map((v,i)=>v+(i<2?-margin:margin)));
   if(!safeFallback||area(fit)>=area(fallback))return {loops:[],valid:true,limited:fit.offsetLimited,mode:'adaptive-font-affine',rect:fit.rect,fontFit:fit,stretch:fit.stretch};
  }
 }
 const base=fallback||S.fit(r,bb,p,margin);
 if(s.shape==='custom'&&base.valid&&!S.containsRect(face,base.rect.map((v,i)=>v+(i<2?-margin:margin))))base.valid=false;
 return {loops:[],valid:base.valid,limited:base.offsetLimited,mode:'font-uniform',rect:base.rect,fontFit:base,stretch:1};
}

// Pure Latin horizontal inscriptions: align lowercase x-height, caps, ascenders,
// and descenders to a shared typographic baseline & uniform scale per row using
// each glyph's exact rawViewBox metrics from ttf-outline.js. Zero effect on CJK.
function isPureLatinHorizontal(s){
 return s.order!=='colRTL'&&s.positions.length>1&&S.latinText(S.inscriptionText(s));
}

function polySpanY(poly,x){
 const ys=[];
 for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length],d=b[0]-a[0];
  if(x<Math.min(a[0],b[0])-1e-7||x>Math.max(a[0],b[0])+1e-7)continue;
  if(Math.abs(d)<1e-8){ys.push(a[1],b[1]);continue}
  ys.push(a[1]+(b[1]-a[1])*clamp((x-a[0])/d,0,1));
 }
 return ys.length?[Math.min(...ys),Math.max(...ys)]:null;
}

function applyLatinBaseline(s,items,face,border){
 const validItems=items.filter(it=>it.glyph?.localOutline?.ok&&Array.isArray(it.glyph.localOutline.svg?.rawViewBox)&&it.body.length>=3);
 if(validItems.length<2)return null;
 const margin=border.clearance+s.weight/2+.45;
 const innerMargin=Math.max(.55,s.gap/2)+s.weight/2;

 // Compute shared typographic vertical band (y=0 is baseline in SVG font coords)
 let bandTop=Infinity,bandBottom=-Infinity;
 for(const it of validItems){
  const vb=it.glyph.localOutline.svg.rawViewBox;
  bandTop=Math.min(bandTop,vb[1]);
  bandBottom=Math.max(bandBottom,vb[1]+vb[3]);
 }
 const bandH=bandBottom-bandTop;
 if(!(bandH>0))return null;
 const bandMidY=(bandTop+bandBottom)/2;

 // Fit each Latin glyph's full shared-band bounding hull isotropically (stretch=1)
 const bandFits=new Map();
 for(const it of validItems){
  const o=it.glyph.localOutline,w=o.svg.localWidth,vb=o.svg.rawViewBox;
  const rawMidY=vb[1]+vb[3]/2;
  const bandPts=[[-w/2,-bandH/2],[w/2,-bandH/2],[w/2,bandH/2],[-w/2,bandH/2]];
  const unitP={...it.position,scale:1,dx:0,dy:0};
  const fit=fitGourdCore({...it.region,poly:it.body},unitP,bandPts,1,margin,face,innerMargin);
  if(!fit)return null;
  const rowKey=it.region.row!=null?`r${it.region.row}`:`y${Math.round(((it.region.rect[1]+it.region.rect[3])/2)/4)}`;
  bandFits.set(it.position.id,{fit,rawMidY,dyFont:rawMidY-bandMidY,w,h:o.svg.localHeight,rowKey,o});
 }

 // Group by row and harmonize scale across rows so lowercase/caps share exact typography
 const rows=new Map();
 for(const it of validItems){
  const bf=bandFits.get(it.position.id);
  if(!rows.has(bf.rowKey))rows.set(bf.rowKey,[]);
  rows.get(bf.rowKey).push({it,bf});
 }
 const rowMinK=new Map();
 let globalMinK=Infinity;
 for(const [rk,list] of rows.entries()){
  const mk=Math.min(...list.map(x=>x.bf.fit.k));
  rowMinK.set(rk,mk);
  globalMinK=Math.min(globalMinK,mk);
 }

 // Use one unified font scale across all rows of a Latin inscription so
 // lowercase x-height (e.g. 'o' on row 1 and 'e' on row 2) matches exactly.
 const placements=new Map();
 for(const [rk,list] of rows.entries()){
  const kShared=globalMinK;
  // Pick the common rowY closest to the seal center (50) among the row's
  // individually safe band centers (e.g. widest outer letter 'R' on an oval).
  // Center letters have more vertical headroom, so matching the tightest
  // shoulder-constrained y keeps all letters on one crisp baseline inside face.
  const rowY=list.slice().sort((a,b)=>Math.abs(a.bf.fit.y-50)-Math.abs(b.bf.fit.y-50))[0].bf.fit.y;
  for(const {it,bf} of list){
   const p=it.position,k=kShared*Math.min(1,p.scale);
   const pts=fontPoints(bf.o);
   const angle=p.rotation*Math.PI/180,c=Math.cos(angle),sn=Math.sin(angle);
   const checkSafe=(gx,gy)=>{
    if(!pts?.length)return true;
    const outline=hull(pts.map(([u,v])=>[gx+k*(u*c-v*sn),gy+k*(u*sn+v*c)]));
    return outline.every(q=>S.inPoly(q,face)&&edgeDistance(q,face)>=margin-1e-4);
   };
   const candY=rowY+k*bf.dyFont;
   const gx=bf.fit.x;
   const gy=checkSafe(gx,candY)?candY:(bf.fit.y+k*bf.dyFont);
   const hw=(Math.abs(c)*bf.w+Math.abs(sn)*bf.h)*k/2;
   const hh=(Math.abs(sn)*bf.w+Math.abs(c)*bf.h)*k/2;
   const rect=[gx-hw,gy-hh,gx+hw,gy+hh];
   placements.set(p.id,{
    loops:[],valid:true,limited:false,mode:'latin-baseline',rect,stretch:1,
    fontFit:{x:gx,y:gy,k,angle,stretch:1,rect,valid:true,offsetLimited:false,baselineY:rowY-k*bandMidY}
   });
  }
 }
 return placements;
}

const hasStretch=p=>(p.stretchX??1)!==1||(p.stretchY??1)!==1;
const applyMatrix=([a,b,c,d,e,f],[x,y])=>[a*x+c*y+e,b*x+d*y+f];
function stretchPlacement(m,p){
 const sx=p.stretchX??1,sy=p.stretchY??1,angle=p.rotation*Math.PI/180,c=Math.cos(angle),sn=Math.sin(angle);
 const [l,t,r,b]=m.rect,cx=(l+r)/2,cy=(t+b)/2;
 const a=sx*c*c+sy*sn*sn,d=sx*sn*sn+sy*c*c,off=(sx-sy)*c*sn;
 const matrix=[a,off,off,d,cx-a*cx-off*cy,cy-off*cx-d*cy];
 m.stretchMatrix=matrix;
 m.rect=S.bounds([[l,t],[r,t],[r,b],[l,b]].map(q=>applyMatrix(matrix,q)));
}
function scene(s,gs){
 const geometry=S.faceGeometry(s),face=geometry.poly,border=borderPlan(s,face);
 const rawRegions=S.cells(s).map(r=>{
  const p=r.position,glyph=gs.find(g=>g.id===p.glyph&&g.character===(p.resolved||p.char));
  const body=s.shape==='fish'?clipEdge(r.poly,[geometry.fishCut,0],[geometry.fishCut,100],1):r.poly;
  return {region:r,position:p,glyph,body};
 });
 const latinMap=isPureLatinHorizontal(s)?applyLatinBaseline(s,rawRegions,face,border):null;

 const regions=rawRegions.map(({region:r,position:p,glyph,body})=>{
  let m;
  if(!glyph?.localOutline?.ok){
   m={loops:[],valid:false,empty:!glyph,limited:false,mode:'empty',rect:S.bounds(r.poly)};
  }else if(body.length<3){
   m={loops:[],valid:false,limited:true,mode:'no-fit',rect:S.bounds(r.poly)};
  }else if(latinMap?.has(p.id)){
   m=latinMap.get(p.id);
  }else{
   m=fontPlacement(s,{...r,poly:body,position:{...p,scale:Math.min(1,p.scale),dx:0,dy:0}},glyph,border,face);
  }
  if(m.valid&&p.scale>1){
   const cx=(m.rect[0]+m.rect[2])/2,cy=(m.rect[1]+m.rect[3])/2,k=p.scale;
   if(m.legacyLoops)m.legacyLoops=m.legacyLoops.map(L=>L.map(([x,y])=>[cx+(x-cx)*k,cy+(y-cy)*k]));
   m.rect=m.rect.map((x,i)=>{const c=i%2?cy:cx;return c+(x-c)*k});
   if(m.fontFit)m.fontFit={...m.fontFit,x:cx+(m.fontFit.x-cx)*k,y:cy+(m.fontFit.y-cy)*k,k:m.fontFit.k*k,rect:m.rect};
  }
  if(m.valid&&(p.dx||p.dy)){
   const [l,t,z,b]=S.bounds(r.poly),dx=p.dx*(z-l)/3,dy=p.dy*(b-t)/3;
   if(m.legacyLoops)m.legacyLoops=m.legacyLoops.map(L=>L.map(([x,y])=>[x+dx,y+dy]));
   m.rect=m.rect.map((v,i)=>v+(i%2?dy:dx));
   if(m.fontFit)m.fontFit={...m.fontFit,x:m.fontFit.x+dx,y:m.fontFit.y+dy,rect:m.rect};
   m.requestedTranslation=[dx,dy];
  }
  if(m.valid&&hasStretch(p))stretchPlacement(m,p);
  if(m.valid&&(p.dx||p.dy||p.scale>1||hasStretch(p))){
   const pad=Math.max(0,weightFor(s,p))*Math.max(1,p.stretchX??1,p.stretchY??1)/2,expanded=m.rect.map((v,i)=>v+(i<2?-pad:pad));
   m.mayClip=!S.containsRect(face,expanded);
   const rim=pad+border.clearance;
   m.mayReachRim=!S.containsRect(face,m.rect.map((v,i)=>v+(i<2?-rim:rim)));
   m.mayLeaveField=p.polarity==='white'&&!S.containsRect(r.poly,expanded);
  }
  return {...r,glyph,placement:m};
 });
 for(let i=0;i<regions.length;i++)for(let j=i+1;j<regions.length;j++){
  const a=regions[i],b=regions[j],edited=r=>r.position.dx||r.position.dy||r.position.scale>1||hasStretch(r.position);
  if(!a.placement.valid||!b.placement.valid||!(edited(a)||edited(b)))continue;
  const A=a.placement.rect,B=b.placement.rect,pad=Math.max(0,weightFor(s,a.position)*Math.max(1,a.position.stretchX??1,a.position.stretchY??1),weightFor(s,b.position)*Math.max(1,b.position.stretchX??1,b.position.stretchY??1))/2;
  if(A[0]-pad<B[2]+pad&&B[0]-pad<A[2]+pad&&A[1]-pad<B[3]+pad&&B[1]-pad<A[3]+pad){a.placement.mayOverlap=true;b.placement.mayOverlap=true;}
 }
 return {face,border,regions};
}

const fmt=x=>Number(x.toFixed(3));
const dots=(seed,bbox,amount,limit=48)=>{
 if(amount<=0)return '';const rng=random(seed),[l,t,r,b]=bbox,w=r-l,h=b-t,parts=[];
 for(let i=0;i<limit;i++){const x=l+rng()*w,y=t+rng()*h,rank=rng(),rad=(.18+1.05*rng())*amount;if(rank>amount)continue;parts.push('<circle cx="'+fmt(x)+'" cy="'+fmt(y)+'" r="'+fmt(rad)+'" fill="black"/>')}
 return parts.join('');
};

function weightStroke(width,color){
 return width>0?' stroke="'+color+'" stroke-width="'+fmt(width)+'" stroke-linejoin="round"':'';
}
function layered(s,gs,prefix='seal',options={}){
 if(s.whole){
  const w=s.whole;
  const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" viewBox="'+esc(w.viewBox)+'" width="100" height="100"><title>'+esc(w.source.title)+'</title><metadata>'+esc(JSON.stringify(w.source))+'</metadata><g id="'+esc(prefix)+'-whole-impression" inkscape:groupmode="layer" inkscape:label="Whole source asset"><path id="'+esc(prefix)+'-whole-path" fill="#a63027" fill-rule="evenodd" d="'+esc(w.path)+'"/></g></svg>';
  return {svg,regions:[]};
 }
 const c=scene(s,gs),legacy=s.fitVersion==='legacy'&&c.regions.some(r=>r.placement.legacyLoops),precision=legacy?(x=>x):fmt,defs=[],layers=[],slots=[],grounds=[],groundPolys=[],reliefs=[],cuts=[],ink=esc(s.ink);
 const makeMask=(id,cut)=>{defs.push('<mask id="'+id+'" maskUnits="userSpaceOnUse" maskContentUnits="userSpaceOnUse" x="0" y="0" width="100" height="100" style="mask-type:luminance"><path d="M0 0H100V100H0Z" fill="white"/>'+cut+'</mask>');return ' mask="url(#'+id+')"';};
 const layer=(id,label,body,attrs='')=>'<g id="'+prefix+'-'+id+'" inkscape:groupmode="layer" inkscape:label="'+esc(label)+'"'+attrs+'>'+body+'</g>';
 const use=(id,target)=>'<use id="'+prefix+'-'+id+'" xlink:href="#'+target+'"/>';
 defs.push('<clipPath id="'+prefix+'-face-clip" clipPathUnits="userSpaceOnUse"><path d="'+S.polyPath(c.face)+'"/></clipPath>');
 for(const r of c.regions){
  const p=r.position,neg=p.polarity==='white',id=prefix+'-'+p.id,glyph=r.glyph,placed=r.placement;
  const f=placed.fontFit,color=neg?'black':ink,sx=f?.stretch??1,fillRule=glyph?.localOutline?.svg?.fillRule==='evenodd'?'evenodd':'nonzero';
  const label=(r.index+1)+' '+p.char,w=weightFor(s,p);
  const stroke=glyph?.localOutline?.svg.stroke;
  const pathAttr=' id="'+id+'-glyph" inkscape:label="'+esc('Move '+label+' ('+(neg?'intaglio':'relief')+')')+'" pointer-events="all"'+(stroke||w<0?'':' fill="'+color+'"');
  let mark='';
  if(stroke&&f?.valid){
   const width=Math.max(.001,stroke+w/f.k);
   const transform='translate('+fmt(f.x)+' '+fmt(f.y)+') rotate('+p.rotation+') scale('+f.k+')';
   mark='<path'+pathAttr+' transform="'+transform+'" d="'+esc(glyph.localOutline.svg.centeredPathD)+'" fill="none" stroke="'+color+'" stroke-width="'+width+'" stroke-linecap="round" stroke-linejoin="round"/>';
  }else if(placed.legacyLoops){
   mark='<path'+pathAttr+' d="'+S.loopsPath(placed.legacyLoops)+'" fill-rule="evenodd"'+weightStroke(w,color)+'/>';
  }else if(placed.contourPath){
   const transform='translate('+fmt(f.x)+' '+fmt(f.y)+') scale('+fmt(f.k)+')';
   mark='<path'+pathAttr+' data-contour-transform="true" transform="'+transform+'" d="'+placed.contourPath+'" fill-rule="'+fillRule+'"'+weightStroke(w/f.k,color)+'/>';
  }else if(f?.valid&&glyph?.localOutline){
   // Rounding a small pixel-to-face scale can shift a high-resolution trace noticeably.
   const kx=glyph.customRecord?f.k*sx:precision(f.k*sx);
   const ky=glyph.customRecord?f.k:precision(f.k);
   const transform='translate('+precision(f.x)+' '+precision(f.y)+') rotate('+p.rotation+') scale('+kx+' '+ky+')';
   mark='<path'+pathAttr+' data-font-transform="true" transform="'+transform+'" d="'+esc(glyph.localOutline.svg.centeredPathD)+'" fill-rule="'+fillRule+'"'+weightStroke(w/(f.k*Math.max(1,sx)),color)+'/>';
  }
  if(mark&&w<0&&!stroke){
   const localWidth=placed.legacyLoops?-w:-w/(f.k*(placed.contourPath?1:Math.max(1,sx)));
   // Stroke the same editable contour in a luminance mask, removing its inside edge.
   // Referencing the path keeps its transform and outline edits synchronized.
   const thin=makeMask(id+'-thin-mask','<use xlink:href="#'+id+'-glyph" fill="none" stroke="black" stroke-width="'+fmt(localWidth)+'" stroke-linejoin="round"/>');
   mark='<g fill="'+color+'"'+thin+'>'+mark+'</g>';
  }
  if(mark&&placed.stretchMatrix)mark='<g data-occurrence-stretch="true" transform="matrix('+placed.stretchMatrix.map(x=>Number(x.toFixed(6))).join(' ')+')">'+mark+'</g>';
  if(mark){
   if(neg){groundPolys.push(r.poly);grounds.push('<path id="'+id+'-ground" d="'+S.polyPath(r.poly)+'" fill="'+ink+'"/>');cuts.push(use('cut-'+p.id,prefix+'-occ-'+p.id));}
   else reliefs.push(use('relief-'+p.id,prefix+'-occ-'+p.id));
  }
  const metadata=glyph?.localOutline?'<metadata>'+esc(JSON.stringify(glyph.provenance))+'</metadata>':'';
  slots.push(layer('occ-'+p.id,label+' ('+(neg?'intaglio':'relief')+')','<title>'+esc(label)+'</title>'+metadata+mark,' data-position="'+p.id+'" data-reading-index="'+(r.index+1)+'" data-character="'+esc(p.char)+'"'+(p.resolved?' data-resolved-character="'+esc(p.resolved)+'"':'')+' data-polarity="'+p.polarity+'"'+(glyph?' data-source="'+esc(glyph.id)+'"':'')+' data-empty="'+(!glyph||!placed.valid)+'" data-fit="'+(placed.valid?placed.mode:glyph?'unfit':'empty')+'"'));
 }
 if(s.gap===0&&groundPolys.length>1){
  const path=groundPolys.map(poly=>S.polyPath(signed(poly)<0?poly.slice().reverse():poly)).join('');
  grounds.splice(0,grounds.length,'<path id="'+prefix+'-joined-ground" d="'+path+'" fill="'+ink+'" fill-rule="nonzero"/>');
 }
 const damage=Wear.build(s,c),impressionMask=damage?makeMask(prefix+'-impression-wear',damage):'';
 const wear=dots(hash('face')^s.wearSeed,S.bounds(c.face),s.wear,240);
 const rimCut=grounds.length&&c.border.width>0?'<path d="'+S.polyPath(c.face)+'" fill="none" stroke="black" stroke-width="'+fmt(2*(c.border.clearance-.3))+'" stroke-linejoin="round"/>':'';
 const groundMask=rimCut?makeMask(prefix+'-field-clearance',rimCut):'';
 const mask=cuts.length||wear?makeMask(prefix+'-cut-mask',cuts.join('')+wear):'';
 layers.push(layer('face','Face and field (locked)','<g clip-path="url(#'+prefix+'-face-clip)"><g'+mask+'><g'+groundMask+'>'+grounds.join('')+'</g>'+reliefs.join('')+'</g></g>',' sodipodi:insensitive="true"'+impressionMask));
 const b=c.border,passes=[];
 if(b.width>0){
  const stroke=(poly,width,dash='')=>'<path d="'+S.polyPath(poly)+'" fill="none" stroke="'+ink+'" stroke-width="'+fmt(width)+'" stroke-linejoin="round" stroke-linecap="round"'+dash+'/>';
  passes.push(stroke(b.outer,b.width,s.borderKind==='broken'?' stroke-dasharray="10 1.6 17 1.1 8 1.8"':''));
  if(b.inner)passes.push(stroke(b.inner,b.width*.58));
 }
 if(s.shape==='square'&&(s.dividerX||s.dividerY)){
  const [left,top,right,bottom]=S.bounds(c.face);
  const x=fmt(left+(right-left)*s.splitX),y=fmt(top+(bottom-top)*s.splitY);
  const rule=(axis,path,width)=>layers.push(layer('divider-'+axis,'Divider',
   '<path d="'+path+'" fill="none" stroke="'+ink+'" stroke-width="'+fmt(width)+'"/>',impressionMask));
  if(s.dividerX&&['side','quarter'].includes(s.layout))rule('x','M'+x+' '+top+'V'+bottom,s.dividerX);
  if(s.dividerY&&['stack','quarter'].includes(s.layout))rule('y','M'+left+' '+y+'H'+right,s.dividerY);
 }
 const bwear=dots(hash('border')^s.wearSeed,S.bounds(c.face),s.wear,180),bmask=bwear&&passes.length?makeMask(prefix+'-border-wear',bwear):'';
 layers.push(layer('border','Border (independent)','<g'+bmask+'>'+passes.join('')+'</g>',' data-border="true"'+impressionMask));
 layers.push(layer('controls','Occurrence controls — select child paths',slots.join(''),' opacity="0"'));
 const frame=options.physical?S.dimensionFrame(s):null;
 const viewport=frame?'viewBox="'+frame.map(fmt).join(' ')+'" width="'+s.dimensions.width+'mm" height="'+s.dimensions.height+'mm"':'viewBox="0 0 100 100" width="100" height="100"';
 const svg='<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '+viewport+' role="img" aria-label="'+esc(options.label||'Seal composition')+'"><title>'+esc(options.label||'Seal composition')+'</title><desc>Border and each character occurrence are separately editable vector paths. Move child paths inside Occurrence controls.'+(damage?' Impression damage uses a live SVG mask simulating ink loss; cutter geometry requires path subtraction.':'')+'</desc><defs>'+defs.join('')+'</defs>'+layers.join('')+'</svg>';
 return {...c,svg};
}

function exportStatus(s,gs){
 if(s.whole)return {allowed:true,reason:"whole"};
 const selected=s.positions.filter(p=>p.glyph);
 if(s.positions.some(p=>p.pendingFont))return {allowed:false,reason:'font-reselect'};
 if(!selected.length)return {allowed:false,reason:'empty'};
 if(selected.length!==s.positions.length)return {allowed:false,reason:'missing'};
 if(selected.some(p=>!gs.some(g=>g.id===p.glyph&&g.character===(p.resolved||p.char)&&g.localOutline?.ok===true&&['local_truetype_outline','local_cff_outline','source_svg_outline','custom_form'].includes(g.provenance?.originKind))))return {allowed:false,reason:'missing'};
 if(scene(s,gs).regions.some(r=>!r.placement.valid))return {allowed:false,reason:'unfit'};
 return {allowed:true,reason:'local-draft'};
}

function artworkSVG(s,gs,_legacyPermission,notice=globalThis.SealUnicodeNotice){
 if(s.whole)return layered(s,gs,'seal').svg;
 if(!exportStatus(s,gs).allowed)throw Error('SVG export requires complete vector geometry');
 const used=s.positions.map(p=>gs.find(g=>g.id===p.glyph)).filter(Boolean);
 const mapped=used.some(g=>g.provenance?.ucdVersion);
 if(mapped&&!notice)throw Error('Unicode notice unavailable');
 const notices=[];
 if(used.some(g=>g.provenance?.bundledKey==='sealie'))notices.push('Sealie Regular v1.4.0 (SIL OFL 1.1; see LICENSE-OFL-Sealie.txt; Copyright 2026 ieb and Sealie contributors; staged OFL header: Panorama Gothic Seal Draft).');
 if(used.some(g=>g.provenance?.file?.sha256==='e8501dc9747190936a222576c9b0b6f918ff335afa5696c3fda3acba1a9574e2'))notices.push('CNS Shuowen EBAS, original staged TrueType binary (CMEX / FontForge 2004; no embedded license notice; exact SHA-256 recorded).');
 if(used.some(g=>g.provenance?.licenseNotice==='LICENSE-AGPL-SealSans.txt'))notices.push('Seal Sans Regular v1, original CFF font, GNU AGPL v3.0; see LICENSE-AGPL-SealSans.txt.');
 const kaiyuan=used.find(g=>g.provenance?.licenseNotice==='LICENSE-OFL-Kaiyuan.txt');
 if(kaiyuan)notices.push(kaiyuan.provenance.sourceNotice+' (SIL OFL 1.1; see LICENSE-OFL-Kaiyuan.txt).');
 const jingfeng=used.find(g=>g.provenance?.licenseNotice==='LICENSE-OFL-Jingfeng.txt');
 if(jingfeng)notices.push(jingfeng.provenance.sourceNotice+' See LICENSE-OFL-Jingfeng.txt.');
 const chongxi=used.find(g=>g.provenance?.licenseNotice==='LICENSE-CC-BY-ND-Chongxi.txt');
 if(chongxi)notices.push(chongxi.provenance.sourceNotice+' See LICENSE-CC-BY-ND-Chongxi.txt.');
 if(used.some(g=>g.provenance?.licenseNotice==='LICENSE-OFL-LXGW-Seal.txt'))notices.push('LXGW Seal alpha (original OFL 1.1 font; see LICENSE-OFL-LXGW-Seal.txt for copyright and Reserved Font Names).');
 if(used.some(g=>g.provenance?.bundledKey==='wenkai'))notices.push('LXGW WenKai Regular v1.530 (SIL OFL 1.1; see OFL.txt).');
 if(used.some(g=>['local_truetype_outline','local_cff_outline'].includes(g.provenance?.originKind)&&!g.provenance?.bundledDefault))notices.push('User-selected local font outlines (rights not verified by SealCraft).');
 for(const g of used.filter(g=>g.provenance?.originKind==='source_svg_outline'))notices.push(g.provenance.dataset+' — '+g.provenance.title+'; '+g.provenance.license+'; '+g.provenance.notice);
 const svg=layered(s,gs,'seal',{label:'SealCraft vector seal draft',physical:true}).svg;
 const sourceUsed=used.some(g=>g.sourceRecord||g.customRecord);
 const intro=sourceUsed?'Contour-following placements are modern geometric adaptations of character outlines. Each occurrence carries form provenance':'Contour-following placements are modern geometric adaptations of font outlines. Each occurrence carries font/correspondence provenance';
 const meta='SealCraft local vector draft. '+intro+' in its layer metadata; historical authenticity and publication rights are not independently certified. '+notices.join(' ')+(mapped?' '+notice:'');
 return svg.replace('<defs>',()=>'<metadata>'+esc(meta)+'</metadata><defs>');
}

return {appliedInscription:(s,text)=>!!s.whole||S.inscriptionText(s)===text,PRESETS,PRESET_IDS,getPreset,adaptiveFit,STYLES,SHAPES,BORDERS,DEFAULT_LOBE_FILL,clone,esc,convex,inset,clipConvex,edgeDistance,create,assign,pinned,editedOccurrence,applyStyle,applyPreset,applyFont,styleGlyph,setShape,setCustomOutline,setLayout,setText,customLocalWorkflow,choose,autoForm,setPolarity,polarity,resetPlacement,resetSize,recommend,scene,layered,borderPlan,exportStatus,artworkSVG,wearSettings:Wear.settings};
});
