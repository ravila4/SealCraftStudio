'use strict';
const assert=require('assert/strict');
const F=require('../web/font-route'),D=require('../web/design-file'),C=require('../web/creator');
function bundledBytes(module){
 const chunks=[];
 globalThis.__sealLibOfflineFontChunk=chunk=>chunks.push(Buffer.from(chunk,'base64'));
 try{require(module)}finally{delete globalThis.__sealLibOfflineFontChunk}
 return Buffer.concat(chunks);
}
const bytes=bundledBytes('../web/lxgw-seal-payload');
const hash='06100c9d0afd79612dc0cf7ef8ddef997cce4ec22bf7d93f7cf238ca08bac29e';
const loaded=F.load(bytes,{name:'LXGWSeal-Regular.ttf',size:bytes.length,sha256:hash,bundledDefault:true});
assert.equal(loaded.bundledKey,'lxgwseal');
const G=[],forms=F.fontChoices(loaded,'王',G);
assert(forms.length>0);
assert.equal(new Set(forms.map(g=>g.localOutline.glyphId)).size,forms.length);
assert(forms.every(g=>g.character==='王'&&g.provenance.licenseNotice==='LICENSE-OFL-LXGW-Seal.txt'));
assert.equal(F.buildExact(loaded,'壽',G).ok,false);
const s=C.create(G,'王');C.choose(s,G,forms[0].id);
const raw=D.encode(s,G),trial=D.decode(raw);
assert(D.neededBundledFonts(trial).includes('lxgwseal'));
assert.equal(D.restoreFont(trial,loaded,G).pending,0);
assert.equal(C.artworkSVG(trial,G,false,'Unicode notice'),C.artworkSVG(s,G,false,'Unicode notice'));
assert(C.artworkSVG(s,G,false,'Unicode notice').includes('LICENSE-OFL-LXGW-Seal.txt'));

const cnsBytes=bundledBytes('../web/cns-payload');
const cns=F.load(cnsBytes,{name:'ebas927.ttf',size:cnsBytes.length,sha256:'e8501dc9747190936a222576c9b0b6f918ff335afa5696c3fda3acba1a9574e2',bundledDefault:true});
assert.equal(cns.bundledKey,'cns');
const cnsForm=F.fontChoices(cns,'安',G)[0];assert(cnsForm);
const cnsDesign=C.create(G,'安');C.choose(cnsDesign,G,cnsForm.id);
const reopened=D.decode(D.encode(cnsDesign,G));assert(D.neededBundledFonts(reopened).includes('cns'));
assert.equal(D.restoreFont(reopened,cns,G).pending,0);
assert.equal(C.artworkSVG(reopened,G,false,'Unicode notice'),C.artworkSVG(cnsDesign,G,false,'Unicode notice'));
