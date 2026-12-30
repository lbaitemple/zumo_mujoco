import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {proximity,OBS_ORDER,OBS_DIM} from '../src/proximity.js';
const fixtures=JSON.parse(await fs.readFile(new URL('./proximity-fixtures.json',import.meta.url)));
for(const row of fixtures){
 const v=proximity(row.observer,row.target);
 assert.equal(v.length,6);
 for(let i=0;i<6;i++){assert(Math.abs(v[i]-row.expected[i])<1e-6);assert(v[i]>=0&&v[i]<=1);assert(Math.abs(v[i]*6-Math.round(v[i]*6))<1e-6)}
}
assert.equal(OBS_ORDER.length,9);assert.equal(OBS_DIM,9);
console.log('Nine inputs: '+fixtures.length+' browser/native geometry parity cases, normalized counts, order.');
