'use strict';
const assert=require('node:assert/strict');
const {test}=require('node:test');
const O=require('../web/seal-import');
const A=require('../web/source-forms');
const C=require('../web/creator');
const D=require('../web/design-file');

function fixture(count=1){
 const width=120*count,height=120,data=new Uint8ClampedArray(width*height*4);
 for(let y=0;y<height;y++)for(let i=0;i<width;i++){
  const x=i%120;
  const frame=x>=10&&x<110&&y>=10&&y<110&&(x<13||x>=107||y<13||y>=107||x===60);
  const left=x>=30&&x<40&&y>=27&&y<95&&y!==50;
  const ring=Math.hypot(x-84,y-63);
  if(frame||left||ring<18&&ring>11)data[(y*width+i)*4+3]=255;
 }
 return {width,height,data};
}

test('one candidate per framed seal on a sheet',()=>{
 const sheet=O.detectSeals(fixture(2));
 assert.deepEqual(sheet.map(s=>s.box),[[10,10,110,110],[130,10,230,110]]);
});
test('separate a joined divider and frame, keeping counters and disconnected marks',()=>{
 const [seal]=O.detectSeals(fixture());
 assert.equal(seal.layout,'side');
 assert.equal(seal.border,3);
 assert.equal(seal.dividerX,1);
 const parts=O.traceForms(seal);
 assert.deepEqual(parts.map(p=>p.box),[[57,36,92,71],[20,17,30,85]]);
 assert.deepEqual(parts.map(p=>p.path.match(/M/g).length),[2,2]);
 assert.equal(O.traceForms(seal,'single')[0].path.match(/M/g).length,4);
});
test('horizontal division and vertical division together give four cells in reading order',()=>{
 const image=fixture();
 for(let x=10;x<110;x++)image.data[(60*120+x)*4+3]=255;
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'quarter');
 const parts=O.traceForms(seal);
 assert.deepEqual(parts.map(p=>[p.box[0]>50,p.box[1]>50]),[[true,false],[true,true],[false,false],[false,true]]);
});
test('blank image has no usable seal',()=>{
 const image=fixture();image.data.fill(0);
 assert.deepEqual(O.detectSeals(image),[]);
});
test('pale ink on paper retains partially covered edge pixels',()=>{
 const image=fixture();
 for(let i=0;i<image.data.length;i+=4){
  const ink=image.data[i+3];
  image.data.set(ink?[225,165,152,255]:[250,240,230,255],i);
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal?.layout,'side');
 assert.equal(seal.border,3);
 assert.equal(seal.dividerX,1);
});
test('faint antialiasing does not thicken strokes in a small PNG',()=>{
 const image=fixture();
 for(let y=27;y<95;y++)image.data[(120*y+29)*4+3]=110;
 const [seal]=O.detectSeals(image);
 assert.deepEqual(O.traceForms(seal)[1].box,[20,17,30,85]);
});
test('partially covered pixels contribute fractional width to the editable border',()=>{
 const image=fixture();
 for(let y=10;y<110;y++)for(let x=10;x<110;x++){
  const d=Math.min(x-10,y-10,109-x,109-y);
  if(d===0||d===2)image.data[(120*y+x)*4+3]=153;
 }
 const [seal]=O.detectSeals(image);
 const {state}=O.compose(seal,O.traceForms(seal),['甲','乙']);
 assert.ok(Math.abs(state.border-2.2*90/97)<.02);
 assert.equal(seal.dividerX,1);
});
test('an unframed image can still supply a single form',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++)if(x<65||x>=107||y<15||y>100)image.data[(120*y+x)*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.equal(seal.border,0);
 assert.equal(O.traceForms(seal).length,1);
});
test('unframed lettering within the page margins retains its original size',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++)
  image.data[(y*120+x)*4+3]=x>=24&&x<96&&y>=12&&y<108?255:0;
 const [seal]=O.detectSeals(image);
 const {state,forms}=O.compose(seal,O.traceForms(seal),['一']);
 const {placement}=C.scene(state,forms).regions[0];
 assert.ok(Math.abs(placement.fontFit.k-100/120)<.001);
});

