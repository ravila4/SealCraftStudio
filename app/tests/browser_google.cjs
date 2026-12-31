'use strict';
// Launched by test_google_browser with stubbed token and key responses.
const {firefox}=require('playwright-core');
const assert=require('node:assert/strict');

(async()=>{
 const combined=process.argv[3].startsWith('combined');
 const scenario=process.argv[3]==='combined-retry'?'cancel-failure':process.argv[3];
 const origin='http://127.0.0.1:'+Number(process.argv[2]);
 const provider='http://localhost:'+Number(process.argv[2]);
 const browser=await firefox.launch({executablePath:process.env.SEALCRAFT_FIREFOX});
 const errors=[];
 try{
  const context=await browser.newContext({viewport:{width:360,height:740}});
  let approval,failPoll=false,consentVisits=0;
  const attempts=[];
  let release,intercepted;
  const gate=new Promise(resolve=>release=resolve);
  const paused=new Promise(resolve=>intercepted=resolve);
  await context.route('**/*',async route=>{
   const url=new URL(route.request().url());
   if(url.origin===provider&&url.pathname==='/consent'){
    consentVisits++;
    return route.fulfill({contentType:'text/html',headers:{'Cross-Origin-Opener-Policy':'same-origin'},
      body:'<a id="continue" href="'+approval+'">Test consent</a>'});
   }
   if(url.origin!==origin){errors.push('Unexpected external request');return route.abort()}
   if(url.pathname==='/auth/google'){
    const response=await route.fetch(),result=await response.json();
    const destination=new URL(result.url);
    assert.equal(destination.origin,'https://accounts.google.com');
    const q=destination.searchParams;
    assert.equal(q.get('client_id'),'synthetic.apps.googleusercontent.com');
    assert.equal(q.get('redirect_uri'),origin+'/auth/google/callback');
    approval=q.get('redirect_uri')+'?'+new URLSearchParams({state:q.get('state'),code:'stub-'+q.get('nonce')});
    if(scenario==='during-start'){intercepted();await gate}
    return route.fulfill({response,json:{...result,url:provider+'/consent'}});
   }
   if(url.pathname==='/auth/google/cancel'){
    attempts.push(new URLSearchParams(route.request().postData()).get('attempt'));
    if(attempts.length===1){
     if(scenario==='cancel-failure')return route.abort();
     if(scenario==='during-start')return route.fulfill({status:503,body:'{}'});
     if(scenario==='completion-wins'){intercepted();await gate}
    }
   }
   if(failPoll&&url.pathname==='/auth/google/status'){
    failPoll=false;
    return route.fulfill({status:503,body:'{}'});
   }
   return route.continue();
  });
  const page=await context.newPage();
  page.setDefaultTimeout(7000);
  page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{
   const open=window.open;
   window.open=(...args)=>{
    if(window.blockLogin)return null;
    window.handle=open(...args);
    return window.handle;
   };
  });
  await page.goto(origin);
  const el=id=>page.locator('#'+id);
  const draft=()=>page.evaluate(()=>[JSON.stringify(s),$('text').value,history.length,$('dirtyMark').hidden]);
  await el('examplesOpen').click();
  await page.locator('[data-sample="李白"]').click();
  await page.waitForFunction(()=>s.positions[0].char==='李');
  await el('text').fill('李白印');
  const before=await draft();
  await el('accountOpen').press('Enter');
  assert.equal(await el('emailForm').isVisible(),combined);
  assert.match(await el('accountLocal').innerText(),/Signing in with Google/);
  if(combined){
   assert(await el('googleLogin').isVisible());
   assert(await el('accountOr').isVisible());
   assert(await el('accountEmail').evaluate(node=>node===document.activeElement));
  }
  if(scenario==='combined'){
   await el('accountEmail').fill('email@example.test');
   await el('accountEmail').press('Enter');
   await el('accountCode').waitFor();
   assert(await el('googleLogin').isHidden());
   await el('accountCode').fill('385721');
   await el('accountCode').press('Enter');
   await el('accountDialog').waitFor({state:'hidden'});
   await el('navTrigger').click();
   await el('accountOpen').click();
   assert.equal(await el('accountAddress').innerText(),'email@example.test');
   await el('signOut').click();
   await el('accountDialog').waitFor({state:'hidden'});
   assert.deepEqual(await draft(),before);
   await el('accountOpen').click();
  }
  await page.evaluate(()=>window.blockLogin=true);
  await el('googleLogin').press('Enter');
  assert.match(await el('accountStatus').innerText(),/pop-up/i);
  assert.doesNotMatch(await el('accountStatus').innerText(),/email/i);
  await page.evaluate(()=>window.blockLogin=false);
  async function start(){
   const opened=context.waitForEvent('page',{timeout:5000});
   await el('googleLogin').press('Enter');
   const popup=await opened;
   await popup.locator('#continue').waitFor({timeout:5000});
   await page.waitForFunction(()=>window.handle.closed);
   await page.waitForTimeout(1200);
   assert(await el('googleLogin').isDisabled());
   assert(!popup.isClosed());
   return popup;
  }
  if(scenario==='cancel-failure'||scenario==='during-start'){
   if(scenario==='during-start'){
    await el('googleLogin').click();
    await paused;
    await el('accountClose').click();
    release();
   }else{
    await start();
    await page.keyboard.press('Escape');
   }
   const retry=page.getByRole('button',{name:'Retry cancellation',exact:true});
   await retry.waitFor();
   assert(await el('accountDialog').isVisible());
   assert.match(await el('accountStatus').innerText(),/couldn.t confirm cancellation/i);
   assert(await el('googleLogin').evaluate(button=>button===document.activeElement));
   assert.equal(consentVisits,scenario==='during-start'?0:1);
   assert.equal((await (await context.request.get(origin+'/auth/google/status')).json()).pending,attempts[0]);
   if(scenario==='cancel-failure'){
    await page.keyboard.press('Escape');
    await el('accountDialog').waitFor({state:'hidden'});
    assert.equal(await el('accountOpen').innerText(),'Check sign-in');
    assert.equal(await el('accountOpen').getAttribute('aria-label'),null);
    assert.notEqual(await el('accountOpen').evaluate(b=>getComputedStyle(b).borderRadius),'50%');
    assert.match(await el('accountOpen').getAttribute('aria-description'),/cancellation/i);
    for(const width of [320,375]){
     await page.setViewportSize({width,height:740});
     assert(await page.locator('header').evaluate(h=>h.scrollWidth<=h.clientWidth+1),'Header overflow at '+width);
    }
    await el('accountOpen').click();
    if(combined){
     assert(await el('emailForm').isHidden());
     assert(await retry.evaluate(b=>document.activeElement===b));
    }
   }
   await retry.press('Enter');
   await el('accountDialog').waitFor({state:'hidden'});
   assert(attempts[0]&&attempts.length===2&&attempts[0]===attempts[1]);
   assert.equal((await context.request.get(approval)).status(),400);
   assert.equal(await el('accountOpen').innerText(),'Sign in');
   assert.deepEqual(await draft(),before);
   assert.deepEqual(errors,[]);
   return;
  }
  if(scenario==='completion-wins'){
   const popup=await start();
   await el('accountClose').click();
   await paused;
   const completed=context.waitForEvent('response',r=>r.url()===approval);
   await popup.locator('#continue').click();
   assert.equal((await completed).status(),200);
   await page.waitForFunction(async()=>!!(await (await fetch('/auth/session')).json()).email);
   release();
   await el('signOut').waitFor();
   assert.equal(await el('accountAddress').innerText(),'person@example.test');
   assert.match(await el('accountStatus').innerText(),/signed in/i);
   await el('signOut').click();
   await el('accountDialog').waitFor({state:'hidden'});
   assert.equal(await el('accountOpen').innerText(),'Sign in');
   assert.deepEqual(await draft(),before);
   assert.deepEqual(errors,[]);
   return;
  }
  const stale=await start();
  const cancelled=page.waitForResponse(r=>r.url()===origin+'/auth/google/cancel');
  await page.keyboard.press('Escape');
  assert.equal((await cancelled).status(),200);
  assert.equal((await context.request.get(approval)).status(),400);
  if(!stale.isClosed())await stale.close();
  await el('accountOpen').click();
  failPoll=true;
  const popup=await start();
  await popup.locator('#continue').click();
  await el('accountDialog').waitFor({state:'hidden'});
  assert.deepEqual(await draft(),before);
  assert(await el('saveQuick').isVisible());
  await el('navTrigger').click();
  assert.equal(await el('accountOpen').innerText(),'P');
  await page.getByRole('button',{name:'Account',exact:true}).press('Enter');
  assert.equal(await el('accountAddress').innerText(),'person@example.test');
  await el('signOut').click();
  await el('accountDialog').waitFor({state:'hidden'});
  assert.deepEqual(await draft(),before);
  await el('undo').click();
  assert.equal(await page.evaluate(()=>S.inscriptionText(s)),'王安');
  await el('navTrigger').click();
  await el('language').click();
  await el('accountOpen').click();
  assert.match(await el('accountLocal').innerText(),/使用 Google 登入後/);
  assert.equal(await el('emailForm').isVisible(),combined);
  assert(await el('accountDialog').evaluate(d=>d.scrollWidth<=d.clientWidth+1));
  const denied=await start();
  assert.match(await el('accountLocal').innerText(),/取消/);
  const refusal=new URL(approval);
  refusal.searchParams.delete('code');
  refusal.searchParams.set('error','access_denied');
  await denied.locator('#continue').evaluate((a,url)=>a.href=url,refusal.toString());
  await denied.locator('#continue').click();
  await page.waitForFunction(()=>$('accountStatus').textContent.includes('未完成'));
  assert.equal(await el('accountOpen').innerText(),'登入');
  assert(await el('googleLogin').isEnabled());
  assert.deepEqual(errors,[]);
  console.log('Passed blocked popup, severed opener, cancel, late return, poll recovery, draft, Undo, sign-out and narrow Chinese denial');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
