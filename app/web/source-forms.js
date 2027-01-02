/* Local, explicitly selected character forms from source-linked SVG paths. */
(function(root,factory){
 const api=factory();
 if(typeof module!=='undefined')module.exports=api;else root.SourceForms=api;
})(globalThis,function(){
'use strict';
const MAX=4*1024*1024;
const sourceKeys=['title','creator','holder','provider','dataset','url','record','sourceId','cropSha256','svgSha256','license','notice'];
const historyKeys=['formId','sourceRecordId','role','readingEvidence','qualityStatus','renderMethod','locator','pathSha256'];
const validText=(s,max=1024)=>typeof s==='string'&&s.trim().length>0&&s.length<=max;
const exactKeys=(obj,keys)=>obj&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).length===keys.length&&keys.every(k=>Object.hasOwn(obj,k));
const sha=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s);
function requireValid(ok){if(!ok)throw Error('INVALID_SOURCE_FORM')}
function validateSource(source){
 const keys=Object.hasOwn(source||{},'formId')?[...sourceKeys,...historyKeys,...['artist','workDate'].filter(key=>Object.hasOwn(source,key))]:sourceKeys;
 requireValid(exactKeys(source,keys)&&keys.every(k=>validText(source[k],4096)));
 requireValid((/^https?:\/\//.test(source.url)||(keys!==sourceKeys&&source.url==='Unspecified'))&&sha(source.cropSha256)&&sha(source.svgSha256));
 if(keys!==sourceKeys)requireValid(validText(source.formId,200)&&sha(source.pathSha256));
 return Object.fromEntries(keys.map(k=>[k,source[k]]));
}
function geometry(path,stroke=null){
 requireValid(validText(path,120000));
 // Parse explicit absolute commands only. Open subpaths require a visible stroke.
 const tokens=path.match(/[MLQCZ]|[-+]?(?:\d*\.\d+|\d+\.?\d*)/g)||[];
 requireValid(tokens.join('')===path.replace(/\s+/g,''));
 const loops=[];let loop=null,i=0;
 const point=()=>{
  const x=Number(tokens[i++]),y=Number(tokens[i++]);
  requireValid(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x)<=100000&&Math.abs(y)<=100000);
  return [x,y];
 };
 function finish(closed){
  requireValid(loop&&loop.length>=2);
  if(!stroke){
   const points=loop.flatMap(segment=>segment.slice(1));
   const area=points.reduce((sum,a,j)=>{const b=points[(j+1)%points.length];return sum+a[0]*b[1]-b[0]*a[1]},0);
   requireValid(closed&&Math.abs(area)>1e-8);
  }
  loops.push({segments:loop,closed});
  loop=null;
 }
 while(i<tokens.length){
  const cmd=tokens[i++];
  if(cmd==='M'){
   if(loop)finish(false);
   loop=[['M',point()]];
  }else if(cmd==='Z')finish(true);
  else{
   requireValid(loop!==null);
   if(cmd==='L')loop.push(['L',point()]);
   else if(cmd==='Q')loop.push(['Q',point(),point()]);
   else if(cmd==='C'&&stroke!==null)loop.push(['C',point(),point(),point()]);
   else requireValid(false);
  }
 }
 if(loop)finish(false);
 requireValid(loops.length>0);
 const points=loops.flatMap(loop=>loop.segments.flatMap(segment=>segment.slice(1))),xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
 const l=Math.min(...xs),r=Math.max(...xs),t=Math.min(...ys),b=Math.max(...ys);
 requireValid(stroke?r>l||b>t:r>l&&b>t);
 const centeredPathD=loops.map(loop=>loop.segments.map(([cmd,...points])=>cmd+points.map(([x,y])=>[x-(l+r)/2,y-(t+b)/2].join(' ')).join(' ')).join('')+(loop.closed?'Z':'')).join('');
 return {localWidth:r-l+(stroke??0),localHeight:b-t+(stroke??0),centeredPathD,fillRule:'evenodd',
  ...(stroke!==null?{stroke,center:[(l+r)/2,(t+b)/2]}:{})};
}
function validCharacter(character){
 return typeof character==='string'&&/^[^\s\p{C}\p{M}]$/u.test(character);
}
function customGlyph(record){
 requireValid(exactKeys(record,['character','path','stroke']));
 const {character,path,stroke}=record;
 requireValid(validCharacter(character));
 requireValid(Number.isFinite(stroke)&&stroke>=0&&stroke<=1600);
 const svg=geometry(path,stroke);
 const customRecord={character,path,stroke};
 // Use a compact, stable lookup key. Registration also checks the complete geometry.
 let key=5381;
 for(const c of JSON.stringify(customRecord))key=(Math.imul(key,33)^c.codePointAt(0))>>>0;
 return {id:'custom:'+key.toString(36),character,customRecord,workKey:'custom',
  localOutline:{ok:true,svg},provenance:{originKind:'custom_form',character}};
}
function glyph(record){
 requireValid(exactKeys(record,['id','character','readingStatus','path','fillRule','source']));
 requireValid(validText(record.id,200)&&/^[A-Za-z0-9_.:-]+$/.test(record.id)&&typeof record.character==='string'&&Array.from(record.character).length===1);
 const source=validateSource(record.source);
 requireValid(record.fillRule==='evenodd'&&['source_label','model_candidate','conflicting_source_label'].includes(record.readingStatus));
 if(source.formId)requireValid(['single_character_candidate','unresolved_character_crop','segmentation_review'].includes(source.role)&&record.readingStatus===source.readingEvidence);
 else requireValid(record.readingStatus==='source_label'&&/^\p{Script=Han}$/u.test(record.character));
 const localOutline={ok:true,svg:geometry(record.path)};
 const canonical={id:record.id,character:record.character,readingStatus:record.readingStatus,path:record.path,fillRule:record.fillRule,source};
 return {id:'source-svg:'+record.id+':'+source.svgSha256,character:record.character,workKey:'source-svg',sourceRecord:canonical,
  provenance:{originKind:'source_svg_outline',readingStatus:record.readingStatus,...source},localOutline};
}
function whole(record){
 requireValid(exactKeys(record,['id','path','viewBox','fillRule','source']));
 requireValid(validText(record.id,200)&&record.fillRule==='evenodd'&&typeof record.viewBox==='string'&&/^[-+\d. ]+$/.test(record.viewBox));
 const box=record.viewBox.trim().split(/ +/).map(Number);
 requireValid(box.length===4&&box.every(n=>Number.isFinite(n)&&Math.abs(n)<=100000)&&box[2]>0&&box[3]>0);
 geometry(record.path);
 return {id:record.id,path:record.path,viewBox:record.viewBox,fillRule:record.fillRule,source:validateSource(record.source)};
}
function register(forms,registry){
 const additions=new Map();
 for(const form of forms){
  const prior=registry.find(g=>g.id===form.id)||additions.get(form.id);
  if(prior)requireValid(JSON.stringify(prior.customRecord||prior.sourceRecord)===JSON.stringify(form.customRecord||form.sourceRecord));
  else additions.set(form.id,form);
 }
 registry.push(...additions.values());
 return forms.map(form=>registry.find(g=>g.id===form.id));
}
function importPack(raw,registry){
 requireValid(typeof raw==='string'&&new TextEncoder().encode(raw).length<=MAX);
 const pack=JSON.parse(raw);
 requireValid(exactKeys(pack,['format','version','forms'])&&['SealCraft-source-forms','SealLib-source-forms'].includes(pack.format)&&pack.version===1&&Array.isArray(pack.forms)&&pack.forms.length>0&&pack.forms.length<=100);
 return register(pack.forms.map(glyph),registry);
}
function restoreDesign(state,registry){
 const pending=state.positions.filter(p=>p.sourceForm||p.customForm);
 const forms=pending.map(p=>p.customForm?customGlyph(p.customForm):glyph(p.sourceForm));
 requireValid(forms.every((g,i)=>g.character===(pending[i].resolved||pending[i].char)));
 register(forms,registry);
 pending.forEach((p,i)=>{p.glyph=forms[i].id;delete p.sourceForm;delete p.customForm});
}
return {MAX,glyph,whole,validCharacter,customGlyph,register,importPack,restoreDesign};
});