const record={character:'十',path:'M15 10L15 90M0 50L30 50',stroke:3};
test('custom forms validate geometry without claiming a historical source',()=>{
 const g=A.customGlyph(record);
 assert.equal(g.localOutline.svg.stroke,3);
 assert.equal(g.provenance.originKind,'custom_form');
 assert.equal(g.sourceRecord,undefined);
 assert.throws(()=>A.customGlyph({...record,path:'M1 0L1 2" onload="alert(1)'}),/INVALID/);
 assert.throws(()=>A.customGlyph({...record,stroke:-10}),/INVALID/);
 assert.throws(()=>A.customGlyph({...record,character:'王安'}),/INVALID/);
 assert.throws(()=>A.customGlyph({...record,path:'M5 4L2 3',stroke:0}),/INVALID/);
});
test('an imported design retains geometry, occurrence edits and divider when reopened',()=>{
 const [seal]=O.detectSeals(fixture());
 const {state,forms}=O.compose(seal,O.traceForms(seal),['串','連']);
 assert.equal(state.inscriptionText,'串連');
 assert.equal(state.positions[0].autoForm,false);
 state.positions[1].dx=.1;
 const before=C.artworkSVG(state,forms);
 assert.match(before,/id="seal-divider-x"/);
 assert.match(before,/custom_form/);
 const raw=D.encode(state,forms);
 const registry=[],reopened=D.decode(raw);
 A.restoreDesign(reopened,registry);
 assert.equal(C.artworkSVG(reopened,registry),before);
 reopened.dividerX=0;
 assert.doesNotMatch(C.artworkSVG(reopened,registry),/id="seal-divider-x"/);
 const doc=JSON.parse(raw);
 doc.state.positions[0].form.record.path='<script/>';
 assert.throws(()=>D.decode(JSON.stringify(doc)),/INVALID/);
});
test('same reading can have multiple reusable forms',()=>{
 const [seal]=O.detectSeals(fixture());
 const {state,forms}=O.compose(seal,O.traceForms(seal),['王','王']);
 assert.notEqual(state.positions[0].glyph,state.positions[1].glyph);
 const fresh=C.create([],'王');
 assert.ok(C.choose(fresh,forms,forms[1].id));
 assert.equal(fresh.positions[0].glyph,forms[1].id);
 assert.throws(()=>O.compose(seal,O.traceForms(seal),['','王']),/INVALID/);
});
test('open, curved strokes export as strokes and remain editable',()=>{
 const g=A.customGlyph({...record,path:'M15 10L15 90M0 50Q10 40 15 50C20 55 25 60 30 50'});
 const state=C.create([],'十');
 assert.ok(C.choose(state,[g],g.id));
 const svg=C.artworkSVG(state,[g]);
 assert.match(svg,/id="seal-p1-glyph"[^>]*fill="none"[^>]*stroke-linecap="round"/);
 const registry=[],again=D.decode(D.encode(state,[g]));
 A.restoreDesign(again,registry);
 assert.equal(C.artworkSVG(again,registry),svg);
});

test('a frame and divider alone do not become a custom character',()=>{
 const image=fixture();
 for(let y=13;y<107;y++)for(let x=13;x<107;x++){
  if(x!==60)image.data[(120*y+x)*4+3]=0;
 }
 assert.deepEqual(O.detectSeals(image),[]);
});
test('a single form keeps its central stroke when it stops short of the frame',()=>{
 const image=fixture();
 for(const y of [13,106])image.data[(120*y+60)*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.equal(seal.dividerX,0);
 assert.equal(O.traceForms(seal,'single')[0].path.match(/M/g).length,5);
});
test('a flush transparent frame is separated from the interior',()=>{
 const original=fixture();
 const image={width:100,height:100,data:new Uint8ClampedArray(40000)};
 for(let y=0;y<100;y++){
  const start=4*((y+10)*120+10);
  image.data.set(original.data.subarray(start,start+400),400*y);
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.border,3);
 assert.equal(seal.dividerX,1);
});

function cutSeal(opaque){
 const width=120,height=120,data=new Uint8ClampedArray(width*height*4);
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
  const field=x>=10&&x<110&&y>=10&&y<110;
  const chip=x<15&&y>=57&&y<=63;
  const top=x>=44&&x<76&&y>=22&&y<55&&(y<30||y>=32);
  const bottom=x>=40&&x<80&&y>=63&&y<97;
  const counter=x>=54&&x<66&&y>=73&&y<84;
  const red=field&&!chip&&!top&&(!bottom||counter)&&!(x===85&&y===59);
  data.set(red?[170,48,39,255]:[255,255,255,opaque?255:0],(y*width+x)*4);
 }
 return {width,height,data};
}

