'use strict';
const assert=require('node:assert/strict'),S=require('../web/model'),C=require('../web/creator'),D=require('../web/design-file'),A=require('../web/source-forms');
const pack=require('./source-fixture');
const G=[],[wang,an]=A.importPack(JSON.stringify(pack),G);
const s=C.create(G,'王安');
for(const p of s.positions){s.active=p.id;C.choose(s,G,G.find(g=>g.character===p.char).id)}
C.setPolarity(s,'mixed');s.borderKind='broken';s.positions[0].dx=.2;
const prior=C.clone(s),history=[];S.remember(s,history,'font');
C.applyFont(s,{key:'cns'},[null,null]);
assert.equal(s.fontChoice.key,'cns');assert(s.positions.every(p=>!p.glyph&&p.autoForm));assert.deepEqual(s.positions.map(p=>p.polarity),['red','white']);assert.equal(s.positions[0].dx,.2);
S.undo(s,history);assert(!Object.hasOwn(s,'fontChoice'));assert.deepEqual(s.positions,prior.positions);
C.applyPreset(s,'sealie-bold',G);
assert.deepEqual(s.positions.map(p=>p.polarity),['red','white']);assert.equal(s.borderKind,'broken');assert.deepEqual(s.positions.map(p=>p.glyph),prior.positions.map(p=>p.glyph));
S.remember(s,history,'dimensions');assert(S.setDimensions(s,50,45).ok);
const box=S.bounds(S.faceGeometry(s).poly);assert(Math.abs((box[2]-box[0])/(box[3]-box[1])-50/45)<.02);
const svg=C.artworkSVG(s,G,false,'notice');assert(svg.includes('width="50mm" height="45mm"'));
assert.deepEqual(D.decode(D.encode(s,G)).dimensions,{width:50,height:45});
const renamedDesign=JSON.parse(D.encode(s,G));
assert.equal(renamedDesign.format,'SealCraft-design');
const legacyDesign={...renamedDesign,format:'SealLib-design'};
assert.deepEqual(D.decode(JSON.stringify(legacyDesign)),D.decode(JSON.stringify(renamedDesign)));
assert.throws(()=>D.decode(JSON.stringify({...renamedDesign,format:'other-design'})),/INVALID_FORMAT/);
assert.equal(pack.format,'SealCraft-source-forms');
const oldPack={...pack,format:'SealLib-source-forms'};
assert.deepEqual(A.importPack(JSON.stringify(oldPack),[]),A.importPack(JSON.stringify(pack),[]));
assert(svg.includes('SealCraft vector seal draft')&&svg.includes('SealCraft local vector draft'));
assert.deepEqual(C.exportStatus(s,G),{allowed:true,reason:'local-draft'});
assert.equal(typeof C.templateSVG,'undefined');

assert(!S.setDimensions(s,-1,45).ok);assert(!S.setDimensions(s,NaN,45).ok);assert(!S.setDimensions(s,0,45).ok);
S.undo(s,history);assert(!Object.hasOwn(s,'dimensions'));
C.setPolarity(s,'white');s.gap=0;
assert(C.artworkSVG(s,G,false,'notice').includes('id="seal-joined-ground"'));
s.gap=.8;assert(!C.artworkSVG(s,G,false,'notice').includes('id="seal-joined-ground"'));

// Dimensioned pages retain all six supported outlines and old unsized defaults.
for(const shape of C.SHAPES){
 const q=C.clone(prior);C.setShape(q,shape);
 const old=C.artworkSVG(q,G,false,'notice');
 assert(old.includes('width="100" height="100"'));
 for(const [width,height] of [[50,45],[45,50],[50,50]]){
  assert(S.setDimensions(q,width,height).ok,shape);
  assert.equal(S.validateFace(S.faceGeometry(q).poly),null);
  const svg=C.artworkSVG(q,G,false,'notice');
  assert(svg.includes('width="'+width+'mm" height="'+height+'mm"'));
  assert.deepEqual(D.decode(D.encode(q,G)).dimensions,{width,height});
 }
}
const repeats=C.create(G,'王王');
C.applyFont(repeats,{key:'cns'},[null,null]);
for(const p of repeats.positions){repeats.active=p.id;C.choose(repeats,G,G.find(g=>g.character===p.char).id)}
assert.equal(new Set(repeats.positions.map(p=>p.id)).size,2);
C.setPolarity(repeats,'mixed');
repeats.gap=0;
const mixed=C.artworkSVG(repeats,G,false,'notice');
assert(!mixed.includes('seal-joined-ground'));
assert.equal((mixed.match(/id="seal-occ-p\d+"/g)||[]).length,2);
assert(mixed.includes('id="seal-border"'));
assert.deepEqual(D.decode(D.encode(repeats,G)).fontChoice,{key:'cns'});

