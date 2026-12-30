'use strict';
if(typeof BroadcastChannel==='function'){
 const changes=new BroadcastChannel('sealcraft-auth');
 changes.postMessage('changed');
 changes.close();
}
window.close();