for(const opaque of [false,true]){
 test('stacked cutouts on a '+(opaque?'paper':'transparent')+' background become separate intaglio forms',()=>{
  const seals=O.detectSeals(cutSeal(opaque));
  assert.equal(seals.length,1);
  const [seal]=seals;
  assert.equal(seal.layout,'stack');
  assert.deepEqual(seal.box,[10,10,110,110]);
  assert.equal(seal.dividerY,0);
  const parts=O.traceForms(seal);
  assert.deepEqual(parts.map(p=>p.box),[[34,12,66,45],[30,53,70,87]]);
  assert.deepEqual(parts.map(p=>p.path.match(/M/g).length),[2,2]);
  const {state,forms}=O.compose(seal,parts,['甲','乙']);
  assert.equal(C.polarity(state),'white');
  assert.equal(state.borderKind,'none');
  const svg=C.artworkSVG(state,forms);
  assert.match(svg,/id="seal-joined-ground"/);
  assert.doesNotMatch(svg,/id="seal-divider/);
  C.setPolarity(state,'red');
  assert.doesNotMatch(C.artworkSVG(state,forms),/id="seal-joined-ground"/);
 });
}

test('detect a narrow centered gutter without cutting a wider offset gap inside a form',()=>{
 const image=fixture();
 for(let y=13;y<107;y++)for(let x=13;x<107;x++){
  const stroke=y>=24&&y<92&&((x>=19&&x<58&&(x<43||x>=49))||(x>=62&&x<101));
  image.data[(120*y+x)*4+3]=stroke?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'side');
 assert.equal(seal.splitX,.5);
 assert.equal(seal.dividerX,0);
});
test('white paint on a red field inside transparent padding counts as cut lettering',()=>{
 const image=cutSeal(true);
 for(let y=0;y<120;y++)for(let x=0;x<120;x++)
  if(x<10||x>=110||y<10||y>=110)image.data[(y*120+x)*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.equal(seal?.intaglio,true);
 assert.equal(seal.layout,'stack');
});
test('a dense stroke with an enclosed counter is not a separate seal',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++){
  const left=x>=12&&x<38&&y>15&&y<105;
  const right=x>=65&&x<100&&y>40&&y<76;
  const hole=x>72&&x<94&&y>50&&y<65;
  image.data[(y*120+x)*4+3]=(left||right&&!hole)?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'side');
 assert.equal(seal.intaglio,false);
 assert.equal(O.traceForms(seal)[0].path.match(/M/g).length,2);
});
test('worn frame with breaks at every corner leaves two intact forms',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++){
  const vertical=(x>=9&&x<15||x>=105&&x<111)&&y>=16&&y<104;
  const horizontal=(y>=9&&y<15||y>=105&&y<111)&&x>=16&&x<104;
  const glyphs=y>=25&&y<95&&(x>=24&&x<48||x>=72&&x<96);
  image.data[(120*y+x)*4+3]=vertical||horizontal||glyphs?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'side');
 assert.equal(seal.border,6);
 assert.deepEqual(O.traceForms(seal).map(form=>form.box),[[63,16,87,86],[15,16,39,86]]);
});

