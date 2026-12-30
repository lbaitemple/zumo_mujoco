import fs from 'node:fs';import assert from 'node:assert/strict';import {floorBrightness} from '../src/ring.js';
const rows=JSON.parse(fs.readFileSync(new URL('./ring-fixtures.json',import.meta.url)));
for(const {xy,brown,expected} of rows)assert(Math.abs(floorBrightness(xy[0],xy[1],brown)-expected)<1e-9,JSON.stringify({xy,expected}));
console.log('Ring markings: '+rows.length+' browser/Python points match.');
