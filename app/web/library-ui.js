'use strict';
Object.assign(en,{
 privacy:'Privacy',privacyNotice:'Privacy notice',historicalForms:'Historical forms',chooseForms:'Forms',fontForms:'Font forms',addLocalFont:'Add local font',browseAll:'Browse historical forms',compareForms:'Original / Vector. Each batch is ordered by visual similarity.',importPack:'Import form pack',wholeAsset:'Whole source asset',wholeHint:'The source image is one editable vector path, including any existing border.',newSeal:'New seal',findSource:'Find source forms',impressions:'Whole assets',libraryQuery:'Character or inscription (blank to browse)',search:'Search',previous:'Previous',next:'Next',
 phoneticName:'Translate to Chinese',nameHint:'Translate an English name or short phrase into Traditional Chinese (up to 100 characters).',spokenName:'English name or phrase',generateName:'Translate',translationPrivacy:'Translation works best for phrases and may struggle with names. An external translation service receives and stores your text and may display it publicly. Submit only text you are comfortable sharing. Free limit: 5,000 characters per day.',translatedText:'Chinese translation',translationReview:'Review and edit the result before applying. A translation may approximate pronunciation or meaning and may not produce a culturally appropriate Chinese name.',translationInvalidInput:'Enter a name or phrase of up to 100 characters without control characters.',invalidTranslation:'Enter 1–12 Chinese characters. Edit punctuation or other text before applying.',translationLoading:'Translating…',translationLimit:'The free translation limit has been reached. Try again later or enter Chinese characters directly.',translationUnavailable:'Translation is unavailable right now. Try again later or enter Chinese characters directly.',translationBlocked:'This preview’s server security policy blocks translation. Save your design and open it in a fresh SealCraft preview.',translationNoResult:'The translation service did not return a usable Chinese translation. Try a different phrase or enter Chinese characters directly.',useName:'Use in seal'
});
Object.assign(zh,{
 privacy:'隱私權',privacyNotice:'隱私權聲明',historicalForms:'歷史字形',chooseForms:'字形',fontForms:'字型字形',addLocalFont:'載入本機字型',browseAll:'瀏覽歷史字形',compareForms:'原圖 / 向量。每批結果依外形相似度排列。',importPack:'載入字形包',wholeAsset:'完整來源圖像',wholeHint:'完整來源圖像保留為單一可編輯向量路徑，包含原有邊框。',newSeal:'新建印章',findSource:'尋找來源字形',impressions:'完整來源圖像',libraryQuery:'字或印文（留空瀏覽）',search:'搜尋',previous:'上一頁',next:'下一頁',
 phoneticName:'翻譯為中文',nameHint:'將英文姓名或短語翻譯為繁體中文（最多 100 個字元）。',spokenName:'英文姓名或短語',generateName:'翻譯',translationPrivacy:'翻譯較適合短語，姓名音譯可能不準確。外部翻譯服務會接收並保留您的文字，且可能公開顯示。請僅提交您願意分享的文字。每日免費額度為 5,000 個字元。',translatedText:'中文譯文',translationReview:'套用前請確認並編輯譯文。翻譯可能依讀音或字義處理，未必能提供符合中文文化習慣的姓名。',translationInvalidInput:'請輸入最多 100 個字元的姓名或短語，且不得含有控制字元。',invalidTranslation:'請輸入 1 至 12 個中文字。套用前請編輯標點符號或其他文字。',translationLoading:'正在翻譯…',translationLimit:'已達免費翻譯額度。請稍後再試，或直接輸入中文字。',translationUnavailable:'翻譯服務暫時無法使用。請稍後再試，或直接輸入中文字。',translationBlocked:'此預覽的伺服器安全政策阻擋翻譯。請儲存設計檔，再於新啟動的 SealCraft 預覽開啟。',translationNoResult:'翻譯服務未傳回可用的中文譯文。請嘗試其他短語，或直接輸入中文字。',useName:'套用至印章'
});
const localText=(english,chinese)=>lang==='zh'?chinese:english;
const catalogState=prefix=>({prefix,kind:'forms',reading:'',target:null,query:null,next:0,rows:[],keys:new Set(),serial:0,skipped:0,loading:false,error:false,press:null,selectedIndex:-1,selectionIntent:0,selectionError:false,cache:new Map()});
const maker=catalogState('maker'),library=catalogState('library');
const api=async(path,params={})=>{
 if(location.protocol==='file:')throw Error('Historical forms unavailable');
 const response=await fetch('/api/'+path+'?'+new URLSearchParams(params));
 if(!response.ok)throw Error('Historical forms unavailable');
 return response.json();
};
const mediaURL=(key,kind)=>'/api/media?'+new URLSearchParams({key,kind});
const targetFor=ctx=>s.positions.find(q=>q.id===ctx.target);
function sourceTitle(info){
 if(!info)return '';
 return (lang==='en'?info.titleEnglish:null)||info.title||info.database||'';
}
const sourceUnknown=()=>localText('Unknown','不詳');
function sourceDetailsHTML(info){
 const rows=[];
 const add=(label,value)=>rows.push([label,value||sourceUnknown()]);
 const title=sourceTitle(info)||sourceUnknown();
 const heading='<h3 class="source-work-title">'+esc(title)+'</h3>'+((lang==='en'&&info.titleEnglish&&info.title)?'<p class="hint source-original-title">'+esc(info.title)+'</p>':'');
 if(info.workCredit)add(localText('Source-work credit','來源書籍署名'),(lang==='en'?info.workCreditEnglish:info.workCreditChinese)||info.workCredit);
 add(localText('Original artist','原始作者'),info.originalArtist);
 add(localText('Original period','原始年代'),info.originalPeriod);
 if(info.publicationDate)add(localText('Source edition publication','來源版本出版年份'),info.publicationDate);
 if(info.dateNote)add(localText('Source-work date note','來源書籍日期說明'),(lang==='zh'?info.dateNoteChinese:null)||info.dateNote);
 if(info.holder)add(localText('Holding institution','典藏機構'),(lang==='en'?info.holderEnglish:null)||info.holder);
 if(info.characterReading){
  add(localText('Character reading','單字讀法'),info.characterReading);
  add(localText('Reading information','讀法說明'),info.readingStatus==='source_label'?localText('Attributed by the source','來源標註'):info.readingStatus==='conflicting_source_label'?localText('Conflicting source readings','來源讀法有歧異'):localText('Suggested reading, unconfirmed','推測讀法，尚未確認'));
 }
 if(info.assetKind==='whole'&&!info.inscriptions?.length)add(localText('Full inscription reading','完整印文讀法'),null);
 for(const item of info.inscriptions||[]){
  add(localText('Full inscription reading','完整印文讀法'),item.original);
  if(item.verification_status!=='human_verified')add(localText('Reading information','讀法說明'),localText('Recorded transcription, not independently verified','已有釋文，尚未獨立確認'));
  if(lang==='en')add('Possible English meaning',item.english||'Uncertain');
  if(lang==='en'&&item.english&&item.uncertainty)add('Translation note',item.uncertainty);
 }
 if(info.renderMethod==='pixel_boundary_crop_trace')add(localText('Vector','向量'),localText('New crop trace','新裁圖描線'));
 if(info.renderMethod==='baseline_fallback')add(localText('Vector','向量'),localText('Baseline vector','原始向量'));
 if(info.license)add(localText('Source notice','來源授權資訊'),info.license);
 const titleNote=lang==='en'&&info.titleEnglish&&info.titleTranslationNote?'<p class="hint">'+esc(info.titleTranslationNote)+'</p>':'';
 let sourceLink='';
 if(info.link&&/^https:\/\//.test(info.link.url)){
  const label=info.link.scope==='exact'?localText('Exact record','單字或圖像原始記錄'):info.link.relatedEdition?localText('Book catalog (1981 edition; local copy is the 1994 printing)','書目（1981 年版；本地為 1994 年印刷本）'):localText('Book or volume page','書籍或卷冊頁面');
  sourceLink='<p class="source-link"><a href="'+esc(info.link.url)+'" target="_blank" rel="noopener noreferrer">'+localText('Sources','來源連結')+'</a><span>'+esc(label)+'</span></p>';
 }else sourceLink='<p class="hint">'+localText('No verified source-record link available.','尚無已確認的來源記錄連結。')+'</p>';
 return heading+'<dl class="source-details">'+rows.map(([label,value])=>'<dt>'+esc(label)+'</dt><dd>'+esc(value)+'</dd>').join('')+'</dl>'+titleNote+sourceLink;
}
function fallbackSourceInfo(source,reading=null,status=null){
 return {title:source.title!==source.sourceId?source.title:null,database:source.dataset!==source.title?source.dataset:null,
  workCredit:source.creator==='Unspecified'?null:source.creator,originalArtist:null,originalPeriod:null,
  assetKind:['whole_impression','compound_impression'].includes(source.role)?'whole':reading?'form':'crop',characterReading:reading,readingStatus:status,inscriptions:[],license:source.license,renderMethod:source.renderMethod};
}
let sourceDetailSerial=0,shownSourceInfo=null;
$('sourceDialog').addEventListener('close',()=>{shownSourceInfo=null;sourceDetailSerial++});
function displaySourceInfo(info){
 shownSourceInfo=info;
 $('sourceTitle').textContent=localText('Source details','來源詳細資料');
 $('sourceBody').innerHTML=sourceDetailsHTML(info);
 if(!$('sourceDialog').open)$('sourceDialog').showModal();
 $('sourceClose').focus();
}
globalThis.showSourceDetails=async(source,reading=null,status=null)=>{
 const serial=++sourceDetailSerial;
 displaySourceInfo(fallbackSourceInfo(source,reading,status));
 try{
  const info=await api('source-info',{key:source.record,...(reading?{reading}:{})});
  if(serial===sourceDetailSerial&&$('sourceDialog').open){shownSourceInfo={...info,renderMethod:source.renderMethod};$('sourceBody').innerHTML=sourceDetailsHTML(shownSourceInfo)}
 }catch{
  try{
   const work=await api('source-work',{sourceId:source.sourceId});
   if(serial===sourceDetailSerial&&$('sourceDialog').open&&work.title===source.title){
    shownSourceInfo={...fallbackSourceInfo(source,reading,status),...work};$('sourceBody').innerHTML=sourceDetailsHTML(shownSourceInfo);
   }
  }catch{}
 }
};
let wholeSourceKey=null,wholeSourceSerial=0,wholeSourceInfo=null;
globalThis.updateWholeSource=async()=>{
 if(!s.whole){wholeSourceKey=null;wholeSourceInfo=null;return}
 const source=s.whole.source;
 if(wholeSourceKey===source.record){
  if(wholeSourceInfo)$('wholeTitle').textContent=sourceTitle(wholeSourceInfo)||sourceUnknown();
  return;
 }
 wholeSourceKey=source.record;wholeSourceInfo=null;
 const serial=++wholeSourceSerial;
 try{
  const info=await api('source-info',{key:source.record});
  if(serial===wholeSourceSerial&&s.whole?.source.record===source.record){wholeSourceInfo=info;$('wholeTitle').textContent=sourceTitle(info)||sourceUnknown()}
 }catch{}
};
$('wholeSource').onclick=()=>globalThis.showSourceDetails(s.whole.source);
function rowSourceInfo(r){return {...(r.sourceInfo||fallbackSourceInfo({title:r.title,creator:r.creator,license:r.rights},r.reading,r.evidence)),renderMethod:r.method}}
const resultHost=ctx=>$(ctx.prefix+'Results');
const catalogKey=row=>row.key+'|'+(row.reading??'');
function matchesCatalogSource(source,row){
 return source?.record===row.key&&(!row.vectorHash||source.svgSha256===row.vectorHash);
}
function matchesCatalogForm(glyph,row){
 return glyph?.character===row.reading&&matchesCatalogSource(glyph?.sourceRecord?.source,row);
}
function acceptsReading(target,row){
 return !!target&&Traditional.readings(target.char).includes(row.reading);
}
function appliedRow(ctx,row){
 if(ctx.kind==='impressions')return !!s.whole&&matchesCatalogSource(s.whole.source,row);
 const target=targetFor(ctx);
 return acceptsReading(target,row)&&matchesCatalogForm(G.find(g=>g.id===target.glyph),row);
}
function cardLabels(ctx,row){
 const target=targetFor(ctx),whole=ctx.kind==='impressions';
 const ref=whole?localText('Source asset','來源圖像'):localText('Form','字形')+(row.reading?' '+row.reading:'');
 const action=whole?localText('Import source asset','匯入來源圖像'):acceptsReading(target,row)?localText('Apply form','套用字形'):localText('New seal with this character','以此文字新建印章');
 const title=sourceTitle(rowSourceInfo(row));
 const context=title?' ('+title+')':'';
 return {apply:ref+context+'. '+action,info:localText('Source details for ','來源詳細資料：')+ref+context};
}
function cardHTML(ctx,row,i){
 const labels=cardLabels(ctx,row),selected=appliedRow(ctx,row);
 return '<article class="historical-card"><button type="button" class="historical-tile" aria-pressed="'+!!selected+'" aria-label="'+esc(labels.apply)+'" data-library-use="'+i+'" data-library-key="'+esc(row.key)+'">'+
  '<span class="tile-head">'+(row.reading?'<span class="tile-reading">'+esc(row.reading)+'</span>':'')+'<span class="tile-check" aria-hidden="true">✓</span></span>'+
  '<span class="historical-pair"><img loading="lazy" decoding="async" alt="'+localText('Original','原圖')+'" src="'+esc(mediaURL(row.key,'crop'))+'"><img loading="lazy" decoding="async" alt="'+localText('Vector','向量')+'" src="'+esc(mediaURL(row.key,'vector'))+'"></span></button>'+
  '<button type="button" class="historical-source" data-source-info="'+i+'" aria-label="'+esc(labels.info)+'"><span aria-hidden="true">i</span></button></article>';
}
function appendCards(ctx,start){
 $(ctx.prefix+'Sentinel').insertAdjacentHTML('beforebegin',ctx.rows.slice(start).map((row,i)=>cardHTML(ctx,row,start+i)).join(''));
}
function syncSelection(ctx){
 const host=resultHost(ctx),next=ctx.rows.findIndex(row=>appliedRow(ctx,row));
 if(ctx.selectedIndex!==next){
  if(ctx.selectedIndex>=0)host.querySelector('[data-library-use="'+ctx.selectedIndex+'"]')?.setAttribute('aria-pressed','false');
  if(next>=0)host.querySelector('[data-library-use="'+next+'"]')?.setAttribute('aria-pressed','true');
  ctx.selectedIndex=next;
 }
 if(ctx===library){
  const target=targetFor(ctx);
  $('libraryTarget').textContent=ctx.kind==='impressions'?localText('Choose a whole source asset','選擇完整來源圖像'):target?localText('Choose a form for #','選擇字位 #')+(s.positions.indexOf(target)+1)+' '+target.char:'';
 }
}
function updateCardLabels(ctx){
 for(const button of resultHost(ctx).querySelectorAll('[data-library-use]')){
  const row=ctx.rows[Number(button.dataset.libraryUse)],labels=cardLabels(ctx,row),article=button.parentElement;
  button.setAttribute('aria-label',labels.apply);
  article.querySelector('[data-source-info]').setAttribute('aria-label',labels.info);
  const images=button.querySelectorAll('img');if(images.length===2){images[0].alt=localText('Original','原圖');images[1].alt=localText('Vector','向量')}
 }
 syncSelection(ctx);
}
function catalogStatus(ctx){
 const status=$(ctx.prefix+'Status'),more=$(ctx.prefix+'More');
 resultHost(ctx).setAttribute('aria-label',localText('Source results','來源搜尋結果'));
 resultHost(ctx).setAttribute('aria-busy',String(ctx.loading));
 more.setAttribute('aria-disabled',String(ctx.loading||ctx.next===null));
 more.textContent=ctx.loading?localText('Loading…','載入中…'):ctx.error?localText('Retry','重試'):ctx.next===null?localText('End of results','已載入全部結果'):localText('Load more','載入更多');
 const count=localText(ctx.rows.length+' loaded','已載入 '+ctx.rows.length+' 筆');
 let message;
 if(ctx.loading)message=ctx.rows.length?count+'. '+localText('Loading more…','載入更多中…'):localText('Loading forms…','載入字形…');
 else if(ctx.error)message=ctx.rows.length?count+'. '+localText('Could not load more. Retry below.','無法載入更多，請在下方重試。'):localText('Could not load historical forms. Try again.','無法載入歷史字形，請重試。');
 else if(ctx.next===null&&!ctx.rows.length)message=ctx.kind==='impressions'?localText('No whole assets match this search. Try another inscription or clear the search to browse.','找不到符合的完整來源圖像。請試其他印文，或清空搜尋以瀏覽。'):localText('No usable forms match this search. Try another character or font.','找不到可用字形，請試其他字或字型。');
 else message=count+(ctx.next===null?localText('. End of results.','，已載入全部結果。'):localText('. Scroll for more.','，向下捲動載入更多。'));
 if(ctx.skipped)message+=' '+localText(ctx.skipped+' records lacked usable vectors.','有 '+ctx.skipped+' 筆資料無可用向量。');
 if(ctx.selectionError)message+=' '+localText('Could not apply this form. Try again.','無法套用此字形，請重試。');
 if(invalidPilot)message+=' '+localText('The optional source form pack is invalid and was skipped.','選用的來源字形包無效，已略過。');
 status.textContent=message;
}
async function loadCatalog(ctx,manual=false){
 if(ctx.loading||ctx.next===null||ctx.error&&!manual)return;
 const serial=ctx.serial,offset=ctx.next;
 ctx.loading=true;ctx.error=false;catalogStatus(ctx);
 try{
  const page=await api('catalog',{reading:ctx.readings[ctx.readingIndex],offset,kind:ctx.kind});
  if(serial!==ctx.serial)return;
  if(page.nextOffset!==null&&(!Number.isInteger(page.nextOffset)||page.nextOffset<=offset))throw Error('Invalid catalog cursor');
  const rows=await groupPage(page.items.map((row,i)=>({...row,number:row.number??offset+i+1})));
  if(serial!==ctx.serial)return;
  const start=ctx.rows.length;
  for(const row of rows){
   const key=catalogKey(row);if(ctx.keys.has(key))continue;
   ctx.keys.add(key);ctx.rows.push(row);
  }
  ctx.next=page.nextOffset;ctx.skipped+=page.skipped;ctx.loading=false;
  if(ctx.next===null&&ctx.readingIndex+1<ctx.readings.length){
   ctx.readingIndex++;
   ctx.next=0;
   if(!rows.length)return loadCatalog(ctx);
  }
  appendCards(ctx,start);syncSelection(ctx);catalogStatus(ctx);
 }catch{
  if(serial===ctx.serial){ctx.loading=false;ctx.error=true;catalogStatus(ctx)}
 }
}
function rememberCatalog(ctx){
 if(ctx.query===null||!ctx.rows.length)return;
 // Keep recent searches inexpensive to restore. Larger grids can be rebuilt
 // from their deterministic catalog order without holding an unbounded cache.
 ctx.cache.delete(ctx.query);
 if(ctx.rows.length>240)return;
 ctx.cache.set(ctx.query,{rows:ctx.rows,next:ctx.next,readingIndex:ctx.readingIndex,skipped:ctx.skipped,scroll:resultHost(ctx).scrollTop});
 if(ctx.cache.size>4)ctx.cache.delete(ctx.cache.keys().next().value);
}
function resetCatalog(ctx,reading,target,kind='forms'){
 const position=s.positions.find(q=>q.id===target);
 const readings=kind!=='forms'?[reading]:position?.char===reading?positionReadings(position):Traditional.readings(reading);
 const query=JSON.stringify([kind,readings]);
 if(ctx.target!==target||ctx.query!==query){ctx.selectionIntent++;ctx.selectionError=false;ctx.press=null}
 ctx.target=target;
 if(ctx.query===query){
  if(ctx===library)updateCardLabels(ctx);else syncSelection(ctx);
  catalogStatus(ctx);return;
 }
 rememberCatalog(ctx);
 ctx.serial++;ctx.query=query;ctx.reading=reading;ctx.kind=kind;ctx.loading=false;ctx.error=false;ctx.selectedIndex=-1;
 const cached=ctx.cache.get(query);
 ctx.cache.delete(query);
 ctx.readings=readings;ctx.readingIndex=cached?.readingIndex||0;
 ctx.rows=cached?.rows||[];ctx.keys=new Set(ctx.rows.map(catalogKey));ctx.next=cached?cached.next:0;ctx.skipped=cached?.skipped||0;
 const host=resultHost(ctx);host.replaceChildren($(ctx.prefix+'Sentinel'));
 appendCards(ctx,0);host.scrollTop=cached?.scroll||0;syncSelection(ctx);catalogStatus(ctx);
 if(!cached)loadCatalog(ctx);
}
globalThis.updateHistoricalGrid=()=>{
 if(s.whole||!p())return;
 const target=p();
 resetCatalog(maker,target.char,target.id);
};
function openLibrary(target,kind='forms'){
 $('libraryReading').value=target?.char||'';
 $('libraryForms').setAttribute('aria-pressed',kind==='forms');
 $('libraryImpressions').setAttribute('aria-pressed',kind==='impressions');
 $('libraryDialog').showModal();
 resetCatalog(library,$('libraryReading').value,target?.id||null,kind);
}
$('libraryOpen').onclick=()=>openLibrary(s.whole?null:p(),s.whole?'impressions':'forms');
$('sourceLibrary').onclick=()=>openLibrary(p());
$('wholeBrowse').onclick=()=>openLibrary(null,'impressions');
$('libraryClose').onclick=()=>$('libraryDialog').close();
$('librarySearch').onsubmit=e=>{e.preventDefault();resetCatalog(library,$('libraryReading').value.trim(),library.target,library.kind)};
$('libraryForms').onclick=()=>{
 $('libraryForms').setAttribute('aria-pressed','true');$('libraryImpressions').setAttribute('aria-pressed','false');
 resetCatalog(library,$('libraryReading').value.trim(),library.target,'forms');
};
$('libraryImpressions').onclick=()=>{
 $('libraryForms').setAttribute('aria-pressed','false');$('libraryImpressions').setAttribute('aria-pressed','true');
 resetCatalog(library,$('libraryReading').value.trim(),library.target,'impressions');
};
// Finalize the order before exposing clickable tiles. Missing/slow images
// retain their records; the deadline prevents late reshuffling.
async function groupPage(rows){
 if(rows.length<2)return rows;
 const canvas=document.createElement('canvas');canvas.width=canvas.height=12;
 const draw=canvas.getContext('2d',{willReadFrequently:true});
 if(!draw)return rows;
 const signatures=Array(rows.length).fill(null);
 const jobs=rows.map(async(row,index)=>{
  const img=new Image();
  img.src=mediaURL(row.key,'vector');
  try{
   await img.decode();
   const scale=12/Math.max(img.naturalWidth,img.naturalHeight),width=img.naturalWidth*scale,height=img.naturalHeight*scale;
   draw.clearRect(0,0,12,12);draw.drawImage(img,(12-width)/2,(12-height)/2,width,height);
   const rgba=draw.getImageData(0,0,12,12).data;
   signatures[index]=Array.from({length:144},(_,i)=>rgba[4*i+3]*(255-rgba[4*i])/65025);
  }catch{}
 });
 let timer;
 await Promise.race([Promise.allSettled(jobs),new Promise(resolve=>{timer=setTimeout(resolve,1200)})]);
 clearTimeout(timer);
 return orderSimilarForms(signatures).map(i=>rows[i]);
}
function catalogVisible(ctx){return ctx===library?$('libraryDialog').open:tab==='advanced'&&!s.whole}
for(const ctx of [maker,library]){
 const host=resultHost(ctx),sentinel=$(ctx.prefix+'Sentinel');
 $(ctx.prefix+'More').onclick=()=>loadCatalog(ctx,true);
 const nearEnd=()=>catalogVisible(ctx)&&host.scrollHeight-host.clientHeight-host.scrollTop<120;
 host.addEventListener('scroll',()=>{if(nearEnd())loadCatalog(ctx)});
 if(typeof IntersectionObserver==='function'){
  new IntersectionObserver(entries=>{
   if(entries.some(e=>e.isIntersecting)&&catalogVisible(ctx)&&ctx.query!==null)loadCatalog(ctx);
  },{root:host,rootMargin:'0px 0px 100px 0px'}).observe(sentinel);
 }
 host.addEventListener('error',e=>{
  if(e.target.tagName==='IMG')e.target.alt=localText('Preview unavailable','無法顯示預覽');
 },true);
 host.addEventListener('pointerdown',e=>{
  const tile=e.target.closest('[data-library-use]');
  ctx.press=tile?{key:tile.dataset.libraryKey,serial:ctx.serial}:null;
 });
 host.onclick=async e=>{
  const details=e.target.closest('[data-source-info]');
  if(details){const row=ctx.rows[Number(details.dataset.sourceInfo)];if(row){sourceDetailSerial++;displaySourceInfo(rowSourceInfo(row))}return}
  const button=e.target.closest('[data-library-use]');if(!button||button.disabled)return;
  if(e.detail>0&&(!ctx.press||ctx.press.key!==button.dataset.libraryKey||ctx.press.serial!==ctx.serial))return;
  ctx.press=null;
  const row=ctx.rows[Number(button.dataset.libraryUse)];if(!row)return;
  const target=targetFor(ctx),serial=ctx.serial,design=s,designIntent=loadSerial,intent=++ctx.selectionIntent;
  // Reselecting the applied form creates no Undo entry. The registry
  // deduplicates identical snapshots so used records remain selectable.
  if(appliedRow(ctx,row)){ctx.selectionError=false;catalogStatus(ctx);if(ctx===library)$('libraryDialog').close();return}
  ctx.selectionError=false;catalogStatus(ctx);
  button.setAttribute('aria-busy','true');
  const current=()=>intent===ctx.selectionIntent&&serial===ctx.serial&&s===design&&designIntent===loadSerial&&
   (ctx===maker?p()?.id===target?.id:$('libraryDialog').open&&targetFor(ctx)===target);
  try{
   if(ctx.kind==='impressions'){
    const whole=SourceForms.whole(await api('whole',{key:row.key}));
    if(!current())return;
    action('import source asset',()=>{s={whole,positions:[],next:s.next||1}});
   }else{
    let form=G.find(glyph=>matchesCatalogForm(glyph,row));
    if(!form){
     const record=await api('select',{key:row.key,reading:row.reading});
     if(!current())return;
     [form]=SourceForms.importPack(JSON.stringify({format:'SealCraft-source-forms',version:1,forms:[record]}),G);
    }
    if(!(target?.glyph===form.id&&acceptsReading(target,row))){
     action('source form',()=>{
      if(target&&s.positions.includes(target)&&acceptsReading(target,row))s.active=target.id;
      else {s=C.create(G,row.reading);tab='advanced'}
      C.choose(s,G,form.id);
     });
    }
   }
   syncSelection(ctx);
   if(ctx===library)$('libraryDialog').close();
  }catch{
   if(current()){ctx.selectionError=true;catalogStatus(ctx)}
  }finally{
   button.removeAttribute('aria-busy');
   if(intent===ctx.selectionIntent)catalogStatus(ctx)
  }
 };
}
const translationOrigin='https://api.mymemory.translated.net';
let nameRequest=null,namePolicyBlocked=false;
const invalidTranslationInput=text=>text.length>100||/\p{C}/u.test(text)||new TextEncoder().encode(text).length>500;
const validTranslationInput=text=>!!text.trim()&&!invalidTranslationInput(text);
const validSealChinese=text=>/^(?:\p{Script=Han}[\uFE00-\uFE0F\u{E0100}-\u{E01EF}]?\p{Zs}*){1,12}$/u.test(text);
function updateTranslationButton(){
 $('generateName').disabled=!!nameRequest||!validTranslationInput($('spokenName').value);
}
function resetTranslation(){
 nameRequest?.abort();nameRequest=null;namePolicyBlocked=false;
 $('nameForm').removeAttribute('aria-busy');$('nameResult').hidden=true;
 $('translatedText').value='';$('nameStatus').textContent=invalidTranslationInput($('spokenName').value)?tr('translationInvalidInput'):'';updateTranslationButton();
}
$('nameOpen').onclick=()=>{
 $('spokenName').value=/[a-z]/i.test($('text').value)?$('text').value.slice(0,100):'';
 resetTranslation();$('nameDialog').showModal();$('spokenName').focus();
};
$('nameClose').onclick=()=>$('nameDialog').close();
$('nameDialog').addEventListener('close',()=>{if(!$('nameDialog').open)resetTranslation()});
$('spokenName').oninput=resetTranslation;
document.addEventListener('securitypolicyviolation',event=>{
 if(!$('nameDialog').open||event.effectiveDirective!=='connect-src'||event.disposition!=='enforce')return;
 if(event.blockedURI!==translationOrigin&&!event.blockedURI.startsWith(translationOrigin+'/'))return;
 // The browser may deliver the violation after fetch has already rejected.
 if(!nameRequest&&$('nameStatus').textContent!==tr('translationUnavailable'))return;
 namePolicyBlocked=true;$('nameStatus').textContent=tr('translationBlocked');
});
async function requestTranslation(text,signal){
 const options={signal,credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',redirect:'error'};
 const url=new URL('/get',translationOrigin);url.searchParams.set('q',text);url.searchParams.set('langpair','en|zh-TW');
 const response=await fetch(url,options);
 if(response.status===429)throw Error('translationLimit');
 if(!response.ok)throw Error('translationUnavailable');
 const data=await response.json();
 if(data?.quotaFinished||Number(data?.responseStatus)===429)throw Error('translationLimit');
 if(Number(data?.responseStatus)!==200)throw Error('translationUnavailable');
 const result=data?.responseData?.translatedText;
 if(typeof result!=='string'||result.length>500||!/\p{Script=Han}/u.test(result))throw Error('translationNoResult');
 return result;
}
$('nameForm').onsubmit=async e=>{
 e.preventDefault();const raw=$('spokenName').value;
 if(nameRequest||!validTranslationInput(raw))return;
 const text=raw.trim();
 resetTranslation();
 const request=new AbortController();nameRequest=request;
 updateTranslationButton();$('nameForm').setAttribute('aria-busy','true');$('nameStatus').textContent=tr('translationLoading');
 const current=()=>nameRequest===request&&$('nameDialog').open;
 const finish=()=>{nameRequest=null;$('nameForm').removeAttribute('aria-busy');updateTranslationButton()};
 const timer=setTimeout(()=>{
  if(!current())return;
  request.abort();$('nameStatus').textContent=tr('translationUnavailable');finish();
 },12000);
 try{
  const result=await requestTranslation(text,request.signal);if(!current())return;
  $('translatedText').value=result;$('nameResult').hidden=false;$('nameStatus').textContent='';$('translatedText').focus();
 }catch(error){
  if(current()){
   const known=['translationLimit','translationNoResult'];
   $('nameStatus').textContent=tr(namePolicyBlocked?'translationBlocked':known.includes(error?.message)?error.message:'translationUnavailable');
  }
 }finally{
  clearTimeout(timer);
  if(current())finish();
 }
};
$('translatedText').oninput=()=>{$('nameStatus').textContent=''};
$('nameResult').onsubmit=e=>{
 e.preventDefault();const raw=$('translatedText').value,text=raw.trim();
 if(/\p{C}/u.test(raw)||!validSealChinese(text)){
  $('nameStatus').textContent=tr('invalidTranslation');$('translatedText').focus();return;
 }
 $('nameDialog').close();$('text').value=text;$('inscriptionApply').click();
};
const originalLocale=setLocale;
setLocale=function(){
 originalLocale();
 if(library.query!==null){updateCardLabels(library);catalogStatus(library)}
 if(maker.query!==null){updateCardLabels(maker);catalogStatus(maker)}
 if($('sourceDialog').open&&shownSourceInfo){$('sourceTitle').textContent=localText('Source details','來源詳細資料');$('sourceBody').innerHTML=sourceDetailsHTML(shownSourceInfo)}
 globalThis.updateWholeSource?.();

};
setLocale();
