'use strict';
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const playwright = require('playwright-core');

let browser;
before(async () => {
  browser = await playwright[process.env.SEALCRAFT_BROWSER || 'chromium'].launch({
    executablePath: process.env.SEALCRAFT_BROWSER_EXECUTABLE
  });
});
after(() => browser.close());

async function studio(t) {
  const page = await browser.newPage({viewport: {width: 390, height: 844}, hasTouch: true});
  t.after(() => page.close());
  page.setDefaultTimeout(2500);
  await page.goto(pathToFileURL(path.join(__dirname, '../web/index.html')).href);
  await page.waitForSelector('#art svg');
  return page;
}

test('the phone opens with ink controls below the preview and Export in the header', async t => {
  const page = await studio(t);
  assert(await page.isVisible('#stylePanel'));
  assert(await page.isVisible('header #exportOpen'));
  assert(await page.isVisible('#global-border'));
  assert(await page.isVisible('#global-weight'));
  assert(await page.evaluate(() => {
    const panel = $('editor').getBoundingClientRect();
    const tabs = $('tabs').getBoundingClientRect();
    return $('art').getBoundingClientRect().bottom <= panel.top &&
      $('global-border').getBoundingClientRect().bottom <= tabs.top && tabs.bottom === innerHeight;
  }));
});

test('resizing the sheet preserves the active tool when the phone rotates', async t => {
  const page = await studio(t);
  await page.tap('[data-tab=finish]');
  const height = async () => (await page.locator('#editor').boundingBox()).height;
  const initial = await height();
  await page.tap('#resizePanel');
  assert(await height() > initial);
  await page.setViewportSize({width: 844, height: 390});
  assert(await page.isHidden('#resizePanel'));
  assert(await page.isVisible('#finishPanel'));
  assert(await page.evaluate(() => $('editor').getBoundingClientRect().left >= $('workspace').getBoundingClientRect().right));
  await page.setViewportSize({width: 390, height: 844});
  await page.tap('#resizePanel');
  assert.equal(await height(), initial);
});

test('dragging the panel handle up or down sets its size', async t => {
  const page = await studio(t);
  const handle = page.locator('#resizePanel');
  const swipe = async distance => {
    const {x, y, width, height} = await handle.boundingBox();
    await page.mouse.move(x + width / 2, y + height / 2);
    await page.mouse.down();
    await page.mouse.move(x + width / 2, y + height / 2 + distance, {steps: 5});
    await page.mouse.up();
  };
  await swipe(-80);
  assert.equal(await handle.getAttribute('aria-pressed'), 'true');
  await swipe(80);
  assert.equal(await handle.getAttribute('aria-pressed'), 'false');
  await handle.press('Enter');
  assert.equal(await handle.getAttribute('aria-pressed'), 'true');
});

test('full preview returns to the selected tool and opens placement on a seal tap', async t => {
  const page = await studio(t);
  await page.tap('[data-tab=layout]');
  await page.tap('#expand');
  assert(await page.isHidden('#tools'));
  await page.keyboard.press('Escape');
  assert(await page.isVisible('#layoutPanel'));
  await page.tap('#expand');
  await page.tap('#art');
  assert(await page.isVisible('#guide'));
  assert(await page.isVisible('#advancedPanel'));
});

test('Move still opens placement after expanding an active character', async t => {
  const page = await studio(t);
  await page.tap('#moveCharacters');
  await page.tap('#expand');
  assert(await page.isHidden('#guide'));
  await page.tap('#moveCharacters');
  assert(await page.isVisible('#guide'));
  assert(await page.isVisible('#advancedPanel'));
});

test('zoom scales the guide with the artwork without editing the design', async t => {
  const page = await studio(t);
  const width = async id => (await page.locator(id).boundingBox()).width;
  const initial = await width('#art');
  await page.selectOption('#zoom', '125');
  await page.tap('#moveCharacters');
  assert(Math.abs(await width('#art') - initial * 1.25) < 1);
  assert.equal(await width('#art'), await width('#guide'));
  assert(await page.isDisabled('#undo'));
  assert(await page.isHidden('#dirtyMark'));
});

