'use strict';
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {chromium} = require('playwright-core');
let browser;
before(async () => {
  browser = await chromium.launch({
    executablePath: process.env.SEALCRAFT_BROWSER_EXECUTABLE ||
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
  });
});
after(() => browser.close());

async function studio(t, text) {
  const page = await browser.newPage();
  t.after(() => page.close());
  page.setDefaultTimeout(8000);
  await page.goto('http://127.0.0.1:' + process.argv[2]);
  await page.click('#advanced');
  await page.fill('#text', text);
  await page.press('#text', 'Enter');
  await page.waitForFunction(value => s.inscriptionText === value, text);
  await page.waitForSelector('[data-font-family=wenkai]');
  return page;
}

async function roundTrip(page) {
  const before = await page.evaluate(() => C.artworkSVG(s,G,false,'test'));
  const design = await page.evaluate(() => DesignFile.encode(s,G));
  await page.locator('#designInput').setInputFiles({
    name:'fallback.sealcraft.json', mimeType:'application/json', buffer:Buffer.from(design)
  });
  await page.click('#designApply');
  await page.waitForSelector('#designDialog',{state:'hidden'});
  assert.equal(await page.evaluate(() => C.artworkSVG(s,G,false,'test')), before);
  assert.match(before, /data-character="乐" data-resolved-character="樂"/);
}

test('each family prefers its own exact glyph before falling back', async t => {
  const page = await studio(t,'乐');
  assert.equal(await page.evaluate(() => g()?.character), '樂');
  assert.match(await page.innerText('#selected'), /樂/);
  for (const key of ['sealie','cns','sealsans','kaiyuan','chongxi','jingfeng','wenkai']) {
    const tile = page.locator('[data-font-family='+key+']');
    assert.match(await tile.innerText(), /1\/1/);
    await tile.click();
    await page.waitForFunction(k => s.fontChoice?.key === k, key);
    assert.equal(await page.evaluate(() => g().character), ['wenkai','jingfeng'].includes(key)?'乐':'樂');
    assert.equal(await page.inputValue('#text'),'乐');
    if (key==='sealie'||key==='sealsans') await roundTrip(page);
  }
});

test('phrase context orders alternative readings per occurrence', async t => {
  const page = await studio(t,'头发发樂');
  assert.deepEqual(await page.evaluate(() => s.positions.map(q=>G.find(x=>x.id===q.glyph)?.character)),['頭','髮','發','樂']);
  await page.locator('#positions button').nth(1).click();
  await page.locator('#altForms button').filter({hasText:'發'}).first().click();
  assert.equal(await page.evaluate(() => g().character),'發');
  await page.click('#undo');
  assert.equal(await page.evaluate(() => g().character),'髮');
});

test('historical fallback applies to the selected position', {skip:!process.env.SEALCRAFT_DATA_ROOT}, async t => {
  const page = await studio(t,'乐安');
  await page.locator('#positions button').first().click();
  await page.click('#makerResults [data-library-use="0"]');
  await page.waitForFunction(() => g()?.sourceRecord?.character==='樂');
  assert.equal(await page.inputValue('#text'),'乐安');
  await roundTrip(page);
});

test('editing the phrase refreshes automatic choices', async t => {
  const page = await studio(t,'发');
  assert.equal(await page.evaluate(() => g().character),'發');
  await page.fill('#text','头发');
  await page.press('#text','Enter');
  await page.waitForFunction(() => s.inscriptionText==='头发');
  assert.equal(await page.evaluate(() => G.find(x=>x.id===s.positions[1].glyph)?.character),'髮');
});
