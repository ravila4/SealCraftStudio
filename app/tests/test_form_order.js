'use strict';
const assert=require('node:assert/strict');
const order=require('../web/form-order');
assert.deepEqual(order([[0,0],[1,1],[0,.1],null,[.95,1]]),[0,2,4,1,3]);
assert.deepEqual(order([null,null]),[0,1]);
assert.deepEqual(order([null,[.1],[.2],null]),[1,2,0,3]);
assert.deepEqual(order([]),[]);
const all=order([[0],[0],[1],[1],null]);
assert.deepEqual([...all].sort((a,b)=>a-b),[0,1,2,3,4]);