test('redo replays one slider gesture and a replacement edit clears it', async t => {
  const page = await studio(t);
  await page.tap('[data-tab=style]');
  await page.locator('#global-weight').evaluate(input => {
    for (const value of ['0.18','0.24']) {
      input.value = value;
      input.dispatchEvent(new Event('input', {bubbles:true}));
    }
    input.dispatchEvent(new Event('change', {bubbles:true}));
  });
  await page.tap('#undo');
  assert.equal(await page.inputValue('#global-weight'), '0.12');
  await page.tap('#redo');
  assert.equal(await page.inputValue('#global-weight'), '0.24');
  await page.tap('#undo');
  await page.tap('[data-polarity=white]');
  assert(await page.isDisabled('#redo'));
});

test('typing a replacement inscription after Undo disables Redo', async t => {
  const page = await studio(t);
  await page.tap('[data-polarity=white]');
  await page.tap('#undo');
  assert(await page.isEnabled('#redo'));
  await page.fill('#text', '清風明月');
  assert(await page.isDisabled('#redo'));
});

test('redoing a file open restores a clean design after a longer inscription', async t => {
  const page = await studio(t);
  const raw = await page.evaluate(() => DesignFile.encode(s,G));
  await page.tap('#examplesOpen');
  await page.tap('[data-sample="清風明月"]');
  await page.waitForFunction(() => S.inscriptionText(s) === '清風明月');
  await page.setInputFiles('#designInput', {name:'short.json',mimeType:'application/json',buffer:Buffer.from(raw)});
  await page.tap('#designApply');
  await page.waitForFunction(() => S.inscriptionText(s) === '王安' && !designIsDirty());
  await page.tap('#undo');
  assert.equal(await page.inputValue('#text'), '清風明月');
  await page.tap('#redo');
  assert.equal(await page.inputValue('#text'), '王安');
  assert(await page.isHidden('#dirtyMark'));
});

test('redo across a new seal restores the correct draft and save baseline', async t => {
  const page = await studio(t);
  await page.fill('#text', '明月');
  await page.tap('#navTrigger');
  await page.tap('#newSeal');
  await page.tap('#newDiscard');
  await page.tap('#undo');
  assert.equal(await page.inputValue('#text'), '明月');
  await page.tap('#redo');
  assert.equal(await page.inputValue('#text'), '王安');
  assert(await page.isHidden('#dirtyMark'));
  await page.tap('#undo');
  assert.equal(await page.inputValue('#text'), '明月');
});

test('ending a signed-in session discards redo into a saved seal', async t => {
  const page = await studio(t);
  await page.evaluate(() => {
    savedSeals.session({sealSession: 'signed-in'});
    openDocument(stateCopy(), {id: 'saved'});
    $('undo').click();
  });
  assert(await page.isEnabled('#redo'));
  await page.evaluate(() => savedSeals.session({sealSession: null}));
  assert(await page.isDisabled('#redo'));
});

test('resetting ink preserves the face and can be undone in one step', async t => {
  const page = await studio(t);
  await page.tap('[data-tab=face]');
  await page.tap('[data-shape=circle]');
  await page.tap('[data-tab=style]');
  await page.tap('[data-polarity=white]');
  await page.tap('[data-preset=sealie-bold]');
  await page.tap('#styleReset');
  assert.deepEqual(await page.evaluate(() => [s.shape, C.polarity(s), s.weight]), ['circle', 'red', .12]);
  await page.tap('#undo');
  assert.deepEqual(await page.evaluate(() => [s.shape, C.polarity(s), s.weight]), ['circle', 'white', .36]);
});

