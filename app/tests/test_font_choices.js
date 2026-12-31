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

// Keep the upstream font and license pinned together.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const kaiyuan=globalThis.SealCraftKaiyuanManifest;
const fontBytes=fs.readFileSync(path.join(__dirname,'../assets',kaiyuan.filename));
const digest=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
assert.equal(fontBytes.length,kaiyuan.byteLength);
assert.equal(digest(fontBytes),kaiyuan.sha256);
assert.equal(digest(fs.readFileSync(path.join(__dirname,'../web',kaiyuan.licenseFilename))),kaiyuan.licenseSha256);
assert.equal(F.bundledKeyForSha(kaiyuan.sha256),'kaiyuan');

for(const [key,manifest,inscription,missing] of [
 ['jingfeng',globalThis.SealCraftJingfengManifest,'中山王印','風'],
 ['chongxi',globalThis.SealCraftChongxiManifest,'王安之印','风']
]){
 const bytes=bundledBytes('../web/'+key+'-payload');
 assert.equal(bytes.length,manifest.byteLength);
 assert.equal(digest(bytes),manifest.sha256);
 assert.equal(digest(fs.readFileSync(path.join(__dirname,'../web',manifest.licenseFilename))),manifest.licenseSha256);
 const font=F.load(bytes,{name:manifest.filename,size:bytes.length,sha256:manifest.sha256,bundledDefault:true});
 assert.equal(font.bundledKey,key);
 const glyphs=[];
 const forms=Array.from(inscription,char=>F.fontChoices(font,char,glyphs)[0]);
 assert(forms.every(form=>form?.provenance?.licenseNotice===manifest.licenseFilename));
 assert(forms.every(form=>form.provenance.sourcePage===manifest.sourceUrl));
 assert.equal(F.fontChoices(font,missing,glyphs).length,0);
 const design=C.create(glyphs,inscription);
 C.applyFont(design,{key},forms);
 const reopened=D.decode(D.encode(design,glyphs));
 assert(D.neededBundledFonts(reopened).includes(key));
 assert.equal(D.restoreFont(reopened,font,glyphs).pending,0);
 const svg=C.artworkSVG(design,glyphs,false,'Unicode notice');
 assert(svg.includes(manifest.licenseFilename));
 assert.equal(C.artworkSVG(reopened,glyphs,false,'Unicode notice'),svg);
}