const rounded=C.create(G,'王安');
assert.equal(S.faceParams(rounded).corner,0);
assert(S.setFace(rounded,{width:80,height:90,corner:12}).ok);
assert(S.faceGeometry(rounded).poly.length>4);
assert.equal(S.validateFace(S.faceGeometry(rounded).poly),null);
C.setShape(rounded,'rectangle');assert.equal(S.faceParams(rounded).corner,8);
C.setShape(rounded,'square');assert.equal(S.faceParams(rounded).corner,12);
assert.deepEqual(D.decode(D.encode(rounded,G)).faceEdits,rounded.faceEdits);
const adjusted=C.clone(prior);adjusted.weight=0;adjusted.wear=0;
const original=JSON.stringify(G);
adjusted.positions[0].weightOffset=-1.5;
const thin=C.artworkSVG(adjusted,G,false,'notice');
assert(thin.includes('seal-p1-thin-mask'));
assert(!thin.includes('seal-p2-thin-mask'));
assert(thin.includes('xlink:href="#seal-p1-glyph"'));
assert.equal(JSON.stringify(G),original);
assert.equal(D.decode(D.encode(adjusted,G)).positions[0].weightOffset,-1.5);
assert.equal(D.decode(D.encode(adjusted,G)).positions[1].weightOffset,undefined);
adjusted.positions[0].weightOffset=99;
assert.throws(()=>D.encode(adjusted,G));
assert(S.setDimensions(rounded,50,45).ok);
const physicalSquare=S.faceGeometry(rounded).poly,physicalBox=S.bounds(physicalSquare);
const radius=Math.min(physicalBox[2]-physicalBox[0],physicalBox[3]-physicalBox[1])*.12;
assert(Math.abs(physicalBox[2]-physicalSquare[0][0]-radius)<1e-7);

// Stretch a complete occurrence after fitting, retaining its independent editing fields.
const stretched=C.clone(prior);stretched.positions[0].rotation=12;stretched.positions[0].weightOffset=-.5;
const beforeStretch=C.scene(stretched,G),other=JSON.stringify(beforeStretch.regions[1].placement);
const stretchedPos=stretched.positions[0];
stretchedPos.stretchUnlocked=true;stretchedPos.stretchX=1.25;stretchedPos.stretchY=.75;
const afterStretch=C.scene(stretched,G);
assert(afterStretch.regions[0].placement.stretchMatrix);
assert.notDeepEqual(afterStretch.regions[0].placement.rect,beforeStretch.regions[0].placement.rect);
assert.equal(JSON.stringify(afterStretch.regions[1].placement),other);
const stretchSvg=C.artworkSVG(stretched,G,false,'notice');
assert(stretchSvg.includes('data-occurrence-stretch="true"'));
assert(stretchSvg.includes('seal-p1-thin-mask'));
assert.equal(D.decode(D.encode(stretched,G)).positions[0].stretchX,1.25);
assert.equal(D.decode(D.encode(stretched,G)).positions[0].stretchUnlocked,true);
C.resetSize(stretchedPos);
assert.equal(stretchedPos.stretchX,undefined);
assert.equal(stretchedPos.stretchY,undefined);
assert.equal(stretchedPos.rotation,12);
assert.equal(stretchedPos.weightOffset,-.5);
assert.equal(stretchedPos.dx,.2);
stretchedPos.stretchX=0;
assert.throws(()=>D.encode(stretched,G));

