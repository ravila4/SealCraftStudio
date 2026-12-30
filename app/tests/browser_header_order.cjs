'use strict';
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');

(async()=>{
 const origin='http://127.0.0.1:'+Number(process.argv[2]);
 const browser=await chromium.launch({executablePath:process.env.SEALCRAFT_CHROMIUM});
 const failures=[];
 async function check(label,run){
  const ctx=await browser.newContext();
  await ctx.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
  ctx.setDefaultTimeout(4000);
  try{await run(ctx);console.log('Passed',label)}
  catch(e){console.error(label,e.message.split('\n').slice(0,4).join(' '));failures.push(label+': '+e.message.split('\n')[0]);}
  finally{await ctx.close()}
 }
 async function tab(ctx){
  const p=await ctx.newPage();
  await p.goto(origin);
  return p;
 }
 async function auth(p,action,data,hold=false){
  return p.evaluate(async({action,data,hold})=>{
   const headers={};
   if(hold)headers['X-Hold']='yes';
   if(data)headers['X-CSRFToken']=(await (await fetch('/auth/session')).json()).csrf;
   const r=await fetch('/auth/'+action,{headers,method:data?'POST':'GET',body:data?new URLSearchParams(data):undefined});
   if(!r.ok)throw Error(action.split('?')[0]+' '+r.status);
   return r.headers.get('content-type').includes('application/json')?r.json():null;
  },{action,data,hold});
 }
 const code='385721';
 const first='old@example.test',second='next@example.test';
 async function email(p,address,hold=false){
  const {challenge}=await auth(p,'email',{email:address});
  return auth(p,'verify',{email:address,challenge,code},hold);
 }
 const identity=async p=>(await auth(p,'session')).email;
 async function pause(ctx,page){
  const debug=await ctx.newCDPSession(page);
  await debug.send('Debugger.enable');
  const paused=new Promise(resolve=>debug.once('Debugger.paused',resolve));
  debug.send('Runtime.evaluate',{expression:'debugger'}).catch(()=>{});
  await paused;
  return debug;
 }
 async function afterLogout(ctx,method,notifications){
  await ctx.addInitScript(quiet=>{
   Object.defineProperty(navigator,'locks',{value:undefined});
   if(quiet)Object.defineProperty(window,'BroadcastChannel',{value:undefined});
  },notifications==='quiet');
  const a=await tab(ctx);
  await a.click('#accountOpen');
  await a.fill('#accountEmail',first);
  await a.press('#accountEmail','Enter');
  await a.fill('#accountCode',code);
  await a.press('#accountCode','Enter');
  await a.locator('#accountOpen.account-avatar').waitFor();
  const b=await tab(ctx);
  await b.locator('#accountOpen.account-avatar').waitFor();
  const cookies=async role=>(await ctx.cookies(origin)).filter(c=>c.name.includes('-'+role+'-')).map(c=>c.value);
  const binding=await cookies('browser');
  assert.equal(binding.length,1);
  await a.click('#accountOpen');
  await a.route(origin+'/auth/session',r=>r.continue({headers:{...r.request().headers(),'X-Hold':'yes'}}),{times:1});
  await a.click('#signOut');
  await auth(b,'wait');
  const start=Date.now();
  const debug=await pause(ctx,a);
  let callback,expectedPending,recoveryRequest;
  try{
   await b.reload();
   await b.locator('#accountOpen').waitFor({timeout:21000});
   assert.equal(await b.evaluate(()=>!!window.BroadcastChannel),notifications==='notify');
   assert((await cookies('browser'))[0]===binding[0],'Browser binding changed after logout');
   await b.click('#accountOpen');
   if(method==='email'){
    await b.fill('#accountEmail',second);
    await b.press('#accountEmail','Enter');
    await b.locator('#accountCode').waitFor();
   }else{
    await b.route(origin+'/auth/google',async route=>{
     const response=await route.fetch(),result=await response.json();
     callback='google/callback?'+new URLSearchParams({state:new URL(result.url).searchParams.get('state'),code:'stub'});
     await route.fulfill({response,json:{...result,url:'about:blank'}});
    });
    await b.click('#googleLogin');
    await b.waitForFunction(()=>document.querySelector('#accountLocal').textContent.includes('cancel'));
    assert(callback);
   }
   console.log('Pending after',Date.now()-start,'ms');
   await b.waitForTimeout(Math.max(0,18500-(Date.now()-start)));
   const before=await cookies('pending');
   assert.equal(before.length,1);
   expectedPending=before;
   await auth(b,'release');
   const end=Date.now()+3000;
   while(!(await cookies('pending')).some(v=>!before.includes(v))){
    assert(Date.now()<end,'Late headers did not reach the paused tab');
    await b.waitForTimeout(25);
   }
   assert((await cookies('pending')).includes(before[0]),'Late response displaced the challenge cookie');
   console.log('Late headers applied at',Date.now()-start,'ms, newer cookie preserved');
   // Confirmed logout closes the dialog before the expired lease is recovered.
   recoveryRequest=a.waitForRequest(origin+'/auth/session');
  }finally{await debug.send('Debugger.resume')}
  await a.locator('#accountDialog').waitFor({state:'hidden'});
  const refreshed=await (await recoveryRequest).response();
  assert.equal(refreshed.status(),200);
  assert.equal((await refreshed.json()).sealSession,null);
  assert.deepEqual(await cookies('pending'),expectedPending,'Refresh should retain only the challenge cookie');
  if(callback)await auth(b,callback);
  else{
   await b.fill('#accountCode',code);
   const result=b.waitForResponse(r=>r.url()===origin+'/auth/verify');
   await b.press('#accountCode','Enter');
   assert.equal((await result).status(),200);
  }
  await b.locator('#accountOpen.account-avatar').waitFor();
  const owner=callback?'google@example.test':second;
  assert.equal(await identity(b),owner);
  assert.equal(await identity(a),owner);
  await auth(b,'logout',{});
  assert.equal(await identity(a),null);
  assert.equal((await cookies('pending')).length,1);
 }
 async function recovery(ctx,abandon){
  await ctx.addInitScript(()=>Object.defineProperty(navigator,'locks',{value:undefined}));
  const a=await ctx.newPage();
  // A suspended page can miss the other tab's account notification.
  await a.addInitScript(()=>Object.defineProperty(window,'BroadcastChannel',{value:undefined}));
  await a.route(origin+'/auth/session',r=>r.continue({headers:{...r.request().headers(),'X-Hold':'yes'}}),{times:1});
  await a.goto(origin);
  await auth(a,'wait');
  const start=Date.now();
  const debug=abandon?null:await pause(ctx,a);
  if(abandon)await a.close();
  const b=await tab(ctx);
  const owner=abandon?'abandoned@example.test':'paused@example.test';
  const counts=async()=>{
   const cookies=await ctx.cookies(origin);
   return ['browser','pending','auth'].map(role=>cookies.filter(c=>c.name.includes('-'+role+'-')).length);
  };
  try{
   await b.locator('#accountOpen').waitFor({timeout:21000});
   await b.click('#accountOpen');
   await b.fill('#accountEmail',owner);
   await b.press('#accountEmail','Enter');
   await b.fill('#accountCode',code);
   await b.press('#accountCode','Enter');
   await b.locator('#accountOpen.account-avatar').waitFor();
   assert.equal(await identity(b),owner);
   console.log('Signed in after',Date.now()-start,'ms');
   assert.deepEqual(await counts(),[1,0,1],'Sign-in should retire the spent pending cookie');
   if(!abandon)await b.waitForTimeout(Math.max(0,18000-(Date.now()-start)));
  }finally{
   await auth(b,'release');
   if(!abandon){
    // Chromium applies the held Set-Cookie headers before JavaScript resumes.
    const end=Date.now()+3000;
    try{
     while((await counts())[0]<2&&Date.now()<end)await b.waitForTimeout(25);
     assert.deepEqual(await counts(),[2,1,1],'Expected the signed-in tab and the late anonymous pair before resume');
    }finally{await debug.send('Debugger.resume')}
    await a.locator('#accountOpen').waitFor();
   }
  }
  assert.equal(await identity(b),owner,'Late bootstrap displaced signed-in identity');
  if(!abandon){
   assert.equal(await identity(a),owner);
   await a.locator('#accountOpen.account-avatar').waitFor();
   assert.deepEqual(await counts(),[1,0,1],'Recovery should discard the late anonymous pair');
  }
  await b.click('#accountOpen');
  await b.click('#signOut');
  await b.locator('#accountDialog').waitFor({state:'hidden'});
  assert.equal(await identity(b),null);
  if(!abandon)assert.equal(await identity(a),null);
 }
 try{
  if(process.argv[3].startsWith('postlogout-')){
   const [,method,notifications]=process.argv[3].split('-');
   await check(process.argv[3],ctx=>afterLogout(ctx,method,notifications));
   if(failures.length)throw Error(failures.join('\n'));
   return;
  }
  if(process.argv[3]==='recovery'){
   await check('paused bootstrap',ctx=>recovery(ctx,false));
   await check('closed bootstrap',ctx=>recovery(ctx,true));
   if(failures.length)throw Error(failures.join('\n'));
   return;
  }
  for(const method of ['email','google','logout']){
   await check('held '+method,async ctx=>{
    const a=await tab(ctx);
    await a.locator('#accountOpen').waitFor();
    const b=await tab(ctx);
    await b.locator('#accountOpen').waitFor();
    let pending;
    if(method==='email')pending=email(a,first,true);
    if(method==='google'){
     const {url}=await auth(a,'google',{});
     const state=new URL(url).searchParams.get('state');
     pending=auth(a,'google/callback?'+new URLSearchParams({state,code:'stub'}),null,true);
    }
    if(method==='logout'){
     await email(a,first);
     pending=auth(a,'logout',{},true);
    }
    pending.catch(()=>{});
    try{
     await auth(b,'wait');
     await email(b,second);
     assert.equal(await identity(b),second);
     if(method==='google'){
      await auth(b,'logout',{});
      assert.equal(await identity(b),null);
     }
    }finally{await auth(b,'release');await pending}
    const expected=method==='google'?null:second;
    assert.equal(await identity(a),expected);
    assert.equal(await identity(b),expected);
    if(expected)await auth(b,'logout',{});
    assert.equal(await identity(a),null);
   });
  }
  await check('open tab signs in after a held login',async ctx=>{
   const a=await tab(ctx);
   await a.locator('#accountOpen').waitFor();
   const b=await tab(ctx);
   await b.click('#accountOpen');
   const pending=email(a,'earlier@example.test',true);
   try{
    await auth(b,'wait');
    await b.fill('#accountEmail','later@example.test');
    await b.press('#accountEmail','Enter');
    await b.fill('#accountCode',code);
    await b.press('#accountCode','Enter');
    await b.locator('#accountDialog').waitFor({state:'hidden'});
   }finally{await auth(b,'release');await pending}
   await b.click('#accountOpen');
   assert.equal(await b.locator('#accountAddress').innerText(),'later@example.test');
   assert.equal(await identity(a),'later@example.test');
   await b.click('#signOut');
   await b.locator('#accountDialog').waitFor({state:'hidden'});
   assert.equal(await identity(a),null);
  });
  await check('simultaneous bootstrap',async ctx=>{
   let count=0;
   await ctx.route(origin+'/auth/session',async r=>{
    if(!count++)return r.continue({headers:{...r.request().headers(),'X-Hold':'yes'}});
    return r.continue();
   });
   const a=await tab(ctx);
   await auth(a,'wait');
   const b=await tab(ctx);
   await auth(a,'release');
   for(const p of [a,b]){
    await p.click('#accountOpen');
    await p.fill('#accountEmail','tabs@example.test');
    await p.press('#accountEmail','Enter');
    await p.locator('#accountCode').waitFor();
   }
  });
  await check('initial failure recovers',async ctx=>{
   await ctx.route(origin+'/auth/session',r=>r.abort(),{times:2});
   const p=await tab(ctx);
   await p.click('#accountOpen');
   await p.getByRole('button',{name:'Retry sign-in'}).click();
   await p.locator('#accountEmail').waitFor();
  });
  await check('code tied to shown address',async ctx=>{
   const a=await tab(ctx);
   await a.click('#accountOpen');
   await a.fill('#accountEmail','shown@example.test');
   await a.press('#accountEmail','Enter');
   await a.locator('#accountCode').waitFor();
   const b=await tab(ctx);
   await auth(b,'email',{email:'different@example.test'});
   await a.fill('#accountCode',code);
   const done=a.waitForResponse(r=>r.url()===origin+'/auth/verify');
   await a.press('#accountCode','Enter');
   assert.equal((await done).status(),410);
   assert.equal(await identity(a),null);
  });
  for(const [action,winner] of [['email','email'],['google','email'],['email','google'],['google','google']]){
   await check('held stale '+action+' 403 cannot replace newer '+winner,async ctx=>{
    const a=await tab(ctx);
    await a.click('#accountOpen');
    const b=await tab(ctx);
    await b.click('#accountOpen');
    let submissions=0;
    await a.route(origin+'/auth/'+action,async route=>{
     if(++submissions>1){
      if(action==='email')return route.continue();
      const response=await route.fetch();
      return route.fulfill({response,json:{...await response.json(),url:'about:blank'}});
     }
     // Retire the form's CSRF session immediately before the POST arrives.
     await auth(b,'logout',{});
     return route.continue({headers:{...route.request().headers(),'X-Hold':'yes'}});
    });
    const stale=a.waitForResponse(r=>r.url()===origin+'/auth/'+action);
    if(action==='email'){
     await a.fill('#accountEmail','stale@example.test');
     await a.press('#accountEmail','Enter');
    }else await a.click('#googleLogin');
    await auth(b,'wait');
    let callback;
    try{
     await b.reload();
     await b.click('#accountOpen');
     if(winner==='google'){
      const {url}=await auth(b,'google',{});
      callback='google/callback?'+new URLSearchParams({state:new URL(url).searchParams.get('state'),code:'stub'});
     }else{
      await b.fill('#accountEmail',action+'-winner@example.test');
      await b.press('#accountEmail','Enter');
      await b.locator('#accountCode').waitFor();
     }
    }finally{await auth(b,'release')}
    assert.equal((await stale).status(),403);
    await a.waitForFunction(()=>!document.querySelector('#accountEmail').disabled || document.querySelector('#accountLocal').textContent.includes('cancel'));
    if(callback){
     await auth(b,callback);
     assert.equal(await identity(b),'google@example.test');
    }else{
     await b.fill('#accountCode',code);
     const result=b.waitForResponse(r=>r.url()===origin+'/auth/verify');
     await b.press('#accountCode','Enter');
     assert.equal((await result).status(),200);
     assert.equal(await identity(b),action+'-winner@example.test');
    }
    assert.equal(submissions,1);
   });
  }
  await check('same-address stale form preserves newer attempts',async ctx=>{
   const a=await tab(ctx);
   await a.locator('#accountOpen').waitFor();
   const b=await tab(ctx);
   for(const p of [a,b]){
    await p.click('#accountOpen');
    await p.fill('#accountEmail','repeat@example.test');
    await p.press('#accountEmail','Enter');
    await p.locator('#accountCode').waitFor();
   }
   async function enter(p,value){
    await p.fill('#accountCode',value);
    const response=p.waitForResponse(r=>r.url()===origin+'/auth/verify');
    await p.press('#accountCode','Enter');
    return response;
   }
   assert.equal((await enter(a,'000000')).status(),410);
   assert.equal((await (await enter(b,'000000')).json()).remaining,2);
   assert.equal((await enter(b,code)).status(),200);
   assert.equal(await identity(a),'repeat@example.test');
  });
  await check('no Web Locks concurrent first visit',async ctx=>{
   await ctx.addInitScript(()=>Object.defineProperty(navigator,'locks',{value:undefined}));
   let loads=0;
   await ctx.route(origin+'/auth/session',r=>++loads===1
    ?r.continue({headers:{...r.request().headers(),'X-Hold':'yes'}}):r.continue());
   const a=await tab(ctx);
   await auth(a,'wait');
   const b=await tab(ctx);
   async function signIn(){
    await b.click('#accountOpen');
    await b.fill('#accountEmail','fallback@example.test');
    await b.press('#accountEmail','Enter');
    await b.fill('#accountCode',code);
    await b.press('#accountCode','Enter');
    await b.locator('#accountOpen.account-avatar').waitFor();
   }
   assert.equal(await b.evaluate(()=>navigator.locks),undefined);
   // If requests run independently, let the second tab sign in first.
   const independent=await b.locator('#accountOpen').waitFor({timeout:600}).then(()=>true,()=>false);
   try{if(independent)await signIn()}finally{await auth(a,'release')}
   if(!independent)await signIn();
   await a.locator('#accountOpen').waitFor();
   assert.equal(await identity(b),'fallback@example.test');
   await a.locator('#accountOpen.account-avatar').waitFor();
   await b.click('#accountOpen');
   await b.click('#signOut');
   await a.locator('#accountOpen.account-avatar').waitFor({state:'hidden'});
   assert.equal(await identity(a),null);
  });
  await check('attempt count',async ctx=>{
   const a=await tab(ctx);
   await a.click('#accountOpen');
   await a.fill('#accountEmail','limits@example.test');
   await a.press('#accountEmail','Enter');
   for(const n of [2,1,0]){
    await a.fill('#accountCode','000000');
    await a.press('#accountCode','Enter');
    await a.waitForFunction(left=>document.querySelector('#codeHelp').textContent.includes(String(left)),n);
   }
  });
  await check('delayed Google completion after cancellation uncertainty',async ctx=>{
   let callback;
   await ctx.route(origin+'/auth/google',async r=>{
    const response=await r.fetch(),result=await response.json();
    callback='google/callback?'+new URLSearchParams({state:new URL(result.url).searchParams.get('state'),code:'stub'});
    await r.fulfill({response,json:{...result,url:'about:blank'}});
   });
   await ctx.route(origin+'/auth/google/cancel',r=>r.abort(),{times:1});
   const p=await tab(ctx);
   await p.click('#accountOpen');
   await p.click('#googleLogin');
   await p.waitForFunction(()=>document.querySelector('#accountLocal').textContent.includes('cancel'));
   await p.click('#accountClose');
   await p.getByText('Retry cancellation',{exact:true}).waitFor();
   await auth(p,callback);
   await p.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
   await p.waitForFunction(()=>document.querySelector('#accountOpen').classList.contains('account-avatar'));
   if(!await p.locator('#accountDialog').isVisible())await p.click('#accountOpen');
   assert(await p.locator('#signOut').isEnabled());
   assert(!await p.locator('#accountStatus').innerText().then(t=>t.includes('confirm cancellation')));
   await p.click('#signOut');
   await p.locator('#accountDialog').waitFor({state:'hidden'});
   assert.equal(await identity(p),null);
  });
 }finally{await browser.close()}
 if(failures.length)throw Error(failures.join('\n'));
})().catch(e=>{console.error(e);process.exitCode=1});