test('a sample applies from its menu without obscuring the preview', async t => {
  const page = await studio(t);
  await page.tap('#examplesOpen');
  await page.tap('[data-sample="李白"]');
  await page.waitForFunction(() => S.inscriptionText(s) === '李白');
  assert(await page.isHidden('#examples'));
});

test('one file menu moves into More on phones and opens the device picker directly', async t => {
  const page = await studio(t);
  for (const width of [390, 1200, 320]) {
    await page.setViewportSize({width, height: 640});
    const phone = width < 960;
    const trigger = phone ? '#navTrigger' : '#fileTrigger';
    await page.locator(phone ? '#navMenu #designOpen' : '#fileMenu #designOpen').waitFor({state:'attached'});
    assert(await page.isHidden('#saveQuick'));
    await page.locator(trigger).press('Enter');
    const items = await page.locator('[popover]:popover-open button:visible').evaluateAll(nodes => nodes.map(b => b.id));
    assert.deepEqual(items, phone
      ? ['newSeal','libraryOpen','sealImportOpen','designOpen','designSave','physicalOrderOpen','language','aboutOpen']
      : ['newSeal','sealImportOpen','designOpen','designSave']);
    const [chooser] = await Promise.all([page.waitForEvent('filechooser'), page.tap('#designOpen')]);
    assert(await page.isHidden('#designDialog'));
    await chooser.setFiles({name:'broken.json',mimeType:'application/json',buffer:Buffer.from('{}')});
    await page.waitForFunction(() => $('designStatus').textContent.length > 0);
    assert(await page.isDisabled('#designApply'));
    await page.keyboard.press('Escape');
    assert(await page.locator(trigger).evaluate(el => document.activeElement === el));
  }
});

test('signed-out New offers a local download before resetting the design', async t => {
  const page = await studio(t);
  await page.tap('[data-polarity=white]');
  await page.tap('#navTrigger');
  await page.tap('#newSeal');
  assert.equal(await page.innerText('#newSave'), 'Download and start new');
  const [file] = await Promise.all([page.waitForEvent('download'), page.tap('#newSave')]);
  assert(file.suggestedFilename().endsWith('.sealcraft.json'));
  assert(await page.evaluate(() => !designIsDirty() && C.polarity(s) === 'red'));
});

async function savedDesign(page) {
  await page.evaluate(() => {
    savedSeals.session({sealSession: 'test'});
    openDocument(stateCopy(), {id:'abc', title:'Spring', description:'Bamboo', status:'finished',
      englishName:'', chineseName:'', revision:1});
    window.posts=[];
    window.fetch=async (path, options) => {
      const body=JSON.parse(options.body);
      posts.push({path,body,key:options.headers['Idempotency-Key']});
      return new Response(JSON.stringify({...body,id:body.revision?'abc':'copy',revision:(body.revision||0)+1}),
        {status:window.saveStatus || 200});
    };
  });
  await page.tap('[data-polarity=white]');
}

test('canceling an overwrite keeps edits and Save as new creates only a copy', async t => {
  const page = await studio(t);
  await savedDesign(page);
  assert.equal(await page.innerText('#activeSeal'), 'Spring');
  await page.tap('#saveQuick');
  assert.match(await page.innerText('#sealHeading'), /Spring/);
  await page.tap('#sealCancel');
  assert(await page.evaluate(() => !posts.length && designIsDirty() && C.polarity(s)==='white'));
  await page.tap('#saveQuick');
  await page.tap('#chooseCopy');
  assert.equal(await page.inputValue('[name=description]'), 'Bamboo');
  await page.fill('[name=title]', 'Summer');
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => savedSeals.current().id === 'copy');
  assert.equal(await page.innerText('#activeSeal'), 'Summer');
  assert.deepEqual(await page.evaluate(() => posts.map(post=>post.path)), ['/seals/']);
});

