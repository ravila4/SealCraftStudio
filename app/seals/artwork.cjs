// Restore the same bundled outlines used by Studio before exporting the saved revision.
const fs = require('node:fs');
const {execFileSync} = require('node:child_process');
const {join} = require('node:path');
const {createHash} = require('node:crypto');
const Design = require('../web/design-file');
const Fonts = require('../web/font-route');
const Creator = require('../web/creator');
require('../web/sealie-manifest');
require('../web/offline-font');
require('../web/unicode-notice');
require('../web/starter-outlines');

function tuple(cp) {
  const loader = globalThis.SealCraftOfflineFont;
  const key = loader.shardKeyForScalar(cp);
  if (!loader.getCachedSealieShard(key)) require('../web/sealie-shards/' + key + '.js');
  return loader.getCachedSealieShard(key)[cp.toString(16).toUpperCase()];
}

function bundled(key, scalars, python) {
  const sha256 = Fonts.BUNDLED_HASHES[key];
  if (key === 'sealsans' || key === 'kaiyuan') {
    const name = key === 'sealsans' ? 'SealSans-Regular_v1.otf' : SealCraftKaiyuanManifest.filename;
    const bytes = fs.readFileSync(join(__dirname, '../assets', name));
    const reply = execFileSync(python, ['-B', join(__dirname, '../cff_outline.py'), scalars.join(',')],
      {input:bytes, timeout:5000, maxBuffer:8*1024*1024});
    return Fonts.loadCff(JSON.parse(reply), {name,size:bytes.length,sha256,bundledDefault:true}, scalars);
  }
  const [payload, manifest] = {
    wenkai:['font', SealCraftFontManifest], lxgwseal:['lxgw-seal', SealCraftLxgwSealManifest],
    cns:['cns', SealCraftCnsManifest], jingfeng:['jingfeng', SealCraftJingfengManifest],
    chongxi:['chongxi', SealCraftChongxiManifest]
  }[key];
  const chunks = [];
  globalThis.__sealLibOfflineFontChunk = data => chunks.push(Buffer.from(data,'base64'));
  require('../web/' + payload + '-payload.js');
  const bytes = Buffer.concat(chunks);
  if (createHash('sha256').update(bytes).digest('hex') !== sha256) throw Error('Font changed');
  return Fonts.load(bytes, {name:manifest.filename,size:bytes.length,sha256,bundledDefault:true});
}

module.exports = function artwork(state, registry, python) {
  Fonts.hydrateStarter(SealCraftStarterOutlines, registry);
  Design.restoreSealieFromShards(state, tuple, registry, SealCraftSealieManifest);
  for (const key of Design.neededBundledFonts(state)) {
    const refs = state.positions.map(p=>p.pendingFont)
      .filter(r=>r?.bundled && r.file.sha256===Fonts.BUNDLED_HASHES[key]);
    if (refs.length && key !== 'sealie')
      Design.restoreFont(state, bundled(key, refs.map(r=>r.scalar), python), registry);
  }
  return Creator.artworkSVG(state, registry);
};
