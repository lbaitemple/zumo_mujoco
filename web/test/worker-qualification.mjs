import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {build} from 'esbuild';
const out='.qualification-worker.mjs';
await build({entryPoints:['src/worker.js'],bundle:true,platform:'node',target:'node22',format:'esm',packages:'external',outfile:out,plugins:[{name:'mock',setup(b){
 b.onResolve({filter:/^\.\/physics\.js$/},()=>({path:path.resolve('test/mock-physics.js')}));
 b.onResolve({filter:/\?url$/},args=>({path:args.path,namespace:'asset'}));
 b.onLoad({filter:/.*/,namespace:'asset'},args=>({contents:'export default '+JSON.stringify(path.resolve('src',args.path.split('?')[0])),loader:'js'}));
}}]});
const nativeFetch=globalThis.fetch;
globalThis.fetch=async url=>typeof url==='string'&&url.startsWith('/')?new Response(await fs.readFile(url)):nativeFetch(url);
globalThis.onmessage=null;
let all=[],ready;
const initialized=new Promise(resolve=>ready=resolve);
globalThis.postMessage=m=>{if(m.type==='ready')ready();if(['stats','validationEnd','notice','error','download','testResult'].includes(m.type))all.push(m)};
await import('../'+out);await initialized;
const weights=JSON.parse(await fs.readFile('src/rewards.json')).default;
const config={weights,opponent:'random',target:.9,budget:32,envs:2,rollout:16,epochs:1,lr:.00015,validationTrials:20,validationEvery:1,backend:'cpu',policy:'best',trials:4,seed:590000};
await globalThis.onmessage({data:{type:'train',config}});
assert.equal(all.filter(x=>x.type==='error').length,0,JSON.stringify(all.filter(x=>x.type==='error')));
const stats=all.filter(x=>x.type==='stats').at(-1);
assert.deepEqual(stats.history.map(x=>x.wins),[450,449,449,450,451,460]);
assert.deepEqual(stats.history.map(x=>x.streak),[1,0,0,1,2,3]);
assert.deepEqual(stats.history.map(x=>x.steps),[0,0,32,64,64,64]);
assert.equal(stats.qualification.length,3);
assert.equal(stats.steps,64);assert(all.some(x=>x.type==='notice'&&x.text.includes('Continuing PPO training block 2')));
await globalThis.onmessage({data:{type:'download',kind:'best',config}});
assert.equal(all.filter(x=>x.type==='download').at(-1).name,'champion.npz');
await globalThis.onmessage({data:{type:'download',kind:'best',config:{...config,target:.95}}});
assert.equal(all.filter(x=>x.type==='download').at(-1).name,'best.npz');
await globalThis.onmessage({data:{type:'test',config:{...config,seed:1000000000}}});
assert(all.filter(x=>x.type==='error').at(-1).text.includes('overlap'));
// Curriculum: six stages in order, no 500-match rounds until all are passed, progress saved in the checkpoint.
all=[];await globalThis.onmessage({data:{type:'restart'}});
await globalThis.onmessage({data:{type:'train',config:{...config,opponent:'stages',budget:4096,rollout:64,validationEvery:100}}});
assert.equal(all.filter(x=>x.type==='error').length,0,JSON.stringify(all.filter(x=>x.type==='error')));
const passed=all.filter(x=>x.type==='notice'&&/^Stage \d passed/.test(x.text)).map(x=>Number(x.text[6]));assert.deepEqual(passed,[1,2,3,4,5,6]);
const finished=all.findIndex(x=>x.type==='notice'&&x.text.includes('All six stages passed')),checked=all.findIndex(x=>x.type==='validationEnd');assert(checked>finished);
{const {byStage,trials}=all[checked].result,drills=Object.values(byStage).reduce((a,s)=>a+s.trials,0);assert.equal(trials,500);assert(drills>200&&drills<300)}{const c=all.filter(x=>x.type==='stats').at(-1).course;assert.equal(c.index,6);assert(c.main.match.tries>0&&c.main.bump.tries>0)}
// Marks can be lowered while training runs: at 50% wins nothing passes until the new marks arrive.
await globalThis.onmessage({data:{type:'restart'}});all=[];globalThis.mockHalfLost=true;let lowered=-1;const relay=globalThis.postMessage;
globalThis.postMessage=m=>{relay(m);if(lowered<0&&m.type==='stats'&&m.course.tries===100){lowered=all.length;globalThis.onmessage({data:{type:'course',passRates:Object.fromEntries(['none','front','left','right','bump','fight'].map(k=>[k,.4])),matchShare:0}})}};
await globalThis.onmessage({data:{type:'train',config:{...config,opponent:'stages',budget:4096,rollout:64,validationEvery:100}}});
globalThis.postMessage=relay;globalThis.mockHalfLost=false;
const firstPass=all.findIndex(x=>x.type==='notice'&&x.text.startsWith('Stage 1 passed'));assert(lowered>0&&firstPass>=lowered,'passed before the marks were lowered');
{const c=all.filter(x=>x.type==='stats').at(-1).course;assert.equal(c.index,6);assert.equal(c.main.match.tries,0)}
await globalThis.onmessage({data:{type:'train',config:{...config,opponent:'stages',passRates:{none:7}}}});assert(all.at(-1).type!=='stats'||all.some(x=>x.type==='error'&&x.text.includes('Pass mark')));

await globalThis.onmessage({data:{type:'download',kind:'json',config:{...config,opponent:'stages'}}});
const saved=all.filter(x=>x.type==='download').at(-1).data;assert.equal(JSON.parse(saved).course.index,6);
// The stage 6 opponent is the network as it was after stage 5: saved, and no longer the one in training.
{const {actor,rival}=JSON.parse(saved);assert(rival&&JSON.stringify(rival)!==JSON.stringify(actor))}
assert(all.some(x=>x.type==='notice'&&x.text.includes('against a copy of this network')));
await globalThis.onmessage({data:{type:'restart'}});assert.equal(all.filter(x=>x.type==='stats').at(-1).course.index,0);
await globalThis.onmessage({data:{type:'load',name:'x.json',data:new TextEncoder().encode(saved)}});assert.equal(all.filter(x=>x.type==='stats').at(-1).course.index,6);
await fs.unlink(out);
console.log('Worker integration passed (mock match outcomes, real PPO): 500 each, failure reset, auto training beyond budget, same actor three passes, correct export and seed protection; six curriculum stages in order.');
