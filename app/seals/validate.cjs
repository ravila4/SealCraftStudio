'use strict';
const Design = require('../web/design-file');
const SourceForms = require('../web/source-forms');
const LegacySource = require('../web/legacy-source');
const registry = [];
const raw = require('node:fs').readFileSync(0, 'utf8');
const doc = JSON.parse(raw);
if (doc.version !== Design.VERSION || doc.format !== 'SealCraft-design') process.exit(1);
const state = Design.decode(raw);
LegacySource.restore(state, registry);
SourceForms.restoreDesign(state, registry);
if (process.argv[2] === "--artwork") {
  process.stdout.write(require("./artwork.cjs")(state, registry, process.argv[3]));
} else process.stdout.write(JSON.stringify(state.whole
  ? {shape: 'whole', inscription: ''}
  : {shape: state.shape, inscription: state.inscriptionText}));
