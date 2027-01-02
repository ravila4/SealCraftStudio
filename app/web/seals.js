'use strict';
const savedSeals = (() => {
 Object.assign(en,{
  deleteSeal:'Delete seal',deleteTitle:'Delete “{title}”?',deletePending:'Deleting…',
  deleteWarning:'This will permanently remove the seal from My Seals. You can’t undo this action.',
  deleteConflict:'This seal changed. Reopen it in My Seals to review the latest version before deleting.',
  editDetails:'Edit details',detailsConflict:'This seal changed. Reopen My Seals to edit the latest version.',
  shareSeal:'Share with a Friend',shareEmail:'Recipient’s email',shareName:'Your name',shareMessage:'Personal message (optional)',
  shareHint:'Includes an editable copy, SVG and JSON. Your description stays private.',
  shareSend:'Send seal',shareSending:'Sending…',shareSent:'Seal sent to ',sharedWithMe:'Shared with me',myDesigns:'Mine',sealOrigin:'Source',
  shareLimit:'Too many postcards. Please try again in an hour.',shareUnavailable:'Email sharing is unavailable here.',
  shareIncomplete:'This seal needs complete outlines. Check for missing characters or local fonts in Studio.',
  shareFailed:'Couldn’t confirm delivery. Check the address and try again.',shareChanged:'The saved seal changed. Reopen it before sharing.',
  sharedFrom:'From ',
  useTemplate:'Use as template',saveChanges:'Save changes',confirmTitle:'Save changes to “{title}”?',
  overwriteWarning:'Saving will replace the original seal. Choose Save as new to keep both versions.',
  signOutDraft:'Signing out will clear the open seal and Undo history. Discard unsaved changes?', mySeals:'My Seals', firstSeal:'Make your first seal', firstHint:'Save a design in Studio to return to it here.',
  sealSearch:'Title, names, inscription or description', sealShape:'Shape', allShapes:'All shapes',
  sealState:'Status', allSeals:'All seals', inProgress:'In progress', sealFinished:'Finished',
  sealSort:'Sort by', lastEdit:'Last edited', sealTitle:'Title', noSeals:'No matching seals',
  clearSeals:'Clear filters', openStudio:'Open in Studio', saveMine:'Save to My Seals',
  englishName:'English name', chineseName:'Chinese name', description:'Description', saveCopy:'Save as new',
  sealConflict:'Another edit was saved first. Save as new or reopen the latest version.',
  sealFailure:'Couldn’t complete this request. Check your session and try again.',
  sealSaved:'Saved to My Seals', wholeShape:'Whole asset', sealLoading:'Loading…',
  replaceSeal:'Open this seal? Your current work can be recovered with Undo.',
  previewMissing:'Preview unavailable', sealPending:'Saving…'
 });
 Object.assign(zh,{
  deleteSeal:'刪除印章',deleteTitle:'要刪除「{title}」嗎？',deletePending:'刪除中…',
  deleteWarning:'這枚印章將從「我的印章」永久刪除。此操作無法復原。',
  deleteConflict:'印章已變更。請從「我的印章」重新開啟並確認最新版本後再刪除。',
  editDetails:'編輯資料',detailsConflict:'印章已變更。請重新開啟「我的印章」以編輯最新版本。',
  shareSeal:'分享給朋友',shareEmail:'收件者電郵',shareName:'你的名字',shareMessage:'留言（選填）',
  shareHint:'對方會收到可編輯的印章副本、明信片及 SVG 和 JSON 檔案。你的描述不會分享。',
  shareSend:'寄出印章',shareSending:'寄送中…',shareSent:'印章已寄給 ',sharedWithMe:'與我分享',myDesigns:'我的作品',sealOrigin:'來源',
  shareLimit:'寄送次數過多，請一小時後再試。',shareUnavailable:'暫時無法使用電郵分享。',
  shareIncomplete:'印章輪廓不完整。請在工作室檢查缺字或本機字型。',shareFailed:'無法確認寄送結果。請檢查地址後再試。',
  shareChanged:'印章已變更，請重新開啟後再分享。',sharedFrom:'來自 ',
  useTemplate:'套用為範本',saveChanges:'儲存變更',confirmTitle:'要儲存「{title}」的變更嗎？',
  overwriteWarning:'儲存後將覆蓋原印章。選擇「另存新印章」即可保留兩個版本。',
  signOutDraft:'登出將清除目前的印章與復原記錄。要捨棄未儲存的變更嗎？', mySeals:'我的印章', firstSeal:'製作第一枚印章', firstHint:'在工作室儲存設計後，即可在這裡再次開啟。',
  sealSearch:'標題、名稱、印文或描述', sealShape:'印形', allShapes:'所有印形',
  sealState:'狀態', allSeals:'全部印章', inProgress:'製作中', sealFinished:'已完成',
  sealSort:'排序方式', lastEdit:'最近編輯', sealTitle:'標題', noSeals:'找不到符合的印章',
  clearSeals:'清除篩選條件', openStudio:'在工作室開啟', saveMine:'儲存至我的印章',
  englishName:'英文名稱', chineseName:'中文名稱', description:'描述', saveCopy:'另存新印章',
  sealConflict:'已有更新的版本。請另存新印章或重新開啟最新版本。',
  sealFailure:'無法完成要求。請確認登入狀態後再試一次。',sealSaved:'已儲存至我的印章',
  wholeShape:'完整來源圖像',sealLoading:'載入中…',replaceSeal:'開啟此印章嗎？可使用復原回到目前的設計。',
  previewMissing:'無法預覽',sealPending:'儲存中…'
 });
 $('mySeals').textContent=tr('mySeals');
 const collection=$('sealsDialog'), detail=$('sealDetail'), editor=$('sealSave'), form=$('sealEdit');
 const sharing=$('shareDialog'),shareForm=$('shareForm');
 const deletion=$('deleteSealDialog');
 for(const dialog of [collection,detail,editor,sharing,deletion]){
  for(const el of dialog.querySelectorAll('[data-t]'))el.textContent=tr(el.dataset.t);
 }
 let auth=null, current=null, rows=[], generation=0, selected=null, saving=false;
 const previews=new Map();
 // The server refuses a larger preview. My Seals draws those seals from their document.
 const MAX_PREVIEW=262144;
 let retry=null;
 const pendingKey='sealcraft.pendingCreate';
 function forgetCreate(){
  try{sessionStorage.removeItem(pendingKey)}catch{}
 }
 async function createKey(body,token,copy){
  // Only first saves can be resumed across reloads. Copies are explicit new intents.
  const bytes=new TextEncoder().encode(token+JSON.stringify(body));
  const hash=await crypto.subtle.digest('SHA-256',bytes);
  const digest=btoa(String.fromCharCode(...new Uint8Array(hash)));
  if(token!==auth.sealSession)throw Error('sealFailure');
  if(retry?.digest===digest)return retry.key;
  if(!copy){
   try{
    const pending=JSON.parse(sessionStorage.getItem(pendingKey));
    if(pending?.digest===digest&&pending.expires>Date.now()){
     retry=pending;
     return retry.key;
    }
   }catch{}
  }
  retry={digest,key:crypto.randomUUID(),expires:Date.now()+15*60*1000};
  if(!copy){
   try{sessionStorage.setItem(pendingKey,JSON.stringify(retry))}catch{}
  }
  return retry.key;
 }
 function clearAccountViews(){
  for(const id of ['sourceDialog','exportDialog','designDialog','matchDialog','libraryDialog'])$(id).close();
  for(const id of ['sourceBody','exportBody','designPreview','wholeTitle','matchCards',
                   'matchChoices','matchRemoved','guide','orderPreview','orderNote','layouts',
                   'borders','polarities','occurrenceInk','stylePresets','fontFamilies',
                   'altForms','customForms','positions','selected','positionControls'])$(id).replaceChildren();
  $('libraryReading').value='';
  $('designInput').value='';
 }
 let templateIds=null;
 function restore(row,ids=null){
  if((current||templateIds)&&!row&&!ids)clearAccountViews();
  current=row;
  templateIds=ids;
  if(row)delete $('activeSeal').dataset.t;
  else $('activeSeal').dataset.t='newSeal';
  $('activeSeal').textContent=row?.title||tr('newSeal');
  $('activeSeal').title=row?.title||'';
  $('saveAsNew').hidden=$('editSeal').hidden=!row;
  retry=null;
 }
 function clearAccountDesign(){
  if(!current){
   // A delayed first save has no attached row in the new session.
   clearAccountViews();
   replaceSources(bundledSources);
  }
  startNewSeal();
  history.length=0;
  $('undo').disabled=true;
 }
 function setSaving(value){
  saving=value;
  $('deleteCancel').disabled=$('deleteConfirm').disabled=value;
  for(const el of editor.querySelectorAll('button,input,textarea,select'))el.disabled=value;
 }
 const shapeName=value=>tr(value==='whole'?'wholeShape':value);
 const statusName=row=>tr(row.status==='finished'?'sealFinished':'inProgress');
 const join=values=>values.filter(Boolean).join(lang==='zh'?'、':', ');
 const date=(row,options)=>new Date(row.updated).toLocaleDateString(lang==='zh'?'zh-Hant':'en',options);
 function releaseCards(){
  generation++;
  observer.disconnect();
  for(const preview of previews.values())URL.revokeObjectURL(preview.url);
  previews.clear();
  $('sealGrid').replaceChildren();
  $('sealPicture').replaceChildren();
  rows=[];
  selected=null;
 }
 function session(next){
  if(auth?.sealSession && auth.sealSession!==next.sealSession){
   clearRedo();
   releaseCards();
   for(const dialog of [deletion,sharing,editor,detail,collection])dialog.close();
   $('deleteHeading').textContent='';
   clearShare();
   $('receivedPostcard').replaceChildren();
   $('shareResult').textContent='';
   setSaving(false);
   forgetCreate();
   retry=null;
   form.reset();
   $('sealQuery').value='';
   for(const id of ['sealNotes','sealNames','sealDetailTitle','sealInfo','sealCount','sealDimensions'])$(id).textContent='';
   $('sealHeading').textContent='';
   if(current||templateIds)clearAccountDesign();
   else{
    // Keep edits made in the local document, but never undo back into an account.
    const boundary=history.findLastIndex(entry=>entry.seal||entry.templateIds);
    if(boundary>=0){
     history.splice(0,boundary+1);
     $('undo').disabled=!history.length;
    }
   }
   // Keep only the custom paths needed by the surviving local document and its undo history.
   const retained=new Set([s,...history.map(entry=>entry.state)].flatMap(doc=>doc.positions.map(pos=>pos.glyph)));
   for(let i=G.length-1;i>=0;i--)if(G[i].customRecord&&!retained.has(G[i].id))G.splice(i,1);
   $('customForms').replaceChildren();
   if(!s.whole&&tab==='advanced')renderCustomForms(p());
  }
  const signedIn=!!next.sealSession,changed=signedIn!==!!auth?.sealSession;
  auth=next;
  if(changed){
   $('newSealDialog').close();
   $('mySeals').hidden=$('saveQuick').hidden=!signedIn;
   $('activeSeal').hidden=!signedIn;
   arrangeHeader();
  }
 }
 async function request(id='',body,key){
  const token=auth.sealSession;
  const options={cache:'no-store',headers:{'X-Seal-Session':token},signal:AbortSignal.timeout(id.endsWith('/share')?25000:15000)};
  if(body){
   options.method='POST';
   if(key)options.headers['Idempotency-Key']=key;
   options.headers['X-CSRFToken']=auth.csrf;
   options.headers['Content-Type']='application/json';
   options.body=JSON.stringify(body);
  }
  const response=await fetch('/seals/'+id,options);
  if(response.status===401)savedSeals.onUnauthorized(token);
  if(!response.ok)throw Object.assign(Error(response.status===409?'sealConflict':'sealFailure'),{status:response.status});
  const result=await response.json();
  if(!body&&token!==auth.sealSession)throw Error('sealFailure');
  return result;
 }
 function requestError(error){
  if(error.message==='UNSUPPORTED_NODE_EDITS')return designError(error);
  return tr(error.message==='sealConflict'?'sealConflict':'sealFailure');
 }
 function prepareForm(row,allowDelete=false){
  form.reset();
  $('sealDelete').hidden=!allowDelete;
  if(allowDelete){
   const {id,title,revision}=row;
   $('sealDelete').onclick=()=>{
    $('deleteHeading').textContent=tr('deleteTitle').replace('{title}',()=>title);
    $('deleteFeedback').textContent='';
    $('deleteConfirm').onclick=()=>deleteSeal(id,revision);
    deletion.showModal();
   };
  }
  if(row){
   for(const field of form.querySelectorAll('[name]'))field.value=row[field.name];
  }
  editor.classList.remove('confirm-save');
  $('overwriteWarning').hidden=$('chooseCopy').hidden=$('sealCopy').hidden=true;
  $('sealFeedback').textContent='';
  $('sealSubmit').textContent=tr('saveChanges');
 }
 function save({copy=false,edit=false,startNew=false}={}){
  if(!auth?.sealSession||saving)return;
  const feedback=$('saveQuickStatus');
  if(!C.appliedInscription(s,$('text').value)){
   feedback.hidden=false;
   feedback.textContent=tr('designDraft');
   return;
  }
  prepareForm(current,edit&&!!current);
  if(!current)form.elements.title.value=(s.whole?.source.title||S.inscriptionText(s)).slice(0,120);
  const overwrite=current&&!copy;
  $('sealHeading').textContent=overwrite?tr('confirmTitle').replace('{title}',()=>current.title):tr(copy?'saveCopy':'saveMine');
  $('sealSubmit').textContent=tr(copy?'saveCopy':current?'saveChanges':'saveMine');
  $('overwriteWarning').hidden=$('chooseCopy').hidden=!overwrite;
  function chooseCopy(){
   copy=true;
   $('sealDelete').hidden=true;
   editor.classList.remove('confirm-save');
   $('overwriteWarning').hidden=$('chooseCopy').hidden=$('sealCopy').hidden=true;
   $('sealHeading').textContent=$('sealSubmit').textContent=tr('saveCopy');
  }
  $('chooseCopy').onclick=()=>{
   chooseCopy();
   form.elements.title.focus();
   form.elements.title.select();
  };
  form.onsubmit=event=>{
   event.preventDefault();
   if(event.submitter===$('sealCopy'))chooseCopy();
   submit(copy,startNew);
  };
  editor.classList.toggle('confirm-save',!!overwrite&&!edit);
  editor.showModal();
  if(overwrite&&!edit)$('sealCancel').focus();
  else form.elements.title.focus();
 }
 editor.oncancel=event=>{if(saving)event.preventDefault()};
 $('sealCancel').onclick=()=>editor.close();
 $('saveAsNew').onclick=()=>save({copy:true});
 $('editSeal').onclick=()=>save({edit:true});
 $('sealEditDetails').onclick=()=>{
  const row=selected, revision=row.revision;
  prepareForm(row,true);
  $('sealHeading').textContent=tr('editDetails');
  form.onsubmit=event=>{
   event.preventDefault();
   saveDetails(row,revision);
  };
  editor.showModal();
  form.elements.title.focus();
 };
 async function saveDetails(row,revision){
  if(saving)return;
  const token=auth.sealSession;
  const body=Object.fromEntries(new FormData(form));
  setSaving(true);
  $('sealFeedback').textContent=tr('sealPending');
  try{
   const updated=await request(row.id,{...body,revision});
   if(token!==auth.sealSession)return;
   if(current?.id===row.id&&current.revision===revision)restore(updated);
   for(const entry of [...history,...redoHistory]){
    if(entry.seal?.id===row.id&&entry.seal.revision===revision)entry.seal=updated;
   }
   if(row.revision<=updated.revision)Object.assign(row,updated);
   rows.splice(rows.indexOf(row),1);
   rows.unshift(row);
   editor.close();
   renderRows();
   show(row);
  }catch(error){
   if(token===auth.sealSession)$('sealFeedback').textContent=tr(error.status===409?'detailsConflict':'sealFailure');
  }finally{
   if(token===auth.sealSession)setSaving(false);
  }
 }
 deletion.oncancel=event=>{if(saving)event.preventDefault()};
 $('deleteCancel').onclick=()=>deletion.close();
 async function deleteSeal(id,revision){
  if(saving)return;
  const token=auth.sealSession;
  setSaving(true);
  $('deleteFeedback').textContent=tr('deletePending');
  try{
   await request(id+'/delete',{revision});
  }catch(error){
   if(token!==auth.sealSession)return;
   if(error.status!==404){
    $('deleteFeedback').textContent=tr(error.status===409?'deleteConflict':'sealFailure');
    return;
   }
  }finally{
   if(token===auth.sealSession)setSaving(false);
  }
  if(token!==auth.sealSession)return;
  deletion.close();
  editor.close();
  // Detached drafts still belong to this session, with no template positions to replace.
  for(const entry of [...history,...redoHistory]){
   if(entry.seal?.id===id){
    entry.seal=null;
    entry.templateIds=new Set();
    entry.baseline=null;
   }
  }
  if(current?.id===id){
   restore(null,new Set());
   designBaseline=null;
   $('saveConfirmation').hidden=true;
   updateDesignDirty();
  }
  if(detail.open){
   detail.close();
   releaseCards();
   await loadCollection();
   if(collection.open&&token===auth.sealSession)$('sealsClose').focus();
  }
 }
 function confirmSave(){
  const pill=$('saveConfirmation');
  for(const animation of pill.getAnimations())animation.cancel();
  pill.hidden=designIsDirty();
  if(pill.hidden)return;
  $('saveQuickStatus').hidden=true;
  pill.querySelector('span').textContent=tr('sealSaved');
  const duration=matchMedia('(prefers-reduced-motion: reduce)').matches?0:200;
  const fade=pill.animate([{opacity:1},{opacity:0}],{delay:3000,duration});
  fade.onfinish=()=>{pill.hidden=true};
 }
 async function submit(copy,startNew){
  if(saving)return;
  const previous=copy?null:current;
  const body=Object.fromEntries(new FormData(form));
  if(previous)body.revision=previous.revision;
  const submitted=s, baseline=JSON.stringify(s), draft=$('text').value;
  const token=auth.sealSession;
  setSaving(true);
  $('sealFeedback').textContent=tr('sealPending');
  try{
   body.document=DesignFile.encode(s,G);
   const art=cardArt(s,G);
   body.preview=art.length>MAX_PREVIEW?'':art;
   const key=previous?null:await createKey(body,token,!!current);
   if(token!==auth.sealSession)return;
   const row=await request(previous?.id,body,key);
   if(token!==auth.sealSession){
    // A late success confirms ownership only for the unchanged submission.
    if(!current&&!editor.open&&s===submitted&&JSON.stringify(s)===baseline&&$('text').value===draft){
     clearAccountDesign();
    }
    return;
   }
   if(!current)forgetCreate();
   restore(row);
   designBaseline=baseline;
   updateDesignDirty();
   editor.close();
   confirmSave();
   if(startNew&&!designIsDirty())startNewSeal();
  }catch(error){
   if(token===auth.sealSession){
    editor.classList.remove('confirm-save');
    $('chooseCopy').hidden=true;
    $('sealFeedback').textContent=requestError(error);
    $('sealCopy').hidden=!previous;
   }
  }finally{
   if(token===auth.sealSession)setSaving(false);
  }
 }
 function element(tag,text,style){
  const node=document.createElement(tag);
  node.textContent=text;
  if(style)node.className=style;
  return node;
 }
 function cardArt(design,registry){
  return design.positions.some(pos=>pos.pendingFont)?'':C.layered(design,registry,'card').svg;
 }
 async function preview(node){
  const id=node.dataset.id, serial=generation;
  const active=()=>serial===generation&&node.isConnected&&node.dataset.id===id;
  try{
   if(!previews.has(id)){
    const summary=rows.find(row=>row.id===id);
    const {document:raw,preview:stored,dimensions:storedSize,...metadata}=await request(id+'/preview');
    if(!active())return;
    let svg=stored,size=storedSize;
    if(!svg){
     const trial=DesignFile.decode(raw), registry=G.filter(g=>!g.sourceRecord);
     await prepareDesign(trial,registry);
     if(!active())return;
     restoreSources(trial,registry);
     svg=cardArt(trial,registry);
     if(!svg)throw Error();
     size=trial.dimensions;
    }
    const dimensions=size?size.width+' × '+size.height+' mm':'';
    const url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));
    if(metadata.revision>summary.revision){
     Object.assign(summary,metadata);
     if(previews.has(id))URL.revokeObjectURL(previews.get(id).url);
     previews.set(id,{url,dimensions});
     renderRows();
     if(detail.open&&selected===summary)show(summary);
     return;
    }
    if(metadata.revision<summary.revision||previews.has(id))URL.revokeObjectURL(url);
    else previews.set(id,{url,dimensions});
   }
   const image=new Image();
   image.alt='';
   image.src=previews.get(id).url;
   if(node===$('sealPicture')&&selected?.id===id)$('sealDimensions').textContent=previews.get(id).dimensions;
   node.replaceChildren(image);
  }catch{
   if(active()&&!node.querySelector('img'))node.textContent=tr('previewMissing');
  }
 }
 const observer=new IntersectionObserver(entries=>{
  for(const entry of entries)if(entry.isIntersecting){
   observer.unobserve(entry.target);
   preview(entry.target);
  }
 });
 function picture(node,row){
  node.dataset.id=row.id;
  node.textContent=tr('sealLoading');
  observer.observe(node);
 }
 function show(row){
  selected=row;
  $('sealTemplate').hidden=row.shape==='whole';
  $('sealDimensions').textContent='';
  $('sealDetailTitle').textContent=row.title;
  $('sealNames').textContent=join([...new Set([row.englishName,row.chineseName,row.inscription])]);
  $('sealNotes').textContent=row.description;
  const updated=date(row,{dateStyle:lang==='zh'?'long':'medium'});
  $('sealInfo').textContent=[shapeName(row.shape),statusName(row),updated].join(' · ');
  $('shareResult').textContent='';
  $('receivedPostcard').hidden=!row.sharedBy;
  $('receivedPostcard').replaceChildren(row.message||'',element('i','— '+row.sharedBy));
  $('sealError').textContent='';
  picture($('sealPicture'),row);
  if(!detail.open){
   // A new visit may reuse the very same row as a dismissed Open.
   designSerial++;
   $('sealOpen').disabled=$('sealTemplate').disabled=$('sealEditDetails').disabled=false;
   detail.showModal();
  }
 }
 function renderRows(){
  observer.disconnect();
  if(detail.open&&!$('sealPicture').querySelector('img'))observer.observe($('sealPicture'));
  const query=$('sealQuery').value.trim().normalize().toLowerCase();
  const shape=$('sealShape').value,status=$('sealFilter').value;
  const origin=$('sealOrigin').value;
  const matches=rows.filter(row=>
   (!origin||!!row.sharedBy===(origin==='shared'))&&
   (!shape||shape===row.shape)&&(!status||status===row.status)&&
   [row.title,row.englishName,row.chineseName,row.inscription,row.description]
    .some(text=>text.normalize().toLowerCase().includes(query)));
  if($('sealSort').value==='title')matches.sort((a,b)=>a.title.localeCompare(b.title));
  $('sealCount').textContent=lang==='zh'?matches.length+' 枚印章':matches.length+(matches.length===1?' seal':' seals');
  $('sealsNoResults').hidden=matches.length!==0;
  $('sealGrid').replaceChildren();
  let selectedCard;
  for(const row of matches){
   const card=element('button','','saved-card'),paper=element('span','','saved-paper');
   if(row===selected)selectedCard=card;
   card.append(paper,element('strong',row.title),element('span',join([row.englishName,row.chineseName])),
    element('span',join([row.inscription,shapeName(row.shape)])),
    element('small',join([statusName(row),date(row)]),row.status));
   card.onclick=()=>show(row);
   if(row.sharedBy)card.append(element('span',tr('sharedFrom')+row.sharedBy,'shared-by'));
   $('sealGrid').append(card);
   picture(paper,row);
  }
  if(detail.open){
   // Rebuilding the grid removes the button that opened the dialog.
   detail.onclose=()=>{
    detail.onclose=null;
    if(collection.open&&!detail.open)(selectedCard||$('sealQuery')).focus();
   };
  }
 }
 function clear(){
  $('sealQuery').value=$('sealOrigin').value=$('sealShape').value=$('sealFilter').value='';
  $('sealSort').value='recent';
  renderRows();
 }
 $('sealClear').onclick=clear;
 for(const id of ['sealQuery','sealShape','sealFilter','sealOrigin','sealSort'])$(id).oninput=renderRows;
 $('mySeals').onclick=()=>{
  collection.showModal();
  loadCollection();
 };
 async function loadCollection(){
  const serial=++generation;
  $('sealsEmpty').hidden=$('sealsCollection').hidden=true;
  $('sealsMessage').textContent=tr('sealLoading');
  try{
   const data=await request();
   if(serial!==generation||!collection.open)return;
   rows=data.items;
   $('sealsMessage').textContent='';
   $('sealsEmpty').hidden=!!rows.length;
   $('sealsCollection').hidden=!rows.length;
   $('sealShape').replaceChildren(new Option(tr('allShapes'),''));
   for(const shape of new Set(rows.map(row=>row.shape)))$('sealShape').add(new Option(shapeName(shape),shape));
   clear();
  }catch{if(serial===generation)$('sealsMessage').textContent=tr('sealFailure')}
 }
 let shareKey;
 function clearShare(){
  shareKey=null;
  shareForm.reset();
  $('giftPicture').replaceChildren();
  for(const id of ['giftCharacters','giftEnglish','giftMessage','giftSignature','shareStatus'])$(id).textContent='';
  lockShare(false);
 }
 function lockShare(busy){
  for(const field of shareForm.elements)field.disabled=busy;
  $('shareCancel').disabled=busy;
 }
 function previewNote(){
  $('giftMessage').textContent=$('shareMessage').value.trim();
  const name=$('shareName').value.trim();
  $('giftSignature').textContent=name?'— '+name:'';
 }
 shareForm.oninput=previewNote;
 $('sealShare').onclick=()=>{
  clearShare();
  shareKey=crypto.randomUUID();
  $('giftCharacters').textContent=selected.inscription||selected.chineseName;
  $('giftEnglish').textContent=selected.englishName;
  picture($('giftPicture'),selected);
  sharing.showModal();
 };
 $('shareCancel').onclick=()=>sharing.close();
 sharing.oncancel=event=>{if($('shareSend').disabled)event.preventDefault()};
 sharing.onclose=()=>{if(!sharing.open)clearShare()};
 shareForm.onsubmit=async event=>{
  event.preventDefault();
  if($('shareSend').disabled)return;
  const key=shareKey,row=selected,email=$('shareEmail').value.trim();
  const signature=$('shareName').value.trim(),message=$('shareMessage').value.trim();
  if(!signature){$('shareName').value='';$('shareName').reportValidity();return}
  lockShare(true);
  $('shareStatus').textContent=tr('shareSending');
  try{
   await request(row.id+'/share',{email,signature,message,revision:row.revision},key);
   if(key!==shareKey)return;
   sharing.close();
   $('shareResult').textContent=tr('shareSent')+email;
  }catch(error){
   if(key!==shareKey)return;
   lockShare(false);
   const reason={403:'shareUnavailable',409:'shareChanged',422:'shareIncomplete',429:'shareLimit'};
   $('shareStatus').textContent=tr(reason[error.status]||'shareFailed');
  }
 };
 $('sealBack').onclick=()=>detail.close();
 $('sealsClose').onclick=()=>collection.close();
 collection.onclose=releaseCards;
 $('sealNew').onclick=$('sealsCreate').onclick=()=>{collection.close();$('newSeal').click()};
 $('sealOpen').onclick=()=>openSelected(false);
 $('sealTemplate').onclick=()=>openSelected(true);
 async function openSelected(template){
  if(designIsDirty()&&!confirm(tr('replaceSeal')))return;
  const row=selected, serial=++designSerial;
  const active=()=>serial===designSerial&&detail.open&&selected===row;
  $('sealOpen').disabled=$('sealTemplate').disabled=$('sealEditDetails').disabled=true;
  try{
   const {document:raw,...metadata}=await request(row.id);
   if(!active())return;
   const trial=DesignFile.decode(raw);
   await prepareDesign(trial,G);
   if(!active())return;
   if(template&&trial.whole)throw Error('sealFailure');
   openDocument(trial,template?null:metadata,template);
   detail.close();
   collection.close();
   if(template){$('text').focus();$('text').select()}
  }catch(error){if(active())$('sealError').textContent=requestError(error)}
  finally{if(active())$('sealOpen').disabled=$('sealTemplate').disabled=$('sealEditDetails').disabled=false}
 }
 function allowSignOut(){
  return !(current||templateIds)||!designIsDirty()||confirm(tr('signOutDraft'));
 }
 return {session,save,allowSignOut,current:()=>current,templateIds:()=>templateIds,restore};
})();