test('Use as template keeps the seal settings and replaces character placements in a new design', async t => {
  const page = await studio(t);
  await page.evaluate(() => {
    savedSeals.session({sealSession:'test'});
    const template = stateCopy();
    C.setPolarity(template,'white');
    template.positions[0].dx = .2;
    template.wear = .3;
    const row = {id:'abc',title:'Spring',revision:1,shape:'square',status:'finished',
      inscription:'王安',englishName:'',chineseName:'',description:'',updated:Date.now()};
    const document = DesignFile.encode(template,G);
    window.fetch = async path => Response.json(path==='/seals/' ? {items:[row]} : {...row,document});
  });
  await page.tap('#navTrigger');
  await page.tap('#mySeals');
  await page.tap('.saved-card');
  await page.tap('#sealTemplate');
  await page.waitForSelector('#sealDetail',{state:'hidden'});
  assert(await page.evaluate(() => !savedSeals.current() && document.activeElement===$('text') &&
    $('text').selectionStart===0 && $('text').selectionEnd===2));
  assert.equal(await page.innerText('#activeSeal'), 'New seal');
  await page.keyboard.type('王王');
  await page.tap('#inscriptionApply');
  await page.waitForFunction(() => s.inscriptionText==='王王');
  assert(await page.evaluate(() => s.wear===.3 && C.polarity(s)==='white' && s.positions.every(q=>q.dx===0)));
  await page.tap('#saveQuick');
  assert.equal(await page.inputValue('[name=title]'), '王王');
  assert.equal(await page.inputValue('[name=status]'), 'draft');
  await page.tap('#sealCancel');
  await page.tap('#undo');
  assert.equal(await page.inputValue('#text'), '王安');
  await page.tap('#redo');
  assert.equal(await page.inputValue('#text'), '王王');
  await page.evaluate(() => savedSeals.session({}));
  assert(await page.evaluate(() => !history.length && !savedSeals.templateIds() && $('activeSeal').hidden));
});

test('phone Save updates the current seal in place and Save as new creates a separate copy', async t => {
  const page = await studio(t);
  await savedDesign(page);
  assert(await page.isVisible('nav > #saveQuick'));
  assert(await page.isVisible('#saveQuick #dirtyMark'));
  await page.tap('#saveQuick');
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => savedSeals.current().revision === 2);
  assert(await page.isHidden('#sealSave'));
  assert(await page.isHidden('#dirtyMark'));
  assert.deepEqual(await page.evaluate(() => {
    const {path,body} = posts[0];
    return [path,body.status,body.description,body.revision];
  }), ['/seals/abc','finished','Bamboo',1]);
  await page.tap('#navTrigger');
  await page.tap('#saveAsNew');
  assert.equal(await page.inputValue('[name=title]'), 'Spring');
  await page.fill('[name=title]', 'Summer');
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => savedSeals.current().id === 'copy');
  assert.deepEqual(await page.evaluate(() => [posts[1].path, 'revision' in posts[1].body]), ['/seals/',false]);
});

test('a failed Save as new retries the same copy without updating the original', async t => {
  const page = await studio(t);
  await savedDesign(page);
  await page.evaluate(() => {window.saveStatus=503});
  await page.tap('#saveQuick');
  await page.tap('#sealSubmit');
  await page.fill('[name=title]', 'Summer');
  await page.tap('#sealCopy');
  await page.waitForFunction(() => posts.length === 2 && !$('sealSubmit').disabled);
  await page.evaluate(() => {window.saveStatus=200});
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => posts.length === 3);
  const posts = await page.evaluate(() => window.posts);
  assert.deepEqual(posts.map(post => post.path), ['/seals/abc','/seals/','/seals/']);
  assert(posts[1].key);
  assert.equal(posts[2].key, posts[1].key);
  assert.equal(posts[2].body.title, 'Summer');
});

