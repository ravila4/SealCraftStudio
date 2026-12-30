'use strict';
const assert=require('node:assert/strict'),S=require('../web/model'),C=require('../web/creator'),D=require('../web/design-file'),A=require('../web/source-forms'),O=require('../web/outline-import');
function pixels(w,h,inside,{transparent=false}={}){
 const data=new Uint8ClampedArray(w*h*4);
 for(let y=0;y<h;y++)for(let x=0;x<w;x++){
  const ink=inside(x,y),i=(y*w+x)*4;
  data.set(ink?[0,0,0,255]:[255,255,255,transparent?0:255],i);
 }
 return {width:w,height:h,data};
}
const diamond=O.trace(pixels(100,100,(x,y)=>Math.abs(x-50)+Math.abs(y-50)<39));
assert.equal(S.validateFace(diamond),null);
assert(diamond.length<=12);
const heart=O.trace(pixels(120,120,(x,y)=>{const a=(x-60)/48,b=(61-y)/48;return (a*a+b*b-1)**3-a*a*b*b*b<0},{transparent:true}));
assert.equal(S.validateFace(heart),null);
assert(heart.length>8&&heart.length<=O.MAX_POINTS);
const gourd=O.trace(pixels(120,120,(x,y)=>Math.hypot((x-60)/.8,y-36)<26||Math.hypot((x-60)/1.1,y-77)<34));
assert.equal(S.validateFace(gourd),null);
const ring=O.trace(pixels(100,100,(x,y)=>{const r=Math.hypot(x-50,y-50);return r<40&&r>35}));
assert(ring.length>8);
assert.throws(()=>O.trace(pixels(100,100,()=>false)),/no-outline/);
assert.throws(()=>O.trace(pixels(100,100,(x,y)=>Math.hypot(x-25,y-50)<13||Math.hypot(x-75,y-50)<13)),/multiple/);
assert.throws(()=>O.trace(pixels(100,100,(x,y)=>x===50&&y===50)),/no-outline/);
const G=[];A.importPack(JSON.stringify(require('./source-fixture')),G);
const s=C.create(G,'王王');
for(const p of s.positions){s.active=p.id;C.choose(s,G,G.find(g=>g.character===p.char).id)}
C.setPolarity(s,'mixed');s.positions[0].dx=.1;
const previous=C.clone(s),history=[];S.remember(s,history,'custom face');
C.setCustomOutline(s,diamond);
assert.equal(s.shape,'custom');assert.deepEqual(s.positions,previous.positions);
assert.deepEqual(S.faceGeometry(s).poly,diamond);
const svg=C.artworkSVG(s,G,false,'notice');
assert(svg.includes('id="seal-border"')&&svg.includes('id="seal-p1-glyph"')&&svg.includes('id="seal-p2-glyph"'));
const raw=D.encode(s,G),reopened=D.decode(raw);A.restoreDesign(reopened,G);
assert.deepEqual(reopened.customOutline,diamond);
assert.equal(C.artworkSVG(reopened,G,false,'notice'),svg);
C.setShape(s,'circle');assert.deepEqual(s.customOutline,diamond);C.setShape(s,'custom');
assert.deepEqual(S.faceGeometry(s).poly,diamond);
assert(S.setFace(s,{width:80}).ok);assert.notDeepEqual(S.faceGeometry(s).poly,diamond);S.resetFace(s);
assert.deepEqual(S.faceGeometry(s).poly,diamond);
S.undo(s,history);assert.deepEqual(s,previous);
const bad=JSON.parse(raw);bad.state.customOutline=[[5,5],[95,95],[5,95],[95,5]];
assert.throws(()=>D.decode(JSON.stringify(bad)),/INVALID_FACE/);
delete bad.state.customOutline;assert.throws(()=>D.decode(JSON.stringify(bad)),/INVALID_FACE/);
assert.throws(()=>C.setCustomOutline(s,Array.from({length:300},()=>[50,50])),/invalid-outline/);

const pngHeader=Buffer.alloc(33);Buffer.from([137,80,78,71,13,10,26,10]).copy(pngHeader);pngHeader.writeUInt32BE(13,8);pngHeader.write('IHDR',12);pngHeader.writeUInt32BE(100,16);pngHeader.writeUInt32BE(200,20);
assert.deepEqual(O.rasterHeader(pngHeader),{width:100,height:200,type:'image/png'});
pngHeader.writeUInt32BE(100000,16);assert.throws(()=>O.rasterHeader(pngHeader),/invalid-image/);
assert.throws(()=>O.rasterHeader(Buffer.from('<svg/>')),/invalid-file/);
const jpeg=Buffer.from([255,216,255,192,0,11,8,0,80,0,100,1,1,0x11,0]);
assert.deepEqual(O.rasterHeader(jpeg),{width:100,height:80,type:'image/jpeg'});
const svgPage=pixels(108,108,(x,y)=>Math.abs(x-54)+Math.abs(y-54)<35);
for(let y=0;y<108;y++)for(let x=0;x<108;x++)if(x<4||x>=104||y<4||y>=104)svgPage.data[(y*108+x)*4+3]=0;
svgPage.svg=true;
assert(O.trace(svgPage).length<=12);
assert(O.trace(svgPage).some(([x,y])=>x>45&&x<55&&y<6));
assert(!O.trace(svgPage).some(([x,y])=>x<6&&y<6));
const composed=C.create(G,'王安');
for(const p of composed.positions){composed.active=p.id;C.choose(composed,G,G.find(g=>g.character===p.char).id)}
C.setCustomOutline(composed,diamond);
assert.equal(composed.layout,'side');
C.setCustomOutline(composed,gourd);
assert.equal(composed.layout,'stack');
assert(C.exportStatus(composed,G).allowed);
assert(S.setDimensions(composed,45,50).ok);
const sized=D.encode(composed,G);
assert.deepEqual(D.decode(sized).dimensions,{width:45,height:50});
C.setShape(composed,'circle');
const inactive=D.decode(D.encode(composed,G));
assert.deepEqual(inactive.customOutline,gourd);
const customGourd=C.create(G,'王安');
for(const p of customGourd.positions){customGourd.active=p.id;C.choose(customGourd,G,G.find(g=>g.character===p.char).id)}
C.setCustomOutline(customGourd,O.trace(pixels(240,240,(x,y)=>((x-120)/49)**2+((y-76)/55)**2<=1||((x-120)/66)**2+((y-154)/63)**2<=1)));
for(const r of C.scene(customGourd,G).regions){
 const [l,,z]=r.placement.rect,[a,,b]=S.bounds(r.poly);
 assert((z-l)/(b-a)>.4,'Each lobe should hold a legible glyph');
}
