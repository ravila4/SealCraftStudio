/* Narrow local migration of a checksum-matched legacy trace. */
(function(root,factory){
 const api=factory(typeof module!=='undefined'?require('./model'):root.Seal,
  typeof module!=='undefined'?require('./source-forms'):root.SourceForms,
  root.SealCraftLegacySourceRecord);
 if(typeof module!=='undefined')module.exports=api;else root.LegacySource=api;
})(globalThis,function(S,A,data){
'use strict';
const variants=['soft','balanced','strict'];
function validate(ref,char,variant,edits={}){
 if(!data||ref?.kind!=='source'||ref.id!==data.id||char!==data.character)throw Error('UNBUNDLED_HISTORICAL_SOURCE');
 let h=2166136261;
 for(const c of JSON.stringify([data.size,...variants.map(v=>data.variants[v].loops)]))h=Math.imul(h^c.charCodeAt(0),16777619);
 if(ref.traceChecksum!==data.traceChecksum||(h>>>0).toString(16).padStart(8,'0')!==data.traceChecksum)throw Error('SOURCE_TRACE_CHANGED');
 if(!variants.includes(variant))throw Error('INVALID_TRACE_VARIANT');
 if(Object.keys(edits).length)throw Error('LEGACY_TRACE_EDITS_UNSUPPORTED');
 return {kind:'source',id:data.id,traceChecksum:data.traceChecksum};
}
function restore(state,registry){
 for(const p of state.positions.filter(p=>p.legacyRef)){
  const ref=validate(p.legacyRef,p.char,p.variant),v=data.variants[p.variant];
  const record={id:'legacy:'+data.id+':'+p.variant,character:p.char,readingStatus:'source_label',path:S.loopsPath(v.loops),fillRule:'evenodd',source:{...data.source,svgSha256:v.svgSha256}};
  const [glyph]=A.importPack(JSON.stringify({format:'SealCraft-source-forms',version:1,forms:[record]}),registry);
  glyph.legacyRef=ref;glyph.legacyVariant=p.variant;glyph.legacyLoops=v.loops;
  glyph.provenance.legacyTraceChecksum=data.traceChecksum;
  glyph.provenance.traceVariant=p.variant;
  glyph.provenance.reuseCleared=false;
  glyph.provenance.legacyEvidence=data.evidence;
  p.glyph=glyph.id;
 }
}
return {validate,restore};
});
