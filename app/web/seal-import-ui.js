/* Local seal review. The editor receives validated geometry only on confirmation. */
(()=>{
'use strict';
const dialog=$('sealImportDialog'),file=$('sealFile'),preview=$('sealVector'),labels=$('sealLabels');
const grid=$('sealImportGrid'),splitX=$('sealSplitX'),splitY=$('sealSplitY');
const border=$('sealBorder'),vertical=$('sealDividerX'),horizontal=$('sealDividerY');
const review=$('sealReview'),sheet=$('sealSheet'),status=$('sealStatus');
let serial=0,image=null,selected=null,parts=[],draft=null;

function ready(value){
 $('sealApply').disabled=!value;
 $('sealFormsOnly').disabled=!value;
}
function clear(){
 serial++;
 image=selected=draft=null;
 parts=[];
 ready(false);
 review.hidden=sheet.hidden=true;
 status.textContent='';
 labels.replaceChildren();
 preview.replaceChildren();
 $('sealCandidates').replaceChildren();
 $('sealOriginal').width=0;
}
$('sealImportOpen').onclick=()=>{
 clear();
 file.value='';
 dialog.showModal();
 file.focus();
};
$('sealImportClose').onclick=()=>dialog.close();
dialog.addEventListener('close',()=>{
 if(dialog.open)return;
 clear();
 file.value='';
 $(narrowHeader.matches?'navTrigger':'fileTrigger').focus();
});

function canvasFor([l,t,r,b],canvas=document.createElement('canvas')){
 canvas.width=r-l;canvas.height=b-t;
 canvas.getContext('2d').putImageData(image,-l,-t);
 return canvas;
}
function choose(seal){
 selected=seal;
 sheet.hidden=true;
 review.hidden=false;
 $('sealAdjust').open=false;
 canvasFor(seal.box,$('sealOriginal'));
 border.checked=!!seal.border;
 vertical.checked=!!seal.dividerX;
 horizontal.checked=!!seal.dividerY;
 grid.value=seal.layout;
 splitX.value=seal.splitX*100;
 splitY.value=seal.splitY*100;
 segment(true);
}
function showSheet(seals){
 const host=$('sealCandidates');
 host.replaceChildren(canvasFor([0,0,image.width,image.height]));
 for(const [index,seal] of seals.entries()){
  const button=document.createElement('button'),[l,t,r,b]=seal.box;
  button.type='button';
  button.setAttribute('aria-label',tr('importSeal')+' '+(index+1));
  button.style.left=l/image.width*100+'%';
  button.style.top=t/image.height*100+'%';
  button.style.width=(r-l)/image.width*100+'%';
  button.style.height=(b-t)/image.height*100+'%';
  button.onclick=()=>{choose(seal);labels.querySelector('input')?.focus()};
  host.append(button);
 }
 sheet.hidden=false;
}
$('sealImportBack').onclick=()=>{
 review.hidden=true;
 sheet.hidden=false;
 status.textContent='';
 draft=null;ready(false);
 $('sealCandidates').querySelector('button').focus();
};
file.onchange=async()=>{
 clear();
 const request=serial,source=file.files[0];
 if(!source)return;
 status.textContent=tr('customLoading');
 try{
  const pixels=await SealImport.decode(source);
  if(request!==serial||!dialog.open)return;
  image=pixels;
  const seals=SealImport.detectSeals(image);
  status.textContent='';
  $('sealImportBack').hidden=seals.length<2;
  if(!seals.length)status.textContent=tr('sealEmpty');
  else if(seals.length>1)showSheet(seals);
  else choose(seals[0]);
 }catch(error){
  if(request===serial)status.textContent=tr(error.message==='unsupported-svg'?'customSvgUnsupported':'sealInvalid');
 }
};

function characters(){
 return [...labels.querySelectorAll('input')].map(input=>input.value.trim());
}
function validate(){
 const values=characters();
 const valid=!!draft&&values.every(SourceForms.validCharacter);
 ready(valid);
 const invalid=values.some(value=>value&&!SourceForms.validCharacter(value));
 status.textContent=invalid?tr('sealLabelError'):designIsDirty()?tr('sealEdited'):'';
}
function settings(){
 const layout=grid.value;
 return {...selected,layout,splitX:splitX.valueAsNumber/100,splitY:splitY.valueAsNumber/100,
  dividerX:vertical.checked&&!vertical.parentElement.hidden?(selected.dividerX||selected.w*.006):0,
  dividerY:horizontal.checked&&!horizontal.parentElement.hidden?(selected.dividerY||selected.h*.006):0};
}
function compose(values){
 const result=SealImport.compose(settings(),parts,values);
 result.state.borderKind=border.checked?(selected.double?'double':'single'):'none';
 return result;
}
function segment(reset=false){
 const saved=reset?[]:characters();
 draft=null;ready(false);
 const columns=['side','quarter'].includes(grid.value),rows=['stack','quarter'].includes(grid.value);
 splitX.parentElement.hidden=vertical.parentElement.hidden=!columns;
 splitY.parentElement.hidden=horizontal.parentElement.hidden=!rows;
 try{
  parts=SealImport.traceForms(settings());
  draft=compose(parts.map((_,i)=>String(i+1)));
  preview.innerHTML=C.layered(draft.state,draft.forms,'import').svg;
  labels.replaceChildren();
  for(const [i,form] of draft.forms.entries()){
   const label=document.createElement('label');
   label.innerHTML=formIcon(form);
   const input=document.createElement('input');
   input.setAttribute('aria-label',tr('position')+' '+(i+1));
   input.autocomplete='off';
   input.value=saved[i]??parts[i].label??'';
   input.oninput=validate;
   label.append(input);
   labels.append(label);
  }
  validate();
 }catch(error){
  preview.replaceChildren();
  labels.replaceChildren();
  $('sealAdjust').open=true;
  status.textContent=tr('sealRegionError');
 }
}
grid.onchange=()=>segment(true);
for(const control of [splitX,splitY,border,vertical,horizontal])control.onchange=()=>segment();
preview.onclick=event=>{
 const svg=preview.querySelector('svg');
 if(!svg||!draft)return;
 const point=new DOMPoint(event.clientX,event.clientY).matrixTransform(svg.getScreenCTM().inverse());
 const region=S.cells(draft.state).find(r=>S.inPoly([point.x,point.y],r.poly));
 if(region)labels.querySelectorAll('input')[region.index].focus();
};
labels.addEventListener('focusin',event=>{
 const index=[...labels.querySelectorAll('input')].indexOf(event.target);
 const position=draft.state.positions[index];
 const layer=position.polarity==='white'?'cut':'relief';
 const active='import-'+layer+'-'+position.id;
 for(const use of preview.querySelectorAll('use'))use.style.opacity=use.id===active?'':'.28';
});
labels.addEventListener('focusout',()=>{
 for(const use of preview.querySelectorAll('use'))use.style.opacity='';
});

function apply(formsOnly){
 if(!draft||$('sealApply').disabled)return;
 try{
  const {state,forms}=compose(characters());
  DesignFile.encode(state,forms);
  SourceForms.register(forms,G);
  if(formsOnly){
   if(!s.whole)setTab('advanced');
   statusNote='formsAdded';
   $('status').textContent=tr(statusNote);
  }else{
   openDocument(state,null);
   designBaseline=null;
   setTab('advanced');
  }
  dialog.close();
 }catch(error){
  status.textContent=tr('sealInvalid');
 }
}
$('sealFormsOnly').onclick=()=>apply(true);
$('sealApply').onclick=()=>apply(false);
$('customForms').onclick=event=>{
 const id=getCard(event,'custom-form');
 if(!id||id===p().glyph)return;
 action('custom form',()=>C.choose(s,G,id));
 restore('customForms','[data-custom-form="'+id+'"]');
};
})();
