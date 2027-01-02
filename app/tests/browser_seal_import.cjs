'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const path=require('node:path');
const {execFileSync}=require('node:child_process');

const vector='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" role="img" aria-label="串十">'+
 '<g stroke="#842020" fill="none" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">'+
 '<rect x="10" y="10" width="180" height="180" rx="8"/><path d="M100 10V190" stroke-width="1"/>'+
 '<g aria-label="串" transform="translate(115 30) scale(1.2 1.4)"><path vector-effect="non-scaling-stroke" d="M25 0V100M25 30C0 30 0 50 25 50C50 50 50 30 25 30ZM25 60Q0 70 25 80Q50 70 25 60Z"/></g>'+
 '<g aria-label="十"><path d="M55 28V172M28 100H82"/></g></g></svg>';
const svgFile=text=>({name:'seal.svg',mimeType:'image/svg+xml',buffer:Buffer.from(text)});

(async()=>{
 const browser=await chromium.launch(process.env.SEALCRAFT_CHROMIUM?{executablePath:process.env.SEALCRAFT_CHROMIUM}:{channel:'chrome'});
 try{
  const page=await browser.newPage();
  page.setDefaultTimeout(4000);
  const errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(process.argv[2]||pathToFileURL(path.resolve(__dirname,'../web/index.html')).href);
  const decode=async text=>page.evaluate(async text=>{
   const file=new File([text],'seal.svg',{type:'image/svg+xml'});
   const [seal]=SealImport.detectSeals(await SealImport.decode(file));
   return SealImport.traceForms(seal);
  },text);
  for(const unsafe of ['<image href="https://example.org"/>','<script>alert(1)</script>','<path onclick="alert(1)"/>']){
   await assert.rejects(decode(vector.replace('</svg>',unsafe+'</svg>')),/unsupported-svg/);
  }
  const parts=await decode(vector);
  assert.deepEqual(parts.map(p=>p.label),['串','十']);
  assert.match(parts[0].path,/C.*Q/);
  assert.ok(parts[1].stroke>0);

  const combined=vector.replace(/<g aria-label="串".*<\/g><\/g><\/svg>/,
   '<path d="M125 50V150H165V50ZM30 50V150H70V50Z"/></g></svg>');
  const separated=await decode(combined);
  assert.equal(separated.length,2);
  assert.ok(separated.every(p=>p.stroke===0),'a compound path spanning both regions must be split');
  const grouped=await decode(vector.replace('<path d="M55 28V172M28 100H82"/>',
   '<path d="M55 28V172"/><path d="M28 100H82"/>'));
  assert.equal(grouped[1].label,'十');
  assert.ok(grouped[1].stroke>0);
  const open=async()=>{
   await page.click(page.viewportSize().width<960?'#navTrigger':'#fileTrigger');
   await page.click('#sealImportOpen');
  };
  await open();
  await page.setInputFiles('#sealFile',svgFile(vector));
  await page.waitForSelector('#sealApply:enabled');
  const labels=page.locator('#sealLabels input');
  assert.equal(await labels.nth(0).inputValue(),'串');
  await labels.nth(1).fill('甲乙');
  assert.ok(await page.isDisabled('#sealApply'));
  await labels.nth(1).fill('甲');
  await page.click('#sealApply');
  assert.equal(await page.inputValue('#text'),'串甲');
  assert.equal(await page.locator('#art [data-position]').count(),2);
  await page.waitForSelector('#main-divider-x',{state:'attached'});
  const raw=await page.evaluate(()=>DesignFile.encode(s,G));
  const exported=execFileSync(process.execPath,[path.resolve(__dirname,'../seals/validate.cjs'),'--artwork'],{input:raw,encoding:'utf8'});
  assert.equal(exported,await page.evaluate(()=>C.artworkSVG(s,G)));
  await page.click('#undo');
  assert.equal(await page.inputValue('#text'),'王安');
  await page.click('#redo');
  assert.equal(await page.inputValue('#text'),'串甲');
  await page.click('[data-tab="layout"]');
  await page.locator('#global-dividerX').press('Home');
  assert.equal(await page.locator('#main-divider-x').count(),0);
  await page.click('[data-tab="advanced"]');
  await page.click('#positions button:last-child');
  await page.click('#autoForm');
  await page.click('#customForms button');
  assert.ok(await page.evaluate(()=>!!g().customRecord));

  await page.setViewportSize({width:375,height:720});
  await open();
  await page.setInputFiles('#sealFile',svgFile(vector));
  await page.waitForSelector('#sealApply:enabled');
  assert.ok(await page.locator('#sealImportDialog').evaluate(el=>el.scrollWidth<=el.clientWidth));
  await page.setInputFiles('#sealFile',svgFile('<svg/>'));
  await page.waitForSelector('#sealStatus:not(:empty)');
  assert.ok(await page.isDisabled('#sealApply'));
  await page.keyboard.press('Escape');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'navTrigger');
  const cut=await page.evaluate(()=>{
   const canvas=document.createElement('canvas');
   canvas.width=canvas.height=120;
   const ctx=canvas.getContext('2d');
   ctx.fillStyle='#a63027';
   ctx.fillRect(10,10,100,100);
   ctx.clearRect(42,22,36,33);
   ctx.clearRect(40,63,40,32);
   return canvas.toDataURL().split(',')[1];
  });
  await open();
  await page.setInputFiles('#sealFile',{name:'cut.png',mimeType:'image/png',buffer:Buffer.from(cut,'base64')});
  await page.waitForSelector('#sealLabels input');
  assert.equal(await labels.count(),2);
  assert.equal(await page.inputValue('#sealImportGrid'),'stack');
  const opacity=()=>page.locator('#sealVector use').evaluateAll(nodes=>nodes.map(node=>Number(getComputedStyle(node).opacity)));
  await labels.first().focus();
  assert.deepEqual(await opacity(),[1,.28]);
  await labels.last().focus();
  assert.deepEqual(await opacity(),[.28,1]);
  await page.click('#sealImportTitle');
  assert.deepEqual(await opacity(),[1,1]);
  await page.keyboard.press('Escape');
  const sheet=await page.evaluate(()=>{
   const canvas=document.createElement('canvas');
   canvas.width=400;canvas.height=200;
   const ctx=canvas.getContext('2d');
   ctx.fillStyle='#a63027';
   for(const left of [0,200]){
    ctx.strokeStyle='#a63027';ctx.lineWidth=4;
    ctx.strokeRect(left+10,10,180,180);
    ctx.fillRect(left+99,10,2,180);
    ctx.fillRect(left+30,40,40,120);
    ctx.fillRect(left+130,40,40,120);
   }
   return canvas.toDataURL().split(',')[1];
  });
  await open();
  await page.setInputFiles('#sealFile',{name:'sheet.png',mimeType:'image/png',buffer:Buffer.from(sheet,'base64')});
  await page.click('#sealCandidates button');
  await page.click('#sealImportBack');
  await page.click('#sealCandidates button:last-child');
  await page.click('#sealAdjust summary');
  await page.selectOption('#sealImportGrid','single');
  assert.equal(await labels.count(),1);
  await page.selectOption('#sealImportGrid','side');
  await page.click('#sealAdjust summary');
  await page.click('#sealDividerX');
  assert.equal(await page.locator('#import-divider-x').count(),0);
  await labels.nth(0).fill('串');
  await labels.nth(1).fill('乙');
  await page.click('#sealBorder');
  assert.equal(await labels.nth(1).inputValue(),'乙');
  assert.equal(await page.locator('#import-border path').count(),0);
  await page.locator('#sealVector svg').click({position:{x:100,y:60}});
  assert.ok(await labels.first().evaluate(input=>input===document.activeElement));
  assert.deepEqual(await opacity(),[1,.28]);
  await page.click('#sealFormsOnly');
  assert.equal(await page.inputValue('#text'),'串甲');
  await page.click('#positions button:first-child');
  assert.equal(await page.locator('#customForms button').count(),2);
  await page.click('#customForms button:last-child');
  assert.equal(await page.evaluate(()=>g().customRecord.stroke),0);
  await page.evaluate(raw=>{
   savedSeals.session({sealSession:'test'});
   openDocument(DesignFile.decode(raw),{title:'Test',id:'imported'});
   savedSeals.session({});
  },raw);
  assert.equal(await page.evaluate(()=>G.filter(item=>item.customRecord).length),0);
  assert.equal(await page.locator('#customForms button').count(),0);
  assert.deepEqual(errors,[]);
  console.log('Seal import passed');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
