'use strict';
const assert=require('node:assert/strict');
const L=require('../web/legacy-source');
assert.throws(()=>L.validate({kind:'source',id:'unknown'},'王','balanced'), /UNBUNDLED_HISTORICAL_SOURCE/);
const A=require('../web/source-forms');
assert.equal(typeof A.importPack,'function');
