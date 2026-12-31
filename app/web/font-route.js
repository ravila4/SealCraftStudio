/* Local font adapter with bundled Sealie v1.4.0 and LXGW WenKai support.
   Bytes remain in memory; no installed-font fallback or silent meaning guesses. */
(function(root,factory){
 const node=typeof module!=='undefined';
 if(node)require('./font-manifest');
 const api=factory(node?require('./ttf-outline'):root.SealCraftTtfOutline,
  node?require('./seal-candidates'):root.SealCraftSealCandidates);
 if(node)module.exports=api;else root.FontRoute=api;
})(globalThis,function(T,M){
 'use strict';
 const info=M.getInfo(),hex=cp=>'U+'+cp.toString(16).toUpperCase().padStart(4,'0');
 const BUNDLED_HASHES={
  wenkai:'2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b',
  sealie:'1c37cadc407130b9ae3ea9c6481bfcac58d57f417bf8e07c1dc8fe50e6c3e758',
  lxgwseal:'06100c9d0afd79612dc0cf7ef8ddef997cce4ec22bf7d93f7cf238ca08bac29e',
  cns:'e8501dc9747190936a222576c9b0b6f918ff335afa5696c3fda3acba1a9574e2',
  sealsans:'f4bd309fd421b158da4a18295354a21efc12090b54c30601da705dd4db4c6d63',
  kaiyuan:globalThis.SealCraftKaiyuanManifest.sha256,
  jingfeng:globalThis.SealCraftJingfengManifest.sha256,
  chongxi:globalThis.SealCraftChongxiManifest.sha256
 };
 let serial=0;

 function bundledKeyForSha(sha){
  return Object.keys(BUNDLED_HASHES).find(key=>BUNDLED_HASHES[key]===sha)||null;
 }

 function load(bytes,file={}){
  const result=T.parseFont(bytes,{faceIndex:0});if(!result.ok)return result;
  const font=result.font;
  if(font._tables.fvar||font._tables.gvar)return {ok:false,code:'UNSUPPORTED_VARIABLE_FONT',message:'Variable fonts are not supported.'};
  const bKey=file.bundledDefault===true?bundledKeyForSha(file.sha256):null;
  return {
   ok:true,id:bKey?'bundled:'+bKey:'font-'+(++serial),font,
   file:{name:file.name||'user-selected font',size:file.size??bytes.byteLength,lastModified:file.lastModified??null,sha256:file.sha256??null},
   bundledDefault:!!bKey,bundledKey:bKey,cache:new Map()
  };
 }

 function mergeCff(loaded,reply,requested){
  if(reply.file?.sha256!==loaded.file.sha256||reply.file?.size!==loaded.file.size)throw Error('CFF_FONT_CHANGED');
  for(const cp of requested){
   const outline=reply.outlines?.[cp];
   if(outline?.ok&&outline.codePoint===cp)loaded.cache.set(cp,outline);
   loaded.cffRequested.add(cp);
  }
  return loaded;
 }
 function loadCff(reply,file,requested){
  const bKey=file.bundledDefault===true?bundledKeyForSha(file.sha256):null;
  const loaded={ok:true,cff:true,id:bKey?'bundled:'+bKey:'font-'+(++serial),
   font:{metadata:reply.metadata,faceIndex:0,faceCount:1,hasCmapFormat4:reply.hasCmapFormat4,hasCmapFormat12:reply.hasCmapFormat12},
   file:{name:file.name,size:file.size,sha256:file.sha256,lastModified:file.lastModified??null},bundledDefault:!!bKey,bundledKey:bKey,
   cache:new Map(),cffRequested:new Set()};
  return mergeCff(loaded,reply,requested);
 }
 function extract(loaded,input){
  if(!loaded?.ok)return {ok:false,code:'NO_FONT',message:'Choose a supported local font first.'};
  if(loaded.cff){
   const cp=typeof input==='number'?input:Array.from(String(input)).length===1?input.codePointAt(0):null;
   return loaded.cache.get(cp)||{ok:false,code:'MISSING_GLYPH'};
  }
  if(!loaded.cache.has(input))loaded.cache.set(input,T.extractGlyphOutline(loaded.font,input));
  return loaded.cache.get(input);
 }

 function directInput(input){
  if(typeof input==='number')return input;
  const m=/^U\+([0-9a-f]{1,6})$/i.exec(String(input).trim());
  return m?parseInt(m[1],16):input;
 }

 function isEncodedSeal(cp){return cp>=M.SMALL_SEAL_MIN&&cp<=M.SMALL_SEAL_MAX}

 // Evidence-based ranking for same-radical graphic variants only:
 // prefer primary Shuowen headword entries (non-TH-Y) with more normative UCD sources.
 function sourceAttestationScore(record){
  const src=record?.sources||{};
  const primaryThx=src.kSEAL_THXSrc&&!/^TH-Y/i.test(src.kSEAL_THXSrc)?10:0;
  const normCount=['kSEAL_THXSrc','kSEAL_CCZSrc','kSEAL_QJZSrc','kSEAL_DYCSrc'].filter(k=>!!src[k]).length;
  return primaryThx+normCount;
 }

 function candidates(loaded,char){
  const result=M.lookup(char);if(!result.ok)return result;
  const filtered=loaded?.ok?M.filterByFont(result,cp=>extract(loaded,cp).ok===true):null;
  const eligible=new Set(filtered?.eligibleCandidates.map(r=>r.sealCp)||[]);
  const list=result.candidates.map(record=>({
   record,outline:extract(loaded,record.sealCp),
   availability:filtered?(eligible.has(record.sealCp)?'available':'unavailable'):'unknown'
  }));
  return {
   ...result,coverageKnown:!!filtered,
   eligibleCount:filtered?eligible.size:null,
   filteredOutCount:filtered?.filteredOutCount??null,
   candidates:list
  };
 }

 function directRecord(cp){const r=M.lookupBySealScalar(cp);return r.ok?r.entry:null;}

 function build(loaded,char,mode,input,registry){
  const valid=M.lookup(char);if(!valid.ok)return valid;
  let target=char,record=null;
  if(mode==='mapped'){
   const found=candidates(loaded,char);if(!found.ok)return found;
   const chosen=found.candidates.find(c=>c.record.sealCp===input);
   if(!chosen)return {ok:false,code:'NO_EXPLICIT_CANDIDATE',message:'Select an available mapping candidate.'};
   target=input;record=chosen.record;
  }else if(mode==='direct')target=directInput(input);
  else if(mode!=='modern')return {ok:false,code:'INVALID_ROUTE'};
  const outline=extract(loaded,target);if(!outline.ok)return outline;
  if(mode==='modern'&&isEncodedSeal(outline.codePoint))return {ok:false,code:'USE_DIRECT_SCALAR',message:'Use direct scalar for encoded Small Seal.'};
  if(mode==='direct'&&isEncodedSeal(outline.codePoint))record=directRecord(outline.codePoint);
  const id=[loaded.id,mode,hex(outline.codePoint),Array.from(char).map(c=>hex(c.codePointAt(0))).join('-')].join(':');
  let glyph=registry.find(g=>g.id===id);
  if(!glyph){
   const encodedSeal=isEncodedSeal(outline.codePoint);
   const ucdConsulted=mode==='mapped'||mode==='direct'&&encodedSeal;
   const isSealie=loaded.bundledKey==='sealie';
   const isWenkai=loaded.bundledKey==='wenkai';
   const isLxgwSeal=loaded.file.sha256===BUNDLED_HASHES.lxgwseal;
   const isSealSans=loaded.file.sha256===BUNDLED_HASHES.sealsans;
   const kaiyuan=globalThis.SealCraftKaiyuanManifest;
   const isKaiyuan=loaded.file.sha256===kaiyuan.sha256;
   const jingfeng=globalThis.SealCraftJingfengManifest;
   const isJingfeng=loaded.file.sha256===jingfeng.sha256;
   const chongxi=globalThis.SealCraftChongxiManifest;
   const isChongxi=loaded.file.sha256===chongxi.sha256;
   const isCns=loaded.file.sha256==='e8501dc9747190936a222576c9b0b6f918ff335afa5696c3fda3acba1a9574e2';
   const scriptClaim=isSealie
    ?'Sealie v1.4.0 encoded Small Seal outline; Unicode 18.0.0 source-attributed kSEAL_MCJK correspondence (not an independently verified character judgment)'
    :isSealSans?'Seal Sans original CFF outline; Unicode Small Seal source-attributed mapping'
    :isKaiyuan?'Kaiyuan Small Seal '+kaiyuan.version+'; traced from the 1873 Shuowen Jiezi; upstream review in progress'
    :isJingfeng?'Jingfeng Zhongshan King Seal Script v'+jingfeng.version+'; exact modern-character cmap, inspired by Warring States bronze inscriptions'
    :isChongxi?'Chongxi Small Seal v'+chongxi.version+'; exact modern-character cmap, based on Shuowen Jiezi and later forms'
    :isCns?'CNS Shuowen exact Unicode cmap; binary has no embedded license notice; correspondence not independently verified'
    :isLxgwSeal?(mode==='mapped'?'LXGW Seal alpha; Unicode SealSources mapped scalar':'LXGW Seal alpha; exact font cmap scalar')
    :mode==='modern'?'Exact modern scalar; '+(isWenkai||/wenkai|文楷/i.test(loaded.font.metadata.fullName||'')?'WenKai-family modern Kai, not seal conversion':'typeface style not inferred')
    :encodedSeal?'Encoded Small Seal; no historical verification':'Direct scalar; no equivalence inferred';
   const provenance={
    ...outline.provenance,file:loaded.file,faceIndex:loaded.font.faceIndex,faceCount:loaded.font.faceCount,
    glyphId:outline.glyphId,encodedScalar:outline.unicodeHex,occurrenceLabel:char,route:mode,
    scriptClaim,
    cmapFormats:[...(loaded.font.hasCmapFormat4?[4]:[]),...(loaded.font.hasCmapFormat12?[12]:[])],
    mapping:record,mappingDirection:mode==='mapped'?valid.direction:ucdConsulted?'seal_to_ucd':null,
    mappingStatus:record?'Unicode 18.0.0 source-attributed kSEAL_MCJK record (UCD published property status: '+(record.mcjkStatus||'unspecified')+'); not an independently verified character judgment':ucdConsulted?'no entry in Unicode 18 direct reference':'not consulted',
    ucdVersion:ucdConsulted?info.ucd.unicodeVersion:null,
    mappingScope:ucdConsulted?'Unicode 18.0.0 SealSources direct kSEAL_MCJK index (11,328 Small Seal entries / 11,230 distinct modern Han; not complete modern Han coverage)':null,
    bundledDefault:loaded.bundledDefault,bundledKey:loaded.bundledKey||null,
    licenseNotice:isSealie?'LICENSE-OFL-Sealie.txt':isWenkai?'OFL.txt':isLxgwSeal?'LICENSE-OFL-LXGW-Seal.txt':isCns?'CNS EBAS, original staged binary; no embedded license notice':isSealSans?'LICENSE-AGPL-SealSans.txt':isKaiyuan?kaiyuan.licenseFilename:isJingfeng?jingfeng.licenseFilename:isChongxi?chongxi.licenseFilename:null,
    ...(isJingfeng?{sourcePage:jingfeng.sourceUrl,sourceNotice:'Jingfeng Zhongshan King Seal Script v'+jingfeng.version+'; copyright 2025 Jingfeng Liu (劉敬峰), SIL OFL 1.1.'}:{}),
    ...(isChongxi?{sourcePage:chongxi.sourceUrl,sourceNotice:'Chong Xi Small Seal (崇羲篆體) v'+chongxi.version+'; © Academia Sinica 2022; 王心怡, 謝清俊, 莊德明, 季旭昇. CC BY-ND 3.0 TW or later (https://creativecommons.org/licenses/by-nd/3.0/tw/). Font modifications prohibited.'}:{}),
    ...(isKaiyuan?{sourcePage:kaiyuan.sourceUrl,sourceNotice:'Kaiyuan Small Seal '+kaiyuan.version+' (upstream commit '+kaiyuan.sourceCommit+'); historical glyph review in progress.'}:{}),
    ...(isCns?{sourcePage:'https://www.cns11643.gov.tw/downloadList.jsp?ID=2&ID2=20&la=0',sourceNotice:'Original staged CNS EBAS Version 001.000 (CMEX / FontForge 2004); no embedded license notice.'}:{}),
    rightsCleared:false,historicalAttestation:false
   };
   const exact=Array.from(char).length===1&&char.codePointAt(0)===outline.codePoint;
   const workKey=isWenkai&&exact&&mode!=='mapped'?'wenkai':isSealie?'sealie':undefined;
   glyph={id,character:char,localOutline:outline,provenance,exportCleared:false,...(workKey?{workKey}:{})};
   registry.push(glyph);
  }
  return {ok:true,glyph};
 }

 function buildExact(loaded,char,registry){
  const valid=M.lookup(char);if(!valid.ok)return valid;
  const cp=Array.from(char).length===1?char.codePointAt(0):null;
  return cp!=null&&isEncodedSeal(cp)?build(loaded,char,'direct',char,registry):build(loaded,char,'modern',null,registry);
 }

 function fontChoices(loaded,char,registry){
  if(!loaded?.ok)return [];
  const exact=buildExact(loaded,char,registry),found=candidates(loaded,char);
  const options=exact.ok?[exact.glyph]:[];
  for(const c of found.candidates||[]){
   if(c.availability!=='available')continue;
   const result=build(loaded,char,'mapped',c.record.sealCp,registry);
   if(result.ok&&!options.some(g=>g.localOutline.glyphId===result.glyph.localOutline.glyphId||g.localOutline.svg.centeredPathD===result.glyph.localOutline.svg.centeredPathD))options.push(result.glyph);
  }
  return options;
 }

 // Evidence-backed Sealie resolver:
 // - Direct Small Seal scalar (U+3D000..U+3FCFF) -> direct extract.
 // - One or more direct UCD kSEAL_MCJK candidates -> deterministic default
 //   ranked by published UCD source attestation (primary TH- entry, normative
 //   source count, scalar order) PLUS all available visual alternatives.
 //   Never infers semantic conflict from kSEAL_Rad, and never silently guesses
 //   a different modern Han character when UCD has no direct kSEAL_MCJK entry.
 // - Zero direct UCD kSEAL_MCJK candidates -> not_in_font (missing coverage,
 //   not a disputed inscription).
 function resolveSealie(loaded,char,registry,preferredCp=null){
  const valid=M.lookup(char);
  if(!valid.ok)return {ok:false,kind:'unsupported_input',code:valid.code,alternatives:[]};
  const cp=Array.from(char).length===1?char.codePointAt(0):null;
  if(cp!=null&&isEncodedSeal(cp)){
   const direct=build(loaded,char,'direct',char,registry);
   if(!direct.ok)return {ok:false,kind:'not_in_font',code:direct.code,alternatives:[]};
   return {ok:true,kind:'direct',glyph:direct.glyph,alternatives:[{sealCp:cp,sealHex:hex(cp),glyph:direct.glyph,record:directRecord(cp),primary:true}]};
  }
  const found=candidates(loaded,char);
  if(!found.ok)return {ok:false,kind:'unsupported_input',code:found.code,alternatives:[]};
  const avail=found.candidates.filter(c=>c.availability==='available');
  if(!avail.length)return {ok:false,kind:'not_in_font',code:'NO_SEALIE_CANDIDATE',alternatives:[]};
  const ranked=avail.slice().sort((a,b)=>sourceAttestationScore(b.record)-sourceAttestationScore(a.record)||a.record.sealCp-b.record.sealCp);
  const builtAlts=ranked.map((c,idx)=>{
   const b=build(loaded,char,'mapped',c.record.sealCp,registry);
   return b.ok?{sealCp:c.record.sealCp,sealHex:c.record.sealHex,glyph:b.glyph,record:c.record,primary:idx===0}:null;
  }).filter(Boolean);
  if(!builtAlts.length)return {ok:false,kind:'not_in_font',code:'NO_SEALIE_CANDIDATE',alternatives:[]};
  if(preferredCp!=null){
   const picked=builtAlts.find(a=>a.sealCp===preferredCp);
   if(picked)return {ok:true,kind:'chosen',glyph:picked.glyph,alternatives:builtAlts};
  }
  return {ok:true,kind:builtAlts.length>1?'default_with_alternatives':'single',glyph:builtAlts[0].glyph,alternatives:builtAlts};
 }

 function buildSealieFromTuple(tuple,char,sealCp,mode,registry,manifest){
  if(!Array.isArray(tuple)||tuple.length<4)return {ok:false,code:'MISSING_GLYPH'};
  const [glyphId,localWidth,localHeight,centeredPathD]=tuple;
  const unicodeHex=hex(sealCp);
  const id=['bundled:sealie',mode,unicodeHex,Array.from(char).map(c=>hex(c.codePointAt(0))).join('-')].join(':');
  let glyph=registry.find(g=>g.id===id);
  if(!glyph){
   const record=directRecord(sealCp);
   const m=manifest||globalThis.SealCraftSealieManifest||{};
   const provenance={
    originKind:'local_truetype_outline',
    file:{name:m.filename||'Sealie-Regular.ttf',size:m.byteLength||31433040,lastModified:null,sha256:m.sha256||BUNDLED_HASHES.sealie},
    faceIndex:0,faceCount:1,glyphId,encodedScalar:unicodeHex,occurrenceLabel:char,route:mode,
    scriptClaim:'Sealie v1.4.0 encoded Small Seal outline; Unicode 18.0.0 source-attributed kSEAL_MCJK correspondence (not an independently verified character judgment)',
    cmapFormats:[4,12],
    mapping:record,
    mappingDirection:mode==='mapped'?'modern_to_seal':'seal_to_ucd',
    mappingStatus:record?'Unicode 18.0.0 source-attributed kSEAL_MCJK record (UCD published property status: '+(record.mcjkStatus||'unspecified')+'); not an independently verified character judgment':'no entry in Unicode 18 direct reference',
    ucdVersion:info.ucd.unicodeVersion,
    mappingScope:'Unicode 18.0.0 SealSources direct kSEAL_MCJK index (11,328 Small Seal entries / 11,230 distinct modern Han; not complete modern Han coverage)',
    bundledDefault:true,bundledKey:'sealie',licenseNotice:'LICENSE-OFL-Sealie.txt',
    rightsCleared:false,historicalAttestation:false
   };
   const localOutline={ok:true,codePoint:sealCp,unicodeHex,glyphId,svg:{localWidth,localHeight,centeredPathD},provenance};
   glyph={id,character:char,localOutline,provenance,workKey:'sealie',exportCleared:false};
   registry.push(glyph);
  }
  return {ok:true,glyph};
 }

 function sealieCandidateScalars(char){
  const valid=M.lookup(char);
  if(!valid.ok)return {ok:false,kind:'unsupported_input',code:valid.code,entries:[]};
  const cp=Array.from(char).length===1?char.codePointAt(0):null;
  if(cp!=null&&isEncodedSeal(cp)){
   const rec=directRecord(cp);
   return rec?{ok:true,mode:'direct',entries:[{sealCp:cp,sealHex:hex(cp),record:rec}]}:{ok:false,kind:'not_in_font',code:'NO_SEALIE_CANDIDATE',entries:[]};
  }
  if(!valid.candidates.length)return {ok:false,kind:'not_in_font',code:'NO_SEALIE_CANDIDATE',entries:[]};
  const ranked=valid.candidates.slice().sort((a,b)=>sourceAttestationScore(b)-sourceAttestationScore(a)||a.sealCp-b.sealCp);
  return {ok:true,mode:'mapped',entries:ranked.map(r=>({sealCp:r.sealCp,sealHex:r.sealHex,record:r}))};
 }

 function resolveSealieFromShards(getTuple,char,registry,manifest,preferredCp=null){
  const spec=sealieCandidateScalars(char);
  if(!spec.ok)return {ok:false,kind:spec.kind,code:spec.code,alternatives:[]};
  const builtAlts=[];
  for(let i=0;i<spec.entries.length;i++){
   const e=spec.entries[i],tuple=getTuple(e.sealCp);
   if(!tuple)continue;
   const b=buildSealieFromTuple(tuple,char,e.sealCp,spec.mode,registry,manifest);
   if(b.ok)builtAlts.push({sealCp:e.sealCp,sealHex:e.sealHex,glyph:b.glyph,record:e.record,primary:i===0});
  }
  if(!builtAlts.length)return {ok:false,kind:'not_in_font',code:'NO_SEALIE_CANDIDATE',alternatives:[]};
  if(preferredCp!=null){
   const picked=builtAlts.find(a=>a.sealCp===preferredCp);
   if(picked)return {ok:true,kind:'chosen',glyph:picked.glyph,alternatives:builtAlts};
  }
  return {ok:true,kind:builtAlts.length>1?'default_with_alternatives':'single',glyph:builtAlts[0].glyph,alternatives:builtAlts};
 }

 function hydrateStarter(starter,registry){
  if(!starter||starter.version!==1)return {sealie:new Map(),wenkai:new Map()};
  const sealieMap=new Map(),wenkaiMap=new Map();
  for(const [char,list] of Object.entries(starter.sealie||{})){
   const alts=[];
   for(const item of list){
    const id=['bundled:sealie','mapped',item.unicodeHex,Array.from(char).map(c=>hex(c.codePointAt(0))).join('-')].join(':');
    let glyph=registry.find(g=>g.id===id);
    if(!glyph){
     const localOutline={ok:true,codePoint:item.codePoint,unicodeHex:item.unicodeHex,glyphId:item.glyphId,svg:item.svg,provenance:item.provenance};
     glyph={id,character:char,localOutline,provenance:item.provenance,workKey:'sealie',exportCleared:false};
     registry.push(glyph);
    }
    alts.push({sealCp:item.sealCp,sealHex:item.sealHex,glyph,record:item.provenance.mapping||null,primary:!!item.primary});
   }
   if(alts.length)sealieMap.set(char,alts);
  }
  for(const [char,item] of Object.entries(starter.wenkai||{})){
   const id=['bundled:wenkai','modern',item.unicodeHex,Array.from(char).map(c=>hex(c.codePointAt(0))).join('-')].join(':');
   let glyph=registry.find(g=>g.id===id);
   if(!glyph){
    const localOutline={ok:true,codePoint:item.codePoint,unicodeHex:item.unicodeHex,glyphId:item.glyphId,svg:item.svg,provenance:item.provenance};
    glyph={id,character:char,localOutline,provenance:item.provenance,workKey:'wenkai',exportCleared:false};
    registry.push(glyph);
   }
   wenkaiMap.set(char,glyph);
  }
  return {sealie:sealieMap,wenkai:wenkaiMap};
 }

 return {BUNDLED_HASHES,bundledKeyForSha,load,loadCff,mergeCff,extract,candidates,build,buildExact,fontChoices,resolveSealie,sealieCandidateScalars,buildSealieFromTuple,resolveSealieFromShards,hydrateStarter,hex,directInput,info,isEncodedSeal};
});
