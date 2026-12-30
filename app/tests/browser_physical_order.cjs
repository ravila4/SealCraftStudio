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
    const context = await browser.newContext({viewport:{width:1280,height:900},hasTouch:true,acceptDownloads:true});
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
    // Option-Tab includes buttons in macOS WebKit's keyboard navigation.
    const tabKey = browserName==='webkit' && process.platform==='darwin'?'Alt+Tab':'Tab';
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
    assert.equal(await page.locator('.brand').evaluate(a=>a.href),page.url());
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
      await page.keyboard.press(tabKey);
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

    const reachable = async locator => {
      await locator.scrollIntoViewIfNeeded();
      assert(await locator.evaluate(node=>{
        const r=node.getBoundingClientRect();
        return r.width>0 && r.height>0 && r.top>=0 && r.bottom<=innerHeight+1 &&
          [r.top+3,r.bottom-3].every(y=>node.contains(document.elementFromPoint(r.x+r.width/2,y)));
      }),String(locator));
    };
    const fits = async phone => {
      assert(await page.evaluate(phone=>{
        const art=$('art').getBoundingClientRect(), tabs=$('tabs').getBoundingClientRect();
        return document.documentElement.scrollHeight<=innerHeight &&
          document.documentElement.scrollWidth<=innerWidth &&
          art.top>=document.querySelector('header').getBoundingClientRect().bottom &&
          art.bottom<=innerHeight && art.height>=80 &&
          $('art').contains(document.elementFromPoint(art.x+art.width/2,art.y+art.height/2)) &&
          (!phone || (tabs.bottom<=innerHeight && tabs.top>=innerHeight-100)) &&
          [...document.querySelectorAll('.studio,.workspace,#editor,.tabs button,.delivery')]
            .every(e=>e.scrollWidth<=e.clientWidth+1);
      },phone),JSON.stringify(page.viewportSize()));
    };
    for(const [width,height] of [[320,568],[390,844],[667,320],[844,390],[320,360],[320,320]]){
      await page.setViewportSize({width,height});
      await el('editor').waitFor({state:'hidden',timeout:1500});
      await fits(true);
      for(const key of ['face','advanced','layout','style','finish']){
        const button=page.locator('[data-tab='+key+']');
        await button.tap();
        assert(await el(key+'Panel').isVisible());
        assert.equal(await trigger.isVisible(),key==='finish');
        await el('editor').evaluate(e=>e.scrollTop=e.scrollHeight);
        await fits(true);
        await reachable(button);
      }
      await page.keyboard.press('Escape');
      assert(!await trigger.isVisible());
      assert.equal(await page.evaluate(()=>document.activeElement.dataset.tab),'finish');
      await page.keyboard.press('Enter');
      await focused('editor');
      await page.keyboard.press(tabKey);
      await focused('saveQuick');
      await reachable(el('panelClose'));
      await click('panelClose');
      assert(!await trigger.isVisible());
      await tab('layout');
      await tab('layout');
      assert(!await el('layoutPanel').isVisible());
    }
    for(const [width,height] of [[800,600],[1024,480],[1440,900]]){
      await page.setViewportSize({width,height});
      await trigger.waitFor();
      assert(await el('workspace').locator('#exportOpen').isVisible());
      await fits(false);
      await reachable(trigger);
    }
    await tab('style');
    await el('exportOpen').focus();
    await page.setViewportSize({width:375,height:667});
    await el('panelClose').waitFor();
    assert(await el('finishPanel').isVisible());
    await focused('exportOpen');
    await page.keyboard.press('Enter');
    await focused('exportClose');
    await page.keyboard.press('Escape');
    await focused('exportOpen');
    await page.keyboard.press('Escape');
    assert(!await trigger.isVisible());
    await el('art').tap();
    assert(await el('advancedPanel').isVisible());
    assert(await el('guide').isVisible());
    await page.keyboard.press('Escape');
    assert(!await el('guide').isVisible());
    await page.setViewportSize({width:1280,height:900});
    await trigger.waitFor();
    const measureFinish = async (width,height) => {
      await page.setViewportSize({width,height});
      await page.waitForFunction(()=>$('finishPanel').contains($('delivery')));
      if(!await el('finishPanel').isVisible())await tab('finish');
      await reachable(trigger);
      await reachable(el('finishReset'));
      await fits(true);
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
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFinish(width,height);
      await page.setViewportSize({width:1280,height:900});
      await el('text').fill('大吉');
      await download('saveQuick');
      assert.match(await el('saveQuickStatus').innerText(),language==='en'?/download started/:/已開始下載/);
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFinish(width,height);
      await el('saveQuickStatus').evaluate(node=>node.style.fontSize='34px');
      assert(await el('saveQuickStatus').evaluate(node=>node.getBoundingClientRect().height>parseFloat(getComputedStyle(node).lineHeight)*1.5));
      await measureFinish(320,568);
      await el('saveQuickStatus').evaluate(node=>node.style.removeProperty('font-size'));
      await adjustWear();
      await click('undo');
      // Changing a tab is harmless; reset the feedback via an actual editor action.
      await click('variation');
      assert(!await el('saveQuickStatus').isVisible());
      for(const [width,height] of [[390,844],[360,740],[320,568]]) await measureFinish(width,height);
      await page.setViewportSize({width:320,height:360});
      const before = await snapshot();
      await trigger.click();
      await focused('physicalOrderClose');
      assert(await dialog.evaluate(node=>node.scrollWidth<=node.clientWidth+1));
      const dialogHeight=await dialog.evaluate(node=>({scrollHeight:node.scrollHeight,clientHeight:node.clientHeight}));
      assert(dialogHeight.scrollHeight>dialogHeight.clientHeight,`${language} dialog did not require vertical scrolling`);
      console.log(`${language} short dialog: scrollHeight ${dialogHeight.scrollHeight}px > clientHeight ${dialogHeight.clientHeight}px`);
      assert.match(await el('physicalOrderIntro').innerText(),language==='en'?/not available yet/:/尚未開放/);
      for(let i=0;i<5;i++) await page.keyboard.press(tabKey);
      await focused('physicalOrderClose');
      const visibleFocus = () => page.evaluate(() => {
        const focus=document.activeElement.getBoundingClientRect(), box=$('physicalOrderDialog').getBoundingClientRect();
        return focus.top>=box.top && focus.bottom<=box.bottom;
      });
      assert(await visibleFocus(),'Wrapped focus is outside the visible dialog');
      await page.keyboard.press('Shift+'+tabKey);
      await focused('physicalOrderDone');
      assert(await visibleFocus(),'Reverse wrapped focus is outside the visible dialog');
      await page.keyboard.press('Escape');
      await focused('physicalOrderOpen');
      assert.deepEqual(await snapshot(),before);
    }
    await page.setViewportSize({width:1280,height:900});
    await page.reload();
    page.setDefaultTimeout(3500);
    for(const chinese of [false,true]){
      if(chinese)await click('language');
      await tab('face');
      await page.locator('#shapeDetails summary').press('Enter');
      await el('moveCharacters').press('Enter');
      await el('guide').waitFor();
      await page.setViewportSize({width:375,height:667});
      await el('panelClose').waitFor();
      assert(await page.evaluate(()=>$('localTransforms').open&&document.activeElement.matches('#guide path')));
      await page.keyboard.press('Escape');
      await el('editor').waitFor({state:'hidden'});
      await tab('face');
      assert(await page.evaluate(()=>$('shapeDetails').open));
      await page.locator('#shapeDetails summary').press('Enter');
      await page.keyboard.press('Escape');
      for(const [width,height] of [[320,320],[320,568],[375,667],[568,320],[844,390],[800,501],[800,600],[959,720],[1024,480]]){
        await page.setViewportSize({width,height});
        const phone=width<800||height<=500&&width<960;
        await el('editor').waitFor({state:phone?'hidden':'visible'});
        await el('text').fill('王王');
        await el('text').press('Enter');
        await click('matchCancel');
        await el('status').waitFor();
        assert(await page.evaluate(phone=>{
          const status=$('status').getBoundingClientRect(),art=$('art').getBoundingClientRect();
          const editorFirst=$('editor').compareDocumentPosition($('tabs')) & Node.DOCUMENT_POSITION_FOLLOWING;
          const field=$("text").getBoundingClientRect(), entry=document.querySelector(".entry").getBoundingClientRect();
          return field.top>=entry.top && field.bottom<=entry.bottom && Boolean(editorFirst)===phone && status.height>0 &&
            (status.bottom<=art.top || status.top>=art.bottom || status.right<=art.left || status.left>=art.right);
        },phone),JSON.stringify({width,height,chinese}));
        await tab('style');
        const bold=page.locator('[data-preset="sealie-bold"]');
        await bold.press('Enter');
        assert(await bold.evaluate(b=>document.activeElement===b && b.getAttribute('aria-pressed')==='true'));
        assert.equal(await el('global-weight').inputValue(),'0.36');
        await el('global-weight').press('ArrowRight');
        assert.equal(await el('global-weight').inputValue(),'0.37');
        await focused('global-weight');
        assert.equal(await page.locator('#stylePresets [aria-pressed=true]').count(),0);
        assert(await page.evaluate(()=>{
          const cards=[...$('stylePresets').children];
          return cards.length===3 && cards.every(c=>c.offsetTop===cards[0].offsetTop && c.scrollWidth<=c.clientWidth)
            && $('editor').scrollWidth<=$('editor').clientWidth;
        }),JSON.stringify({width,height,chinese}));
        await click('undo');
        await click('undo');
        await el('moveCharacters').press('Enter');
        await el('guide').waitFor();
        await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
        assert(await page.evaluate(()=>{
          const panel=$('editor').getBoundingClientRect(),summary=$('localTransforms').querySelector('summary').getBoundingClientRect();
          return summary.top>=panel.top && summary.bottom<=panel.bottom &&
            document.activeElement.matches('#guide path[aria-pressed=true]');
        }),JSON.stringify({width,height,chinese}));
        await page.keyboard.press('ArrowRight');
        assert(await page.evaluate(()=>document.activeElement.matches('#guide path')));
        await reachable(el('pos-dy'));
        await reachable(el('positionReset'));
        if(phone){
          assert.equal(await el('panelClose').innerText(),chinese?'關閉':'Close');
          await page.keyboard.press('Escape');
          assert(await el('editor').isHidden());
          await page.locator('[data-tab=finish]').press('Enter');
          await page.keyboard.press(tabKey);
          await focused('saveQuick');
          await el('finishReset').press(tabKey);
          assert.equal(await page.evaluate(()=>document.activeElement.dataset.tab),'face');
          await page.keyboard.press('Escape');
        }else await click('moveCharacters');
        await click('undo');
      }
      await page.setViewportSize({width:1280,height:900});
      if(chinese)await click('language');
    }
    assert.deepEqual(remote,[]);
    assert.deepEqual(errors,[]);
    console.log(`Physical order, editor, Save/Export and responsive regressions passed (${browserName}).`);
  } finally {
    await browser.close();
  }
}

main().catch(error=>{console.error(error);process.exitCode=1});