test('a chipped top edge does not erase lettering in the corners',()=>{
 const image=fixture();
 for(let x=10;x<60;x++)image.data[(10*120+x)*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.deepEqual(O.traceForms(seal).map(p=>p.box),[[57,36,92,71],[20,17,30,85]]);
});

test('slivers along an uneven frame stay out of the lettering',()=>{
 const image=fixture();
 for(let x=40;x<85;x++)for(let y=13;y<15;y++)image.data[(120*y+x)*4+3]=255;
 for(let y=13;y<107;y++)image.data[(120*y+60)*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'side');
 assert.deepEqual(O.traceForms(seal).map(p=>p.box),[[57,36,92,71],[20,17,30,85]]);
});
test('an uneven frame can leave an L-shaped remnant at a square corner',()=>{
 const image=fixture();
 for(let i=13;i<36;i++){
  image.data[(120*13+i)*4+3]=255;
  image.data[(120*i+13)*4+3]=255;
 }
 const [seal]=O.detectSeals(image);
 assert.deepEqual(O.traceForms(seal).map(p=>p.box),[[57,36,92,71],[20,17,30,85]]);
});
test('a broad rim can enclose two uneven columns with a narrow gap',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++){
  const edge=Math.min(x,y,119-x,119-y);
  const left=x>=24&&x<68&&y>=25&&y<95;
  const right=x>=71&&x<96&&y>=25&&y<95;
  image.data[(120*y+x)*4+3]=edge>=10&&edge<20||left||right?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'side');
 assert.equal(seal.splitX,.595);
});
test('two narrow strokes in the middle of a wide face stay in one form',()=>{
 const image=fixture();
 for(let y=13;y<107;y++)for(let x=13;x<107;x++){
  const strokes=y>=22&&y<98&&(x>=34&&x<56||x>=64&&x<86);
  image.data[(y*120+x)*4+3]=strokes?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'single');
});
test('a box around one radical does not hide the rest of the inscription',()=>{
 const image=fixture();
 for(let y=0;y<120;y++)for(let x=0;x<120;x++){
  const edge=Math.min(x-75,104-x,y-30,89-y);
  const ring=edge>=0&&edge<2;
  const mark=x>=86&&x<94&&y>=43&&y<78;
  const left=x>=12&&x<40&&y>=18&&y<102;
  image.data[(120*y+x)*4+3]=ring||mark||left?255:0;
 }
 const [seal]=O.detectSeals(image);
 assert.equal(seal.border,0);
 assert.equal(seal.layout,'side');
});
test('each solid seal on a sheet can be selected independently',()=>{
 const {data}=cutSeal(false);
 const sheet={width:240,height:120,data:new Uint8ClampedArray(240*120*4)};
 for(let y=0;y<120;y++)for(const x of [0,120])
  sheet.data.set(data.subarray(y*480,(y+1)*480),4*(240*y+x));
 assert.deepEqual(O.detectSeals(sheet).map(s=>s.layout),['stack','stack']);
});

test('scattered pinholes in the field leave the gap between cut characters open',()=>{
 const image=cutSeal(false);
 for(let y=55;y<63;y++)for(let x=30;x<32;x++)image.data[(y*120+x+3*(y%2))*4+3]=0;
 const [seal]=O.detectSeals(image);
 assert.equal(seal.layout,'stack');
 assert.equal(O.traceForms(seal)[0].box[0],34);
});

for(const cut of [false,true]){
 test('a double border stays separate from '+(cut?'cut':'raised')+' lettering',()=>{
  const image=fixture();
  for(let y=0;y<120;y++)for(let x=0;x<120;x++){
   const edge=Math.min(x,y,119-x,119-y);
   const frame=edge>=10&&edge<13||edge>=15&&edge<17;
   const mark=y>=25&&y<95&&(x>=24&&x<48||x>=72&&x<96);
   image.data[(120*y+x)*4+3]=frame||edge>=20&&mark!==cut?255:0;
  }
  const [seal]=O.detectSeals(image);
  assert.equal(seal.layout,'side');
  assert.equal(seal.intaglio,cut);
  const parts=O.traceForms(seal);
  assert.deepEqual(parts.map(p=>p.box),[[62,15,86,85],[14,15,38,85]]);
  assert.equal(O.compose(seal,parts,['甲','乙']).state.borderKind,'double');
 });
 test('a round '+(cut?'field':'frame')+' keeps its shape without leaking into forms',()=>{
  const image=fixture();
  for(let y=0;y<120;y++)for(let x=0;x<120;x++){
   const radius=Math.hypot(x-59.5,y-59.5);
   const mark=y>=34&&y<86&&(x>=36&&x<48||x>=72&&x<84);
   image.data[(120*y+x)*4+3]=radius<50&&(cut?!mark:radius>=47||mark)?255:0;
  }
  const [seal]=O.detectSeals(image);
  assert.equal(seal.layout,'side');
  assert.equal(seal.intaglio,cut);
  const parts=O.traceForms(seal);
  assert.deepEqual(parts.map(p=>p.box),[[62,24,74,76],[26,24,38,76]]);
  assert.equal(O.compose(seal,parts,['甲','乙']).state.shape,'circle');
 });
}
