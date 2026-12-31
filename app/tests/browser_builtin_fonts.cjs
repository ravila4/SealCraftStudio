'use strict';
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const {chromium} = require('playwright-core');

const port = Number(process.argv[2] || process.env.SEALCRAFT_TEST_PORT);
assert(port > 0, 'Supply a local Studio port');
let browser;
before(async () => {
  browser = await chromium.launch({
    executablePath: process.env.SEALCRAFT_BROWSER_EXECUTABLE ||
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
  });
});
after(() => browser.close());

async function studio(t) {
  const page = await browser.newPage({viewport: {width: 1240, height: 920}, acceptDownloads: true});
  t.after(() => page.close());
  await page.goto('http://127.0.0.1:' + port + '/');
  await page.waitForSelector('#art svg');
  return page;
}

async function readDownload(page, selector) {
  const [download] = await Promise.all([page.waitForEvent('download'), page.click(selector)]);
  return fs.readFile(await download.path(), 'utf8');
}

test('Kaiyuan is available as a built-in font with source-attributed variants', async t => {
  const page = await studio(t);
  await page.click('#advanced');
  await page.waitForSelector('[data-font-family=kaiyuan]:enabled');
  assert.match(await page.locator('[data-font-family=sealsans]').innerText(), /2\/2/);
  const tile = page.locator('[data-font-family=kaiyuan]');
  assert.match(await tile.innerText(), /Kaiyuan Small Seal/);
  assert.match(await tile.innerText(), /2\/2/);
  await tile.click();
  await page.waitForFunction(() => s.fontChoice?.key === 'kaiyuan' && s.positions.every(q => q.glyph));
  await page.locator('#positions [data-pos]').first().click();
  assert.equal(await page.locator('#altForms [data-font-choice]').count(), 2);
  const references = await page.evaluate(() => s.positions.map(q => G.find(g => g.id === q.glyph).provenance));
  for (const ref of references) {
    assert.equal(ref.bundledKey, 'kaiyuan');
    assert.equal(ref.route, 'mapped');
    assert.equal(ref.licenseNotice, 'LICENSE-OFL-Kaiyuan.txt');
    assert.equal(ref.historicalAttestation, false);
    assert.match(ref.sourcePage, /97433695858330ec9fdb7de9c4604da2f635eba6/);
  }
  // Save the nondefault 王 variant so the reopen check also tests scalar identity.
  await page.locator('#altForms [data-font-choice]').last().click();
  await page.click('#fileTrigger');
  const design = await readDownload(page, '#designSave');
  await page.click('#exportOpen');
  const svg = await readDownload(page, '#artExport');
  assert.match(svg, /LICENSE-OFL-Kaiyuan.txt/);
  assert.match(svg, /97433695858330ec9fdb7de9c4604da2f635eba6/);
  const fresh = await studio(t);
  await fresh.locator('#designInput').setInputFiles({
    name: 'kaiyuan.sealcraft.json', mimeType: 'application/json', buffer: Buffer.from(design)
  });
  await fresh.click('#designApply');
  await fresh.waitForFunction(() => s.fontChoice?.key === 'kaiyuan' && s.positions.every(q => q.glyph));
  assert(await fresh.isHidden('#pendingBar'));
  await fresh.click('#exportOpen');
  assert.equal(await readDownload(fresh, '#artExport'), svg);
  await fresh.click('#exportClose');

  // New inscription characters are loaded while the selected family stays active.
  await fresh.fill('#text','李白');
  await fresh.click('#inscriptionApply');
  if(await fresh.isVisible('#matchDialog'))await fresh.click('#matchApply');
  await fresh.waitForFunction(() => S.inscriptionText(s) === '李白' && s.positions.every(q => q.glyph));
  assert(await fresh.evaluate(() => s.positions.every(q => G.find(g => g.id === q.glyph).provenance.bundledKey === 'kaiyuan')));
});

for(const [key,label,inscription,notice] of [
  ['jingfeng','Jingfeng Zhongshan','中山王印','LICENSE-OFL-Jingfeng.txt'],
  ['chongxi','Chongxi Small Seal','王安之印','LICENSE-CC-BY-ND-Chongxi.txt']
]){
  test(key+' is selectable with complete coverage and automatic reopening', async t=>{
    const page=await studio(t);
    await page.fill('#text',inscription);
    await page.click('#inscriptionApply');
    await page.waitForFunction(text=>S.inscriptionText(s)===text,inscription);
    await page.click('#advanced');
    const tile=page.locator('[data-font-family='+key+']');
    await tile.waitFor({timeout:8000});
    assert.match(await tile.innerText(),new RegExp(label));
    assert.match(await tile.innerText(),/4\/4/);
    await tile.click();
    await page.waitForFunction(k=>s.fontChoice?.key===k&&s.positions.every(q=>q.glyph),key);
    assert(await page.evaluate(k=>s.positions.every(q=>G.find(g=>g.id===q.glyph).provenance.bundledKey===k),key));
    await page.click('#fileTrigger');
    const design=await readDownload(page,'#designSave');
    await page.click('#exportOpen');
    const svg=await readDownload(page,'#artExport');
    assert(svg.includes(notice));
    const fresh=await studio(t);
    await fresh.locator('#designInput').setInputFiles({
      name:key+'.sealcraft.json',mimeType:'application/json',buffer:Buffer.from(design)
    });
    await fresh.click('#designApply');
    await fresh.waitForFunction(k=>s.fontChoice?.key===k&&s.positions.every(q=>q.glyph),key);
    assert(await fresh.isHidden('#pendingBar'));
    await fresh.click('#exportOpen');
    assert.equal(await readDownload(fresh,'#artExport'),svg);
  });
}