test('account save confirmation floats below the controls and expires after the last save', async t => {
  const page = await studio(t);
  await savedDesign(page);
  for (const viewport of [{width:390,height:844}, {width:1440,height:1000}]) {
    await page.setViewportSize(viewport);
    const art = await page.locator('#art').boundingBox();
    const revision = await page.evaluate(() => savedSeals.current().revision);
    await page.tap('#saveQuick');
    await page.tap('#sealSubmit');
    await page.waitForFunction(previous => savedSeals.current().revision > previous, revision);
    const pill = page.locator('#saveConfirmation');
    await pill.waitFor();
    assert.match(await pill.innerText(), /Saved to My Seals/);
    assert.deepEqual(await page.locator('#art').boundingBox(), art);
    const fields = await page.locator('.fields').boundingBox();
    const box = await pill.boundingBox();
    assert(Math.abs(box.x + box.width/2 - fields.x - fields.width/2) < 1);
    const gap = box.y - fields.y - fields.height;
    assert(gap > 0);
    if (viewport.width === 1440) assert.equal(gap, 24);
    const inkTop = await page.locator('#art svg').first().evaluate(svg =>
      new DOMPoint(0, svg.getBBox().y).matrixTransform(svg.getScreenCTM()).y);
    assert(box.y + box.height <= inkTop);
  }
  await page.locator('#saveConfirmation').waitFor({state:'hidden', timeout:4000});
});

test('adjusting stroke weight clears the account save confirmation', async t => {
  const page = await studio(t);
  await savedDesign(page);
  await page.tap('#saveQuick');
  await page.tap('#sealSubmit');
  await page.waitForSelector('#saveConfirmation');
  await page.locator('#global-weight').press('ArrowRight');
  assert(await page.isVisible('#dirtyMark'));
  assert(await page.isHidden('#saveConfirmation'));
});

test('Save and start new waits for account success and preserves a conflicted design', async t => {
  const page = await studio(t);
  await savedDesign(page);
  await page.setViewportSize({width:320, height:568});
  await page.evaluate(() => {window.saveStatus=409});
  await page.tap('#navTrigger');
  await page.tap('#newSeal');
  await page.tap('#newSave');
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => $('sealFeedback').textContent === tr('sealConflict'));
  assert(await page.evaluate(() => designIsDirty() && savedSeals.current().id === 'abc'));
  assert(await page.evaluate(() => {
    const box=$('sealSave').getBoundingClientRect();
    return $('sealFeedback').getBoundingClientRect().top>=box.top &&
      $('sealCopy').getBoundingClientRect().bottom<=box.bottom;
  }));
  await page.evaluate(() => {window.saveStatus=200});
  await page.tap('#sealCopy');
  await page.waitForFunction(() => !savedSeals.current() && !designIsDirty());
  await page.tap('#undo');
  assert.equal(await page.evaluate(() => savedSeals.current().id), 'copy');
});

test('canceling a first save cancels New without leaving a pending reset', async t => {
  const page = await studio(t);
  await savedDesign(page);
  await page.setViewportSize({width:320, height:568});
  await page.evaluate(() => savedSeals.restore(null));
  await page.tap('#navTrigger');
  await page.tap('#newSeal');
  await page.tap('#newSave');
  assert(await page.evaluate(() => $('sealSubmit').getBoundingClientRect().bottom <=
    $('sealSave').getBoundingClientRect().bottom));
  await page.tap('#sealCancel');
  assert(await page.evaluate(() => designIsDirty() && !posts.length));
  await page.tap('#saveQuick');
  await page.tap('#sealSubmit');
  await page.waitForFunction(() => !!savedSeals.current());
  assert.equal(await page.evaluate(() => C.polarity(s)), 'white');
});

test('a new inscription or document clears the previous save message', async t => {
  const page = await studio(t);
  await page.tap('#navTrigger');
  await page.tap('#designSave');
  assert(await page.isVisible('#saveQuickStatus'));
  await page.evaluate(() => openDocument(stateCopy(), null));
  assert(await page.isHidden('#saveQuickStatus'));
  await page.tap('#navTrigger');
  await page.tap('#designSave');
  await page.fill('#text', '大吉');
  assert(await page.isHidden('#saveQuickStatus'));
});
