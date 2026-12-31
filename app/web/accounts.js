'use strict';
(() => {
 if(location.protocol==='file:')return;
 Object.assign(en,{
  signIn:'Sign in',retrySignIn:'Retry sign-in',account:'Account',accountTitle:'Sign in to SealCraft',signOut:'Sign out',
  accountEmail:'Email address',sendCode:'Send sign-in code',accountCode:'Sign-in code',
  verifyCode:'Sign in',startOver:'Request another code',
  codeHelp:'Valid for 5 minutes. Attempts left: {n}.',
  google:'Continue with Google',or:'or',
  accountFailure:'Couldn’t complete the request. Please try again.',
  invalidCode:'Check the code and try again.',expiredCode:'Request a new code to continue.',
  signInLimit:'Too many requests. Wait a minute before trying again.',
  popupBlocked:'Allow pop-ups for SealCraft and try again.',
  accountLocal:'Signing in with Google gives SealCraft your email address and Google account ID. SealCraft stores them to recognize your account.',
  googleCancel:'Close this dialog to cancel. You can close the Google window separately.',
  cancellingGoogle:'Cancelling Google sign-in…',retryCancel:'Retry cancellation',cancelPending:'Check sign-in',
  cancelFailed:'Couldn’t confirm cancellation. Close the Google window and retry cancellation here.',
  signedInFirst:'You signed in before cancellation finished. You can sign out below.',
  googleStopped:'Google sign-in didn’t finish.',
  waitingGoogle:'Continue in the Google window.',unavailable:'Sign-in is unavailable. You can still edit and save designs on this device.',
 });
 Object.assign(zh,{
  signIn:'登入',retrySignIn:'重試登入',account:'帳戶',accountTitle:'登入 SealCraft',signOut:'登出',
  accountEmail:'電子郵件地址',sendCode:'傳送登入驗證碼',accountCode:'登入驗證碼',
  verifyCode:'登入',startOver:'重新索取驗證碼',
  codeHelp:'驗證碼 5 分鐘內有效，剩餘 {n} 次機會。',
  google:'使用 Google 登入',or:'或',
  accountFailure:'無法完成要求，請再試一次。',invalidCode:'請確認驗證碼後再試一次。',expiredCode:'請重新索取驗證碼。',
  signInLimit:'要求次數過多，請稍候一分鐘再試。',popupBlocked:'請允許 SealCraft 開啟彈出式視窗後再試一次。',
  accountLocal:'使用 Google 登入後，SealCraft 會儲存你的電子郵件地址和 Google 帳戶識別碼，以便辨識你的帳戶。',
  googleCancel:'關閉此對話框即可取消，也可另外關閉 Google 視窗。',
  cancellingGoogle:'正在取消 Google 登入…',retryCancel:'重試取消登入',cancelPending:'登入待確認',
  cancelFailed:'無法確認是否已取消登入。請關閉 Google 視窗，再按「重試取消登入」。',
  signedInFirst:'取消前已完成登入。你可以在下方登出。',
  googleStopped:'未完成 Google 登入。',waitingGoogle:'請在 Google 視窗繼續操作。',unavailable:'目前無法登入。你仍可編輯設計並儲存到這台裝置。',
 });
 const dialog=$('accountDialog'),trigger=$('accountOpen');
 let changes;
 try{
  if(typeof BroadcastChannel==='function')changes=new BroadcastChannel('sealcraft-auth');
 }catch{} // Restricted contexts still refresh on visibility changes.
 let openGifts=location.hash==='#my-seals',promptForGift=openGifts;
 if(openGifts)window.history.replaceState(null,'',location.pathname+location.search);
 let session,serial=0,busy=false,popup=null,remaining=3,challenge;
 function status(key){
  $('accountStatus').hidden=!key;
  $('accountStatus').textContent=key?tr(key):'';
 }
 function initials(address){
  const handle=address.split(/[+@]/,1)[0].normalize('NFC');
  const letters=handle.split(/[._-]+/).map(part=>part.match(/\p{L}/u)?.[0]).filter(Boolean);
  const ends=letters.length>1?[letters[0],letters.at(-1)]:letters;
  return ends.map(letter=>Array.from(letter.toUpperCase())[0]).join('');
 }
 function avatarHue(address){
  // Keep the color stable across visits and leave the reds for editor actions.
  let hue=0;
  for(const char of address)hue=(hue*31+char.codePointAt(0))%256;
  return 40+hue;
 }
 function display(code=false){
  const signed=!!session.email;
  const {google,email}=session.providers||{};
  code=code&&!!email&&!signed;
  const retry=popup?.retry&&!signed;
  trigger.classList.toggle('account-avatar',signed);
  if(signed){
   const badge=document.createElement('span');
   badge.textContent=initials(session.email);
   badge.style.setProperty('--avatar-hue',avatarHue(session.email));
   trigger.replaceChildren(badge);
   trigger.title=tr('account');
   trigger.setAttribute('aria-label',tr('account'));
  }else{
   trigger.textContent=tr(retry?'cancelPending':'signIn');
   trigger.removeAttribute('title');
   trigger.removeAttribute('aria-label');
  }
  if(retry)trigger.setAttribute('aria-description',tr('cancelFailed'));
  else trigger.removeAttribute('aria-description');
  $('accountTitle').textContent=tr(signed?'account':'accountTitle');
  $('accountClose').setAttribute('aria-label',tr('close'));
  $('accountAddress').textContent=session.email||'';
  $('accountOptions').hidden=signed||code;
  $('codeForm').hidden=!code;
  $('codeHelp').textContent=tr('codeHelp').replace('{n}',remaining);
  $('signedIn').hidden=!signed;
  $('googleLogin').hidden=!google;
  $('googleLogin').textContent=tr(retry?'retryCancel':'google');
  $('accountOr').hidden=!google||!email||retry;
  $('accountOr').textContent=tr('or');
  $('accountLocal').hidden=!google||retry;
  $('accountLocal').textContent=tr('accountLocal');
  $('emailForm').hidden=!email||retry;
  if(retry)status('cancelFailed');
  else if(!signed&&!google&&!email)status('unavailable');
  if(!code){
   challenge=null;
   $('accountCode').value='';
   $('codeAddress').textContent='';
  }
 }
 // IndexedDB serializes read/write transactions across tabs. Store only a
 // deadline, so a closed tab can't block further sign-ins indefinitely.
 async function withSessionLease(load){
  const db=await new Promise((resolve,reject)=>{
   const open=indexedDB.open('sealcraft-session',1);
   open.onupgradeneeded=()=>open.result.createObjectStore('leases');
   open.onsuccess=()=>resolve(open.result);
   open.onerror=()=>reject(open.error);
  });
  let deadline;
  function claim(release=false){
   return new Promise((resolve,reject)=>{
    const tx=db.transaction('leases','readwrite');
    const store=tx.objectStore('leases'),read=store.get('bootstrap');
    read.onsuccess=()=>{
     if(release){
      if(read.result===deadline)store.delete('bootstrap');
      else deadline=0;
     }else if(!read.result||read.result<=Date.now()){
      deadline=Date.now()+15000;
      store.put(deadline,'bootstrap');
     }
    };
    tx.oncomplete=()=>resolve(deadline);
    tx.onabort=()=>reject(tx.error);
   });
  }
  try{
   // A suspended tab may miss a sign-in notification and outlive its
   // lease. Read the session again once before displaying stale state.
   for(let pass=0;pass<2;pass++){
    deadline=0;
    while(!await claim())await new Promise(resolve=>setTimeout(resolve,80));
    let result;
    try{result=await load()}
    catch(error){if(Date.now()<deadline)throw error}
    finally{await claim(true)}
    if(deadline>Date.now())return result;
   }
   throw new Error('Session changed during refresh');
  }finally{db.close()}
 }
 function loadSession(){
  const load=()=>request('session');
  return navigator.locks?.request?navigator.locks.request('sealcraft-session',load):withSessionLease(load);
 }
 function clearSignedInSession(){
  serial++;
  session={providers:session.providers};
  savedSeals.session(session);
  display();
  dialog.close();
 }
 async function request(action,data){
  const started=session?.sealSession;
  // Read the current CSRF token before starting a provider. Never replay
  // a rejected submission after another tab may have started a new one.
  if(action==='email'||action==='google'){
   const current=await loadSession();
   if(current.email||!current.csrf||!dialog.open||popup?.dismissed)throw new Error();
   session.csrf=current.csrf;
  }
  const options={cache:'no-store',signal:AbortSignal.timeout(12000)};
  if(data)Object.assign(options,{method:'POST',headers:{'X-CSRFToken':session.csrf},body:new URLSearchParams(data)});
  const r=await fetch('/auth/'+action,options);
  if(!r.ok){
   const details=await r.json().catch(()=>({}));
   throw Object.assign(new Error(),{status:r.status,remaining:details.remaining});
  }
  if(action==='logout'){
   // The shared credential can change while this tab displays an older account.
   const ended=r.headers.get('X-Seal-Session');
   if(started===session?.sealSession||ended===session?.sealSession)clearSignedInSession();
   if(ended)changes?.postMessage({signedOut:ended});
   return;
  }
  return r.json();
 }
 async function refresh(announce=false,keepOpen=false){
  const id=++serial;
  try{
   const next=await loadSession();
   if(id!==serial||!next.csrf)return;
   const previous=session?.sealSession;
   const changed=session&&(session.email!==next.email||previous!==next.sealSession);
   session=next;
   savedSeals.session(next);
   if(popup?.retry&&session.email){
    popup=null;
    lock(false);
    status('signedInFirst');
    keepOpen=true;
   }
   display(!changed&&!$('codeForm').hidden);
   trigger.hidden=false;
   if(changed&&dialog.open&&!keepOpen)dialog.close();
   else if(changed&&dialog.open&&session.email)$('signOut').focus();
   if(openGifts){
    if(session.email){
     openGifts=false;
     if(dialog.open)dialog.close();
     $('mySeals').click();
    }else if(promptForGift){promptForGift=false;trigger.click()}
   }
   // A lost logout response can leave this refresh as the only confirmation.
   if(previous&&next.sealSession===null)changes?.postMessage({signedOut:previous});
   else if(changed&&announce===true)changes?.postMessage('changed');
   return true;
  }catch(error){
   if(id!==serial)return;
   if(!session&&error.status!==404){
    trigger.hidden=false;
    trigger.textContent=tr('signIn');
   }
   if(dialog.open)status('accountFailure');
  }
 }
 function lock(value){
  busy=value;
  for(const control of dialog.querySelectorAll('button:not(#accountClose),input'))control.disabled=value;
 }
 async function submit(action,data,done){
  if(busy)return;
  lock(true);
  status();
  try{
   const result=await request(action,data);
   lock(false);
   if(dialog.open)await done(result);
   else await refresh(true);
  }catch(error){
   lock(false);
   if(error.status===429)status('signInLimit');
   else if(action==='verify'&&[400,410].includes(error.status)){
    remaining=error.remaining??0;
    display(true);
    status(error.status===400?'invalidCode':'expiredCode');
    $('accountCode').select();
   }else{
    status('accountFailure');
    await refresh(action==='logout');
   }
  }
 }
 $('language').addEventListener('click',()=>{
  if(session)display(!$('codeForm').hidden);
  else trigger.textContent=tr('signIn');
 });
 trigger.onclick=async()=>{
  if(!session){
   if(!await refresh()){
    trigger.textContent=tr('retrySignIn');
    return;
   }
  }
  status();
  display();
  dialog.showModal();
  if(session.email)$('signOut').focus();
  else if(!$('emailForm').hidden)$('accountEmail').focus();
  else if(session.providers?.google)$('googleLogin').focus();
  else $('accountClose').focus();
 };
 function dismiss(){
  if(!popup||popup.retry){dialog.close();return}
  popup.dismissed=true;
  stopGoogle(popup,true);
 }
 $('accountClose').onclick=dismiss;
 // Native :focus-visible can reflect how the dialog opened instead of how it closed.
 const showKeyboardFocus=()=>trigger.dataset.focusReturn='keyboard';
 dialog.addEventListener('keydown',showKeyboardFocus);
 dialog.addEventListener('pointerdown',()=>trigger.dataset.focusReturn='pointer');
 trigger.addEventListener('keydown',showKeyboardFocus);
 trigger.addEventListener('blur',()=>delete trigger.dataset.focusReturn);
 dialog.addEventListener('cancel',event=>{
  if(popup){event.preventDefault();dismiss()}
 });
 dialog.addEventListener('close',()=>{
  $('accountEmail').value='';
  display();
  const target=trigger.closest('#navMenu')?$('navTrigger'):trigger;
  target.focus({preventScroll:true});
 });
 $('emailForm').onsubmit=e=>{
  e.preventDefault();
  const email=$('accountEmail').value.trim();
  submit('email',{email},result=>{
   challenge=result.challenge;
   remaining=3;
   display(true);
   $('codeAddress').textContent=email;
   $('accountCode').focus();
  });
 };
 $('codeForm').onsubmit=e=>{
  e.preventDefault();
  submit('verify',{challenge,email:$('codeAddress').textContent,code:$('accountCode').value},()=>refresh(true));
 };
 $('accountBack').onclick=()=>{status();display();$('accountEmail').focus()};
 $('signOut').onclick=()=>savedSeals.allowSignOut()&&submit('logout',{},()=>refresh(true));
 // A cross-origin consent page can sever the window handle. Only the
 // server knows whether this particular attempt is still pending.
 async function stopGoogle(flow,cancel=false,message='googleStopped'){
  if(popup!==flow||flow.stopping)return;
  flow.stopping=true;
  flow.retry=false;
  clearTimeout(flow.timer);
  try{flow.win.close()}catch{}
  let uncertain=false;
  if(cancel){
   lock(true);
   status('cancellingGoogle');
   // Dismissal can arrive before the server returns the attempt ID. Never
   // navigate the blank window once cancellation has been requested.
   const started=await flow.start.catch(()=>null);
   if(started){
    try{await request('google/cancel',{attempt:started.attempt})}
    catch{
     // A lost response may still mean success. A completed sign-in can
     // also rotate the CSRF token before the cancellation reaches Django.
     uncertain=true;
     try{
      const result=await request('google/status');
      uncertain=result.pending===started.attempt;
     }catch{}
    }
   }
  }
  const refreshed=await refresh(true,true);
  if(cancel&&!session.email&&(uncertain||!refreshed)){
   flow.retry=true;
   flow.stopping=false;
   display();
   $('googleLogin').disabled=false;
   if(dialog.open)$('googleLogin').focus();
   return;
  }
  popup=null;
  lock(false);
  display();
  if(!dialog.open)return;
  if(flow.dismissed&&session.email){
   status('signedInFirst');
   $('signOut').focus();
  }else if(flow.dismissed||session.email)dialog.close();
  else{
   status(refreshed?message:'accountFailure');
   $('googleLogin').focus();
  }
 }
 async function pollGoogle(flow){
  if(popup!==flow||flow.stopping||flow.retry)return;
  if(Date.now()>=flow.deadline)return stopGoogle(flow,true);
  try{
   const result=await request('google/status');
   if(!flow.retry&&result.pending!==flow.attempt)return stopGoogle(flow);
   flow.errors=0;
  }catch{
   if(!flow.retry&&++flow.errors>=3)return stopGoogle(flow,true,'accountFailure');
  }
  if(popup===flow&&!flow.stopping&&!flow.retry)flow.timer=setTimeout(()=>pollGoogle(flow),1000);
 }
 $('googleLogin').onclick=async()=>{
  if(popup?.retry)return stopGoogle(popup,true);
  if(busy||!session.providers?.google)return;
  const win=window.open('about:blank','_blank','popup,width=480,height=580');
  if(!win){status('popupBlocked');return}
  win.opener=null;
  ++serial;
  const flow={win,errors:0,deadline:Date.now()+600000,start:request('google',{})};
  popup=flow;
  lock(true);
  status('waitingGoogle');
  $('accountClose').focus();
  try{
   const {url,attempt}=await flow.start;
   if(popup!==flow||flow.stopping)return;
   flow.attempt=attempt;
   win.location.replace(url);
   $('accountLocal').textContent=tr('googleCancel');
   flow.timer=setTimeout(()=>pollGoogle(flow),600);
  }catch(error){
   await stopGoogle(flow,!!flow.attempt,error.status===429?'signInLimit':'accountFailure');
  }
 };
 function sync(){
  if(popup?.retry||(!busy&&!popup))refresh();
 }
 savedSeals.onUnauthorized=token=>{
  if(!token||token!==session?.sealSession)return;
  clearSignedInSession();
  changes?.postMessage({signedOut:token});
  sync();
 };
 if(changes)changes.onmessage=({data})=>{
  if(data?.signedOut&&data.signedOut===session?.sealSession)clearSignedInSession();
  sync();
 };
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)sync()});
 for(const node of dialog.querySelectorAll('[data-t]'))node.textContent=tr(node.dataset.t);
 refresh();
})();
