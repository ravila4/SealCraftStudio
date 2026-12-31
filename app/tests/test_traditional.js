'use strict';
const assert = require('node:assert/strict');
const C = require('../web/creator');
const D = require('../web/design-file');
const R = require('../web/traditional');

assert.deepEqual(R.readings('乐'), ['乐','樂']);
assert.deepEqual(R.readings('后'), ['后','後']);
assert.deepEqual(R.readings('A'), ['A']);
assert.deepEqual(R.preferred(Array.from('头发发展')), Array.from('頭髮發展'));
const design = C.create([], '乐');
const raw = JSON.parse(D.encode(design, []));
raw.state.positions[0].resolved = '王';
assert.throws(() => D.decode(JSON.stringify(raw)), /INVALID_READING/);