// Optional impression damage must leave existing wear and geometry intact.
const worn=C.clone(prior),cleanSvg=C.artworkSVG(worn,G,false,'notice');
const settings=C.wearSettings(worn);
assert.equal(settings.intensity,0);
worn.wearEffects={...settings,intensity:0};
assert.equal(C.artworkSVG(worn,G,false,'notice'),cleanSvg);
worn.wearEffects={intensity:.7,edge:.8,chips:.8,cracks:.8};
const damaged=C.artworkSVG(worn,G,false,'notice');
assert(damaged.includes('seal-impression-wear'));
for(const kind of ['edge','chips','cracks'])assert(damaged.includes('data-wear-kind="'+kind+'"'));
assert.equal(C.artworkSVG(worn,G,false,'notice'),damaged);
assert.deepEqual(C.scene(worn,G),C.scene(prior,G));
const savedWear=D.decode(D.encode(worn,G));
assert.deepEqual(savedWear.wearEffects,worn.wearEffects);
assert.equal(savedWear.wear,prior.wear);
worn.wearSeed++;
assert.notEqual(C.artworkSVG(worn,G,false,'notice'),damaged);
worn.wearEffects.intensity=1.1;
assert.throws(()=>D.encode(worn,G));

const Wear=require('../web/wear');
const wearScene=C.scene(prior,G),effectState=C.clone(prior);
effectState.wearEffects={intensity:.65,edge:.8,chips:.8,cracks:.8};
const effectPaths=kind=>Wear.build(effectState,wearScene).match(new RegExp('<path data-wear-kind="'+kind+'"[^>]+/>','g'))||[];
const edgePaths=effectPaths('edge'),crackPaths=effectPaths('cracks');
effectState.wearEffects.chips=.2;
assert.deepEqual(effectPaths('edge'),edgePaths);
assert.deepEqual(effectPaths('cracks'),crackPaths);
effectState.wearEffects.edge=0;assert.equal(effectPaths('edge').length,0);
assert.deepEqual(effectPaths('cracks'),crackPaths);

for(const shape of ['circle','oval','gourd']){
 const q=C.clone(prior);C.setShape(q,shape);
 for(const layout of S.selectableModes(q)){
  C.setLayout(q,layout);q.positions[0].rotation=10;q.positions[0].weightOffset=-.5;
  const clean=C.scene(q,G);
  q.positions[0].stretchX=1.35;q.positions[0].stretchY=.65;
  const resized=C.scene(q,G);
  assert(resized.regions[0].placement.valid);
  assert(resized.regions[0].placement.rect.every(Number.isFinite));
  assert(resized.regions[0].placement.stretchMatrix);
  assert.deepEqual(resized.regions[1].placement.rect,clean.regions[1].placement.rect);
  for(const polarity of ['red','white','mixed']){
   C.setPolarity(q,polarity);q.wearEffects={intensity:.7,edge:.6,chips:.45,cracks:.4};
   const svg=C.artworkSVG(q,G,false,'notice');
   assert(svg.includes('seal-impression-wear')&&svg.includes('data-occurrence-stretch="true"'));
   assert(svg.includes('seal-border')&&svg.includes('seal-occ-p1')&&svg.includes('seal-occ-p2'));
  }
  delete q.positions[0].stretchX;delete q.positions[0].stretchY;
 }
}

for(const variant of ['soft','balanced','strict']){
 const raw=JSON.parse(D.encode(prior,G));
 raw.state.positions[0].edits[variant]=[[[1,2],[3,4]]];
 assert.throws(()=>D.decode(JSON.stringify(raw)),/UNSUPPORTED_NODE_EDITS/);
}
for(const edits of [{nodes:[[1,2]]},{variantNodes:{balanced:[[1,2]]}}]){
 const edited=C.clone(prior);
 Object.assign(edited.positions[0],edits);
 assert.throws(()=>D.encode(edited,G),/UNSUPPORTED_NODE_EDITS/);
}
