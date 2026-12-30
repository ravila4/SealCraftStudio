'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const playwright = require(process.env.SEALCRAFT_PLAYWRIGHT || 'playwright-core');

// Run against local files so sign-in and external services are never contacted.
async function main() {
  const browserName = process.env.SEALCRAFT_BROWSER || 'chromium';
  const executablePath = process.env.SEALCRAFT_BROWSER_EXECUTABLE;
  const browser = await playwright[browserName].launch({executablePath});
  try {
    const context = await browser.newContext({viewport:{width:1280,height:900},acceptDownloads:true});
    const remote = [], errors = [], requests = [], downloads = [];
    await context.route(/^https?:/, route => {
      remote.push(route.request().url());
      return route.abort();
    });
    const page = await context.newPage();
    page.on('pageerror', error => errors.push(error.message));
    page.on('request', request => requests.push(request.url()));
    page.on('download', download => downloads.push(download.suggestedFilename()));
    const el = id => page.locator('#'+id);
    const trigger = el('physicalOrderOpen');
    const dialog = el('physicalOrderDialog');
    const click = id => el(id).click();
    const choice = key => dialog.locator(`[data-physical-choice="${key}"]`);
    const tab = key => page.locator(`#tabs [data-tab="${key}"]`).click();
    const wait = async (predicate, message) => {
      for(let i=0;i<100;i++) {
        if(await predicate()) return;
        await page.waitForTimeout(25);
      }
      assert.fail(message);
    };
    const focused = id => wait(() => page.evaluate(id => document.activeElement.id===id,id), `Expected focus on ${id}`);
    const snapshot = () => page.evaluate(() => ({
      composition:JSON.stringify(s), inscription:$('text').value, undo:JSON.stringify(history),
      dirty:designIsDirty(), dirtyIndicator:$('dirtyMark').hidden, tab
    }));
    const download = async id => {
      const [file] = await Promise.all([page.waitForEvent('download'),click(id)]);
      return {name:file.suggestedFilename(),file:await file.path()};
    };

    await page.goto(pathToFileURL(path.join(__dirname,'../web/index.html')).href);
    await wait(() => page.evaluate(() => typeof s!=='undefined' && s.positions.every(q=>q.glyph)), 'Starter outlines did not load');
    assert.match(await trigger.innerText(),/Coming soon/);
    for(const key of ['face','advanced','layout','style','finish']) {
      await tab(key);
      assert(await trigger.isVisible());
      assert(await el('saveQuick').isEnabled());
      assert(await el('exportOpen').isEnabled());
    }

    // The order preview is available with pending inscription edits and existing undo history.
    await tab('face');
    await page.locator('#shapes [data-shape="circle"]').click();
    await el('text').fill('大吉');
    const draft = await snapshot();
    assert.equal(draft.tab,'face');
    assert(draft.dirty && JSON.parse(draft.undo).length>0);
    const requestCount = requests.length, downloadCount = downloads.length;
    await trigger.press('Enter');
    await focused('physicalOrderClose');
    assert(await dialog.isVisible());
    assert.match(await el('physicalOrderIntro').innerText(),/not available yet/);
    for(const [key,message] of [['artist',/artist consultations/],['stock',/in-stock stone/],['custom',/Custom-made stone/]]) {
      await page.keyboard.press('Tab');
      assert(await choice(key).evaluate(node=>node===document.activeElement));
      await page.keyboard.press('Enter');
      assert.equal(await choice(key).getAttribute('aria-pressed'),'true');
      const text = await el('physicalOrderStatus').innerText();
      assert.match(text,message);
      assert.match(text,/not available yet/);
      assert.match(text,/No orders, messages or design files are sent/);
      assert.deepEqual(await snapshot(),draft);
    }
    await page.keyboard.press('Escape');
    await focused('physicalOrderOpen');
    assert(!await dialog.isVisible());
    assert.deepEqual(await snapshot(),draft);
    await trigger.click();
    assert.equal(await dialog.locator('[aria-pressed="true"]').count(),0);
    assert.equal(await el('physicalOrderStatus').innerText(),'No orders, messages or design files are sent.');
    await click('physicalOrderDone');
    await focused('physicalOrderOpen');
    assert.deepEqual(await snapshot(),draft);
    await trigger.click();
    await click('physicalOrderClose');
    await focused('physicalOrderOpen');
    assert.deepEqual(await snapshot(),draft);
    assert.equal(requests.length,requestCount,'Order preview requested a resource');
    assert.equal(downloads.length,downloadCount,'Order preview triggered a download');

    // Existing Save/Export validation and Undo remain in charge of the editor.
    await click('saveQuick');
    assert.match(await el('saveQuickStatus').innerText(),/Apply your typed inscription/);
    await click('exportOpen');
    assert(await el('artExport').isDisabled());
    await click('exportClose');
    await click('inscriptionApply');
    if(await el('matchDialog').isVisible()) await click('matchApply');
    await wait(() => page.evaluate(() => S.inscriptionText(s)==='大吉' && s.positions.every(q=>q.glyph)), 'Inscription was not applied');
    await tab('finish');
    assert(await el('finishControls').isVisible());
    const originalWear = await page.evaluate(()=>s.wear);
    const adjustWear = () => el('global-wear').evaluate(node => {
      node.value=35;
      node.dispatchEvent(new Event('input',{bubbles:true}));
      node.dispatchEvent(new Event('change',{bubbles:true}));
    });
    await adjustWear();
    assert.equal(await page.evaluate(()=>s.wear),.35);
    await click('undo');
    assert.equal(await page.evaluate(()=>s.wear),originalWear);
    await adjustWear();
    const artwork = await page.evaluate(()=>C.artworkSVG(s,G,false,globalThis.SealUnicodeNotice));
    const design = await download('saveQuick');
    assert.equal(design.name,'sealcraft-design.sealcraft.json');
    assert.equal(JSON.parse(await fs.readFile(design.file,'utf8')).format,'SealCraft-design');
    assert(!await page.evaluate(()=>designIsDirty()));
    await click('exportOpen');
    assert(await el('artExport').isEnabled());
    const svg = await download('artExport');
    assert.equal(svg.name,'sealcraft-seal.svg');
    assert.equal(await fs.readFile(svg.file,'utf8'),artwork);
    await click('exportClose');
    await click('designOpen');
    await el('designInput').setInputFiles(design.file);
    await wait(()=>el('designApply').isEnabled(),'Saved design did not decode');
    await click('designApply');
    await wait(async()=>!await el('designDialog').isVisible(),'Saved design did not reopen');
    assert.equal(await page.evaluate(()=>C.artworkSVG(s,G,false,globalThis.SealUnicodeNotice)),artwork);

    // Measure the fixed action area at narrow widths after layout has settled.
    const measureFooter = async (width,height,language,feedback) => {
      await page.setViewportSize({width,height});
      await wait(()=>page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'Horizontal overflow');
      await wait(()=>page.evaluate(()=>Math.abs(parseFloat(getComputedStyle(document.querySelector('.studio')).paddingBottom)-Math.ceil(document.querySelector('.delivery').getBoundingClientRect().height)-12)<1),'Mobile footer reservation did not match its rendered height');
      await page.evaluate(()=>document.querySelector('.studio').scrollTo(0,document.querySelector('.studio').scrollHeight));
      const geometry = await page.evaluate(() => {
        const delivery=document.querySelector('.delivery'), footer=delivery.getBoundingClientRect();
        const panel=document.querySelector('[data-panel]:not([hidden])').getBoundingClientRect();
        const reset=$('finishReset'), finalControl=reset.getBoundingClientRect();
        const points=[[finalControl.left+finalControl.width/2,finalControl.top+finalControl.height/2],
          [finalControl.left+4,finalControl.top+4],[finalControl.right-4,finalControl.bottom-4]];
        return {height:footer.height, padding:parseFloat(getComputedStyle(document.querySelector('.studio')).paddingBottom),
          footerTop:footer.top, footerBottom:footer.bottom, panelBottom:panel.bottom, finalControlBottom:finalControl.bottom,
          finalControlTop:finalControl.top,finalControlLeft:finalControl.left,finalControlRight:finalControl.right,
          reachable:points.every(([x,y])=>reset.contains(document.elementFromPoint(x,y))),viewport:innerHeight,width:innerWidth};
      });
      assert(geometry.padding>=Math.ceil(geometry.height)+12,JSON.stringify(geometry));
      assert(geometry.finalControlBottom<=geometry.footerTop+1 && geometry.panelBottom<=geometry.footerTop+1,JSON.stringify(geometry));
      assert(geometry.footerBottom<=geometry.viewport+1,JSON.stringify(geometry));
      assert(geometry.finalControlTop>=0 && geometry.finalControlBottom<=geometry.viewport && geometry.finalControlLeft>=0 && geometry.finalControlRight<=geometry.width,JSON.stringify(geometry));
      assert(geometry.reachable,`Finish reset is obscured: ${JSON.stringify(geometry)}`);
      console.log(`${language} ${width}×${height} ${feedback}: footer ${geometry.height.toFixed(1)}px, padding ${geometry.padding.toFixed(1)}px`);
    };
    for(const language of ['en','zh']) {
      await page.setViewportSize({width:1280,height:900});
      await el('language').waitFor({state:'visible'});
      if(language==='zh') await click('language');
      await tab('finish');
      assert.match(await trigger.innerText(),language==='en'?/Coming soon/:/即將推出/);
      await el('text').fill('王安');
      await click('saveQuick');
      assert.match(await el('saveQuickStatus').innerText(),language==='en'?/Apply your typed inscription/:/請先套用/);
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFooter(width,height,language,'draft feedback');
      await page.setViewportSize({width:1280,height:900});
      await el('text').fill('大吉');
      await download('saveQuick');
      assert.match(await el('saveQuickStatus').innerText(),language==='en'?/download started/:/已開始下載/);
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFooter(width,height,language,'save feedback');
      await el('saveQuickStatus').evaluate(node=>node.style.fontSize='34px');
      assert(await el('saveQuickStatus').evaluate(node=>node.getBoundingClientRect().height>parseFloat(getComputedStyle(node).lineHeight)*1.5));
      await measureFooter(320,568,language,'wrapped large-text save feedback');
      await el('saveQuickStatus').evaluate(node=>node.style.removeProperty('font-size'));
      await adjustWear();
      await click('undo');
      // Changing a tab is harmless; reset the feedback via an actual editor action.
      await click('variation');
      assert(!await el('saveQuickStatus').isVisible());
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFooter(width,height,language,'no feedback');
      await page.setViewportSize({width:320,height:360});
      const before = await snapshot();
      await trigger.click();
      await focused('physicalOrderClose');
      assert(await dialog.evaluate(node=>node.scrollWidth<=node.clientWidth+1));
      const dialogHeight=await dialog.evaluate(node=>({scrollHeight:node.scrollHeight,clientHeight:node.clientHeight}));
      assert(dialogHeight.scrollHeight>dialogHeight.clientHeight,`${language} dialog did not require vertical scrolling`);
      console.log(`${language} short dialog: scrollHeight ${dialogHeight.scrollHeight}px > clientHeight ${dialogHeight.clientHeight}px`);
      assert.match(await el('physicalOrderIntro').innerText(),language==='en'?/not available yet/:/尚未開放/);
      for(let i=0;i<5;i++) await page.keyboard.press('Tab');
      await focused('physicalOrderClose');
      const visibleFocus = () => page.evaluate(() => {
        const focus=document.activeElement.getBoundingClientRect(), box=$('physicalOrderDialog').getBoundingClientRect();
        return focus.top>=box.top && focus.bottom<=box.bottom;
      });
      assert(await visibleFocus(),'Wrapped focus is outside the visible dialog');
      await page.keyboard.press('Shift+Tab');
      await focused('physicalOrderDone');
      assert(await visibleFocus(),'Reverse wrapped focus is outside the visible dialog');
      await page.keyboard.press('Escape');
      await focused('physicalOrderOpen');
      assert.deepEqual(await snapshot(),before);
    }
    assert.deepEqual(remote,[]);
    assert.deepEqual(errors,[]);
    console.log(`Physical order, editor, Save/Export and responsive regressions passed (${browserName}).`);
  } finally {
    await browser.close();
  }
}

main().catch(error=>{console.error(error);process.exitCode=1});
