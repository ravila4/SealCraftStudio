'use strict';
// Run by test_signin_browser using a test-only mail adapter.
const playwright = require('playwright-core');
const assert = require('node:assert/strict');

(async () => {
  const [port, mode] = process.argv.slice(2);
  assert(Number(port)>0 && ['email','disabled'].includes(mode));
  const origin = 'http://127.0.0.1:'+Number(port);
  const engine=process.env.SEALCRAFT_BROWSER||'firefox';
  const executablePath=process.env.SEALCRAFT_BROWSER_EXECUTABLE||(engine==='firefox'?process.env.SEALCRAFT_FIREFOX:undefined);
  const browser=await playwright[engine].launch({executablePath});
  const errors=[];
  try {
    const context = await browser.newContext({viewport:{width:1240,height:900}});
    await context.route('**/*', route=>{
      if(new URL(route.request().url()).origin===origin)return route.continue();
      errors.push('Unexpected external request');
      return route.abort();
    });
    const page=await context.newPage();
    page.setDefaultTimeout(6000);
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(origin);
    const el=id=>page.locator('#'+id);
    await el('accountOpen').waitFor();
    const click=id=>el(id).click();
    const focused=id=>page.waitForFunction(id=>document.activeElement.id===id,id);
    const state=()=>page.evaluate(()=>[JSON.stringify(s),$('text').value,history.length,$('dirtyMark').hidden]);
    const fit=()=>page.evaluate(()=>[document.documentElement,...document.querySelectorAll('header,dialog[open]')].every(e=>e.scrollWidth<=e.clientWidth+1));
    const account=el('accountOpen');
    const avatarColor=button=>button.locator('span').evaluate(b=>getComputedStyle(b).backgroundColor);
    // Option-Tab includes buttons in macOS WebKit's keyboard navigation.
    const tab=back=>page.keyboard.press((engine==='webkit'&&process.platform==='darwin'?'Alt+':'')+(back?'Shift+Tab':'Tab'));
    async function checkAvatarFocus(keyboard){
      await focused('accountOpen');
      const style=await account.evaluate(b=>{
        const bar=getComputedStyle(b,'::after');
        return {
          outline:getComputedStyle(b).outlineStyle,
          bar:bar.content!=='none'&&parseFloat(bar.width)>=32&&parseFloat(bar.borderBottomWidth)>=4,
          color:bar.borderBottomColor,
          paper:getComputedStyle(b.closest('header')).backgroundColor
        };
      });
      assert.equal(style.outline,'none');
      assert.equal(style.bar,keyboard,'Unexpected avatar focus cue');
      if(keyboard){
        assert.notEqual(style.color,'rgba(0, 0, 0, 0)');
        assert.notEqual(style.color,style.paper);
      }
    }
    assert.equal(await account.innerText(),'Sign in');
    assert.equal(await account.getAttribute('aria-label'),null);
    await click('examplesOpen');
    await page.locator('[data-sample="李白"]').click();
    await page.waitForFunction(()=>s.positions[0].char==='李');
    await el('text').fill('李白印');
    const draft=await state();
    assert(draft[2]>0&&!draft[3]);
    await el('accountOpen').press('Enter');
    assert(await el('googleLogin').isHidden());
    if(mode==='disabled'){
      await focused('accountClose');
      assert(await el('emailForm').isHidden());
      assert.match(await el('accountStatus').innerText(),/unavailable/i);
      await page.keyboard.press('Escape');
      await focused('accountOpen');
      await page.setViewportSize({width:320,height:720});
      await click('navTrigger');
      await click('language');
      await click('accountOpen');
      assert.match(await el('accountStatus').innerText(),/目前無法登入/);
      assert(await fit());
      await page.keyboard.press('Escape');
      assert.deepEqual(await state(),draft);
      assert.deepEqual(errors,[]);
      return;
    }
    await focused('accountEmail');
    assert.equal(await el('accountEmail').evaluate(b=>getComputedStyle(b).outlineStyle),'solid');
    await page.keyboard.press('Escape');
    await focused('accountOpen');
    await click('accountOpen');
    await el('accountEmail').fill('demo@example.test');
    await el('accountEmail').press('Enter');
    await focused('accountCode');
    const code='384159';
    assert(!(await el('accountDialog').textContent()).includes(code));
    await el('accountCode').fill('000000');
    await click('verifyCode');
    await page.waitForFunction(()=>$('accountStatus').textContent.includes('code'));
    await el('accountCode').fill(code);
    await el('accountCode').press('Enter');
    await el('accountDialog').waitFor({state:'hidden'});
    assert.deepEqual(await state(),draft);
    await focused('accountOpen');
    assert.equal(await account.innerText(),'D');
    const desktopColor=await avatarColor(account);
    assert.notEqual(desktopColor,await el('exportOpen').evaluate(b=>getComputedStyle(b).backgroundColor));
    assert.equal(await page.getByRole('button',{name:'Account',exact:true}).count(),1);
    assert.equal(await account.getAttribute('aria-haspopup'),'dialog');
    assert.equal(await account.getAttribute('title'),'Account');
    await checkAvatarFocus(true);
    await account.click();
    await click('accountClose');
    await checkAvatarFocus(false);
    await account.press('Enter');
    await focused('signOut');
    await click('accountClose');
    await checkAvatarFocus(false);
    await account.click();
    await tab(true);
    await focused('accountClose');
    await click('accountClose');
    await checkAvatarFocus(false);
    await tab(true);
    await focused('exportOpen');
    await tab(false);
    await checkAvatarFocus(true);
    await account.click();
    await tab(true);
    await focused('accountClose');
    await page.keyboard.press('Enter');
    await checkAvatarFocus(true);
    await account.click();
    await page.keyboard.press('Escape');
    await checkAvatarFocus(true);
    await page.keyboard.press('Space');
    await focused('signOut');
    await page.keyboard.press('Escape');
    await checkAvatarFocus(true);
    for(const width of [1240,800,799,375,320]){
      await page.setViewportSize({width,height:720});
      assert(await fit(),'Header overflow at '+width);
      if(width<960){
        await account.waitFor({state:'hidden'});
        assert(await el('saveQuick').isVisible());
        await click('navTrigger');
        const row=await account.evaluate(b=>b.getBoundingClientRect().toJSON());
        assert(row.width>row.height && row.height>=44);
        await page.keyboard.press('Escape');
      }else{
        const {width:w,height:h}=await account.boundingBox();
        assert(w>=44&&w===h);
        assert.equal(await account.evaluate(b=>getComputedStyle(b).borderRadius),'50%');
      }
    }
    await click('navTrigger');
    await click('language');
    await click('navTrigger');
    assert.equal(await account.innerText(),'D');
    assert.equal(await avatarColor(account),desktopColor);
    assert.equal(await page.getByRole('button',{name:'帳戶',exact:true}).count(),1);
    await account.press('Enter');
    await focused('signOut');
    assert.equal(await el('accountAddress').innerText(),'demo@example.test');
    assert(await fit());
    await click('accountClose');
    await focused('navTrigger');
    await el('navTrigger').press('Enter');
    await account.press('Enter');
    await focused('signOut');
    const other=await context.newPage();
    await other.goto(origin);
    await other.locator('#accountOpen').click();
    await other.locator('#signOut').waitFor();
    await page.bringToFront();
    await other.locator('#signOut').evaluate(b=>b.click());
    await other.locator('#accountDialog').waitFor({state:'hidden'});
    await el('accountDialog').waitFor({state:'hidden'});
    assert.equal(await account.innerText(),'登入');
    assert.equal(await account.getAttribute('aria-label'),null);
    assert.equal(await account.getAttribute('title'),null);
    assert.notEqual(await account.evaluate(b=>getComputedStyle(b).borderRadius),'50%');
    assert.deepEqual(await state(),draft);
    await click('undo');
    assert.equal(await page.evaluate(()=>S.inscriptionText(s)),'王安');
    assert.deepEqual(errors,[]);
    const probe=await context.newPage();
    probe.setDefaultTimeout(5000);
    probe.on('pageerror',e=>errors.push(e.message));
    let identity;
    const colors=new Set();
    await probe.route(origin+'/auth/session',route=>route.fulfill({
      json:{email:identity,csrf:'test-only',providers:{email:false,google:false}}
    }));
    for(const [email,expected] of [
      ['ricardo.avila+private.tag@example.test','RA'],
      ['marie_claire-durand@example.test','MD'],
      ['王安@example.test','王'],
      ['e\u0301loise.chen@example.test','ÉC'],
      ['1234+alias@example.test',''],
      ['...@example.test',''],
    ]){
      identity=email;
      await probe.goto(origin);
      const badge=probe.getByRole('button',{name:'Account',exact:true});
      await badge.waitFor();
      assert.equal(await badge.textContent(),expected);
      colors.add(await avatarColor(badge));
      assert(!((await badge.getAttribute('title'))||'').includes('@'));
      if(!expected){
        assert(await badge.locator('span').evaluate(b=>getComputedStyle(b,'::before').content!=='none'));
        await badge.click();
        await probe.keyboard.press('Escape');
        await probe.waitForFunction(()=>document.activeElement.id==='accountOpen');
        assert.equal(await badge.evaluate(b=>getComputedStyle(b,'::after').borderBottomWidth),'4px');
        await probe.keyboard.press('ArrowRight');
        assert(await badge.evaluate(b=>document.activeElement===b&&getComputedStyle(b,'::after').borderBottomWidth==='4px'));
      }
    }
    assert(colors.size>1,'Accounts should have a variety of avatar colors');
    const beforeReload=await avatarColor(probe.locator('#accountOpen'));
    await probe.reload();
    assert.equal(await avatarColor(probe.locator('#accountOpen')),beforeReload);
    assert.deepEqual(errors,[]);
    console.log('Passed email, sign-out, draft/Undo, keyboard, EN and narrow Traditional Chinese');
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
