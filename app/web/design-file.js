/* Versioned design persistence (v4 + legacy v1/v2/v3 compatibility from eiQnarEu).
   - Never embeds font bytes or unresolved historical assets.
   - Auto-restores bundled Sealie v1.4.0 (via indexed shards) and LXGW WenKai (by SHA-256).
   - User-selected third-party fonts require exact file reselection (no silent substitution).
   - A checksum-matched legacy source trace can be reopened with its original reference.
   - Other unresolved historical traces are rejected explicitly. */
(function(root,factory){
 const api=factory(
  typeof module!=='undefined'?require('./model'):root.Seal,
  typeof module!=='undefined'?require('./creator'):root.Creator,
  typeof module!=='undefined'?require('./font-route'):root.FontRoute,
  typeof module!=='undefined'?require('./source-forms'):root.SourceForms,
  typeof module!=='undefined'?require('./legacy-source'):root.LegacySource
 );
 if(typeof module!=='undefined')module.exports=api;else root.DesignFile=api;
})(globalThis,function(S,C,F,A,L){
'use strict';
const VERSION=4,LEGACY_VERSIONS=[1,2,3],MAX=4*1024*1024;
const BUNDLED_SHAS=Object.values(F.BUNDLED_HASHES);
const LEGACY_SOURCE_STYLES=['baseline','zhigu','banshou'];
const fail=code=>{throw Error(code)},ok=(v,code='INVALID_DESIGN')=>{if(!v)fail(code)},obj=x=>x&&typeof x==='object'&&!Array.isArray(x),str=(x,max=256)=>typeof x==='string'&&x.length<=max,num=(x,a,b)=>typeof x==='number'&&Number.isFinite(x)&&x>=a&&x<=b,integer=(x,a,b)=>Number.isInteger(x)&&num(x,a,b),sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x),one=(x,a)=>a.includes(x),keys=(x,allowed)=>{ok(obj(x)&&Object.keys(x).every(k=>allowed.includes(k)));return x};
const variants=['soft','balanced','strict'];
const globalRanges={splitX:[.32,.68],splitY:[.32,.68],gap:[0,3],border:[.2,3],curveFit:[0,1],borderVariation:[0,1],wear:[0,1],weight:[0,.8],borderSeed:[0,Number.MAX_SAFE_INTEGER],wearSeed:[0,Number.MAX_SAFE_INTEGER]};
const posRanges={scale:[.45,1.30],rotation:[-18,18],dx:[-1,1],dy:[-1,1],lobeFill:[0,1],weightOffset:[-4,2],stretchX:[.65,1.35],stretchY:[.65,1.35]};
const globalKeys=['dividerX','dividerY','shape','rectOrientation','faceEdits','layout','order','orderExplicit','inscriptionText','style','preset','fitVersion','layoutPrefs','borderKind','ink','guides','next','active','dimensions','customOutline','fontChoice','wearEffects',...Object.keys(globalRanges)];

function fontFile(f,requireHash=false){
 ok(obj(f)&&str(f.name)&&integer(f.size,1,100*1024*1024)&&(!requireHash||sha(f.sha256)),requireHash?'FONT_IDENTITY_UNAVAILABLE':'INVALID_FONT_REFERENCE');
 return {name:f.name,size:f.size,sha256:sha(f.sha256)?f.sha256:null};
}
const expectedUcd=()=>({version:F.info.ucd.unicodeVersion,sourceSha256:F.info.ucd.sourceSha256,licenseSha256:F.info.ucd.licenseSha256,associationStatus:'provisional'});

function fontRef(g){
 const v=g.provenance;
 return {
  kind:'font',file:fontFile(v.file,true),bundled:!!v.bundledDefault,
  ...(v.bundledKey?{bundledKey:v.bundledKey}:{}),
  faceIndex:v.faceIndex,route:v.route,scalar:g.localOutline.codePoint,glyphId:v.glyphId,
  ucd:v.ucdVersion?expectedUcd():null
 };
}

function validateRef(r){
 keys(r,['kind','file','bundled','bundledKey','faceIndex','route','scalar','glyphId','ucd']);
 ok(r.kind==='font'&&typeof r.bundled==='boolean'&&r.faceIndex===0&&one(r.route,['modern','mapped','direct'])&&integer(r.scalar,0,0x10ffff)&&!(r.scalar>=0xd800&&r.scalar<=0xdfff)&&integer(r.glyphId,1,65535));
 keys(r.file,['name','size','sha256']);
 fontFile(r.file,true);
 ok(!r.bundled||BUNDLED_SHAS.includes(r.file.sha256));
 if(r.bundledKey!==undefined)ok(one(r.bundledKey,Object.keys(F.BUNDLED_HASHES))&&r.bundled&&F.bundledKeyForSha(r.file.sha256)===r.bundledKey);
 const consulted=r.route==='mapped'||r.route==='direct'&&F.isEncodedSeal(r.scalar);
 if(consulted){
  const expected=expectedUcd();
  keys(r.ucd,Object.keys(expected));
  ok(Object.entries(expected).every(([k,v])=>r.ucd[k]===v),'UCD_REFERENCE_CHANGED');
 }else ok(r.ucd===null);
 return C.clone(r);
}

function validateLabel(ref,char){
 const lookup=F.candidates(null,char);ok(lookup.ok,'INVALID_FONT_INPUT');
 if(ref.route==='modern')ok(Array.from(char).length===1&&char.codePointAt(0)===ref.scalar,'INVALID_FONT_SCALAR');
 if(ref.route==='mapped')ok(lookup.candidates.some(c=>c.record.sealCp===ref.scalar),'INVALID_CANDIDATE');
}

function failure(p){
 const f=p.fontFailure;if(!f)return null;
 return {file:fontFile(f.file),code:String(f.code).slice(0,128),route:String(f.route||'').slice(0,128),message:String(f.message||'').slice(0,512)};
}

function encode(s,gs){
 if(s.whole){
  const raw=JSON.stringify({format:'SealCraft-design',version:VERSION,state:{whole:A.whole(s.whole)}},null,2);
  ok(new TextEncoder().encode(raw).byteLength<=MAX,'DESIGN_TOO_LARGE');
  return raw;
 }
 const state=Object.fromEntries(globalKeys.filter(k=>s[k]!==undefined).map(k=>[k,C.clone(s[k])]));
 state.fitVersion=s.fitVersion||'affine1';
 state.preset=s.preset||'custom';
 state.positions=s.positions.map(p=>{
  ok(!p.nodes&&!Object.keys(p.variantNodes??{}).length,'UNSUPPORTED_NODE_EDITS');
  const g=gs.find(x=>x.id===p.glyph&&x.character===(p.resolved||p.char));
  const custom=p.customForm||g?.customRecord;
  const form=custom?{kind:'custom',record:custom}:p.legacyRef?L.validate(p.legacyRef,p.char,p.variant):p.sourceForm?{kind:'source-svg',record:A.glyph(p.sourceForm).sourceRecord}:p.pendingFont?validateRef(p.pendingFont):g?.sourceRecord?{kind:'source-svg',record:g.sourceRecord}:g?.localOutline?fontRef(g):null;
  ok(!p.glyph||g,'UNKNOWN_FORM');
  return {
   id:p.id,char:p.char,...(p.resolved?{resolved:p.resolved}:{}),autoForm:p.autoForm,variant:p.variant||'balanced',polarity:p.polarity,
   ...Object.fromEntries(Object.keys(posRanges).filter(k=>p[k]!=null).map(k=>[k,p[k]])),
   ...(p.sealieCp!=null?{sealieCp:p.sealieCp}:{}),
   ...(p.stretchUnlocked!==undefined?{stretchUnlocked:p.stretchUnlocked}:{}),
   form,edits:{},failure:p.pendingFont?null:failure(p),status:p.pendingFont?null:p.fontStatus??null
  };
 });
 const raw=JSON.stringify({format:'SealCraft-design',version:VERSION,state},null,2);
 ok(new TextEncoder().encode(raw).byteLength<=MAX,'DESIGN_TOO_LARGE');
 decode(raw);
 return raw;
}

function parse(raw){
 ok(typeof raw==='string'&&raw.length<=MAX&&new TextEncoder().encode(raw).byteLength<=MAX,'DESIGN_TOO_LARGE');
 let doc;try{doc=JSON.parse(raw)}catch{fail('INVALID_JSON')}
 keys(doc,['format','version','state']);
 ok(one(doc.format,['SealCraft-design','SealLib-design']),'INVALID_FORMAT');
 ok(doc.version===VERSION||LEGACY_VERSIONS.includes(doc.version),'UNSUPPORTED_VERSION');
 return doc;
}

function decode(raw){
 const doc=parse(raw);
 if(doc.state?.whole){
  keys(doc.state,['whole']);ok(doc.version===VERSION);
  return {whole:A.whole(doc.state.whole),positions:[],next:1};
 }
 const allowedState=[...globalKeys,'positions'];
 const q=keys(doc.state,allowedState),s=C.clone(q);
 for(const key of ['dividerX','dividerY'])if(s[key]!==undefined)ok(num(s[key],0,3));
 if(s.dimensions!==undefined){keys(s.dimensions,['width','height']);ok(S.validDimensions(s.dimensions.width,s.dimensions.height),'INVALID_DIMENSIONS')}
 if(s.fontChoice!==undefined){
  keys(s.fontChoice,['key','file']);ok(one(s.fontChoice.key,[...Object.keys(F.BUNDLED_HASHES),'local']));
  if(s.fontChoice.key==='local'){keys(s.fontChoice.file,['name','size','sha256']);fontFile(s.fontChoice.file,true)}
  else ok(s.fontChoice.file===undefined);
 }
 if(doc.version===1){s.inscriptionText=Array.isArray(q.positions)?q.positions.map(p=>p.char).join(''):'';s.orderExplicit=true;}
 if(!s.fitVersion)s.fitVersion=doc.version>=VERSION?'affine1':'legacy';
 ok(one(s.fitVersion,['legacy','affine1']));
 if(!s.preset)s.preset='custom';
 ok(s.preset==='custom'||one(s.preset,C.PRESET_IDS));
 ok(str(s.inscriptionText,64)&&typeof s.orderExplicit==='boolean');
 // Legacy v1/v2/v3 files created with a custom/WenKai font may carry a legacy style key
 const allowedStyles=doc.version<VERSION?[...C.STYLES,'local',...LEGACY_SOURCE_STYLES]:[...C.STYLES,'local'];
 ok(one(s.shape,[...C.SHAPES,'custom'])&&one(s.rectOrientation,['portrait','landscape'])&&one(s.style,allowedStyles)&&one(s.order,['colRTL','rowRTL','rowLTR'])&&one(s.borderKind,C.BORDERS)&&typeof s.guides==='boolean'&&/^#[0-9a-f]{6}$/i.test(s.ink));
 for(const [k,[a,b]] of Object.entries(globalRanges))ok(num(s[k],a,b));
 if(s.wearEffects!==undefined){keys(s.wearEffects,['intensity','edge','chips','cracks']);for(const key of ['intensity','edge','chips','cracks'])ok(num(s.wearEffects[key],0,1))}
 ok(integer(s.borderSeed,0,Number.MAX_SAFE_INTEGER)&&integer(s.wearSeed,0,Number.MAX_SAFE_INTEGER));
 if(s.customOutline!==undefined||s.shape==='custom')ok(S.validCustomOutline(s.customOutline),'INVALID_FACE');
 keys(s.faceEdits,['custom',...C.SHAPES.filter(x=>x!=='rectangle'),'rectangle:portrait','rectangle:landscape']);
 for(const [k,v] of Object.entries(s.faceEdits)){
  const [shape,rectOrientation]=k.split(':');
  if(shape==='custom')ok(S.validCustomOutline(s.customOutline),'INVALID_FACE');
  keys(v,S.faceKeys(shape));
  for(const [f,x] of Object.entries(v)){const d=S.faceFields[f];ok(num(x,d.min,d.max))}
  ok(!S.validateFace(S.faceGeometry({...s,shape,rectOrientation}).poly),'INVALID_FACE');
 }
 ok(!S.validateFace(S.faceGeometry(s).poly),'INVALID_FACE');
 ok(Array.isArray(q.positions)&&q.positions.length>=1&&q.positions.length<=12);
 const ids=new Set();
 s.positions=q.positions.map(v=>{
  keys(v,['id','char','resolved','autoForm','variant','polarity','form','edits','failure','status','sealieCp','stretchUnlocked',...Object.keys(posRanges)]);
  ok(str(v.id,16)&&/^p[1-9][0-9]*$/.test(v.id)&&!ids.has(v.id)&&integer(Number(v.id.slice(1)),1,Number.MAX_SAFE_INTEGER-2));
  ids.add(v.id);
  ok(str(v.char,64)&&S.tokens(v.char).length===1&&S.tokens(v.char)[0]===v.char&&typeof v.autoForm==='boolean'&&one(v.variant,variants)&&one(v.polarity,['red','white']));
  const maxScale=doc.version>=3?1.30:1.0;
  for(const [k,[a,b]] of Object.entries(posRanges))ok(['lobeFill','weightOffset','stretchX','stretchY'].includes(k)&&v[k]===undefined||num(v[k],a,k==='scale'?maxScale:b));
  if(v.stretchUnlocked!==undefined)ok(typeof v.stretchUnlocked==='boolean');
  if(v.sealieCp!==undefined)ok(integer(v.sealieCp,0x3d000,0x3fcff),'INVALID_SEALIE_SCALAR');
  const p={id:v.id,char:v.char,autoForm:v.autoForm,variant:v.variant,polarity:v.polarity,...Object.fromEntries(Object.keys(posRanges).filter(k=>v[k]!=null).map(k=>[k,v[k]])),...(v.sealieCp!=null?{sealieCp:v.sealieCp}:{}),...(v.stretchUnlocked!==undefined?{stretchUnlocked:v.stretchUnlocked}:{}),glyph:null,nodes:null,variantNodes:{},fontStatus:null,fontFailure:null};
  if(v.resolved!==undefined){
   const variants=typeof module!=='undefined'?require('./traditional'):globalThis.Traditional;
   ok(variants.readings(p.char).slice(1).includes(v.resolved)&&['font','source-svg','custom'].includes(v.form?.kind),'INVALID_READING');
   p.resolved=v.resolved;
  }
  const edits=keys(v.edits??{},variants);
  ok(!Object.keys(edits).length,'UNSUPPORTED_NODE_EDITS');
  if(v.form!==null){
   ok(obj(v.form));
   if(v.form.kind==='source'){
    keys(v.form,['kind','id','traceChecksum']);
    p.legacyRef=L.validate(v.form,p.char,p.variant,v.edits);
    if(doc.version<VERSION&&(s.fitVersion!=='legacy'||s.shape!=='square'||s.layout!=='side'||q.positions.length!==2))fail('LEGACY_TRACE_LAYOUT_UNSUPPORTED');
   }else if(v.form.kind==='custom'){
    keys(v.form,['kind','record']);
    const glyph=A.customGlyph(v.form.record);
    ok(glyph.character===(p.resolved||p.char)&&!p.autoForm,'INVALID_CUSTOM_FORM');
    p.customForm=glyph.customRecord;
   }else if(v.form.kind==='source-svg'){
    keys(v.form,['kind','record']);
    const glyph=A.glyph(v.form.record);
    ok(glyph.character===(p.resolved||p.char)&&p.autoForm===false,'INVALID_SOURCE_FORM');
    p.sourceForm=glyph.sourceRecord;
   }else{
    ok(v.form.kind==='font','UNSUPPORTED_FORM_KIND');
    p.pendingFont=validateRef(v.form);
    p.fontStatus='FONT_RESELECT_REQUIRED — '+p.pendingFont.file.name;
    p.fontFailure={file:p.pendingFont.file,code:'FONT_RESELECT_REQUIRED',route:p.pendingFont.route};
   }
  }
  if(p.pendingFont)validateLabel(p.pendingFont,p.resolved||p.char);
  if(v.failure!==null){
   ok(v.form===null);
   keys(v.failure,['file','code','route','message']);
   keys(v.failure.file,['name','size','sha256']);
   fontFile(v.failure.file);
   ok(str(v.failure.code,128)&&str(v.failure.route,128)&&str(v.failure.message,512));
   p.fontFailure=C.clone(v.failure);
  }
  ok(v.status===null||str(v.status,512));
  if(!p.pendingFont)p.fontStatus=v.status;
  return p;
 });
 if(LEGACY_SOURCE_STYLES.includes(s.style)){
  const allWenkai=s.positions.every(p=>p.pendingFont?.bundled&&F.bundledKeyForSha(p.pendingFont.file.sha256)==='wenkai');
  s.style=allWenkai?'wenkai':'local';
 }
 ok(JSON.stringify(S.tokens(s.inscriptionText))===JSON.stringify(s.positions.map(p=>p.char)),'INSCRIPTION_MISMATCH');
 ok(integer(s.next,1,Number.MAX_SAFE_INTEGER-1)&&[...ids].every(id=>Number(id.slice(1))<s.next)&&ids.has(s.active));
 ok(S.availableModes(s).includes(s.layout));
 ok(obj(s.layoutPrefs)&&Object.keys(s.layoutPrefs).length<=84);
 for(const [k,v] of Object.entries(s.layoutPrefs)){
  const m=/^(square|rectangle|circle|oval|gourd|fish|custom):([1-9]|1[0-2])$/.exec(k);
  ok(m&&S.availableModes({shape:m[1],positions:Array(Number(m[2])).fill(null)}).includes(v));
 }
 return s;
}

function restoreFont(s,loaded,gs){
 const report={restored:0,pending:s.positions.filter(p=>p.pendingFont).length};
 if(!loaded?.ok||!sha(loaded.file.sha256))return report;
 for(const p of s.positions){
  const r=p.pendingFont;
  if(!r||r.file.sha256!==loaded.file.sha256||r.file.size!==loaded.file.size||r.bundled!==loaded.bundledDefault)continue;
  const result=F.build(loaded,p.resolved||p.char,r.route,r.route==='direct'?F.hex(r.scalar):r.scalar,gs);
  if(!result.ok||result.glyph.localOutline.codePoint!==r.scalar||result.glyph.provenance.glyphId!==r.glyphId)continue;
  p.glyph=result.glyph.id;p.fontStatus=null;p.fontFailure=null;delete p.pendingFont;
  report.restored++;report.pending--;
 }
 return report;
}

function restoreSealieFromShards(s,getTuple,gs,manifest){
 const report={restored:0,pending:s.positions.filter(p=>p.pendingFont).length};
 const sealieSha=F.BUNDLED_HASHES.sealie;
 for(const p of s.positions){
  const r=p.pendingFont;
  if(!r||!r.bundled||r.file.sha256!==sealieSha)continue;
  const tuple=getTuple(r.scalar);
  if(!tuple||tuple[0]!==r.glyphId)continue;
  const result=F.buildSealieFromTuple(tuple,p.resolved||p.char,r.scalar,r.route,gs,manifest);
  if(!result.ok||result.glyph.localOutline.codePoint!==r.scalar||result.glyph.provenance.glyphId!==r.glyphId)continue;
  p.glyph=result.glyph.id;p.fontStatus=null;p.fontFailure=null;delete p.pendingFont;
  report.restored++;report.pending--;
 }
 return report;
}

function neededSealieScalars(s){
 const cps=new Set();
 for(const p of s.positions){
  if(p.pendingFont?.bundled&&p.pendingFont.file.sha256===F.BUNDLED_HASHES.sealie)cps.add(p.pendingFont.scalar);
  else if(s.style==='sealie'){
   const spec=F.sealieCandidateScalars(p.resolved||p.char);
   if(spec.ok)for(const e of spec.entries)cps.add(e.sealCp);
  }
 }
 return [...cps];
}

function neededBundledFonts(s){
 const set=new Set();
 if(s.fontChoice&&s.fontChoice.key!=='local')set.add(s.fontChoice.key);
 if(s.style==='sealie'||s.style==='wenkai')set.add(s.style);
 for(const p of s.positions){
  if(p.pendingFont?.bundled){
   const k=p.pendingFont.bundledKey||F.bundledKeyForSha(p.pendingFont.file.sha256);
   if(k)set.add(k);
  }
 }
 return [...set];
}

return {VERSION,MAX,encode,decode,restoreFont,restoreSealieFromShards,neededSealieScalars,neededBundledFonts};
});
