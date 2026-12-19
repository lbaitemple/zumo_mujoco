import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
const temp=await fs.mkdtemp(path.join(os.tmpdir(),'zumo-browser-test-'));
import {build} from 'esbuild';
await build({entryPoints:['src/worker.js'],bundle:true,platform:'node',target:'node22',format:'esm',packages:'external',outfile:'.smoke-worker.mjs',plugins:[{name:'assets',setup(b){
 b.onResolve({filter:/\?(raw|url)$/},args=>({path:args.path,namespace:'asset'}));
 b.onLoad({filter:/.*/,namespace:'asset'},async args=>{
 const file=args.path.split('?')[0],resolved=file==='@mujoco/mujoco/mujoco.wasm'?path.resolve('node_modules/@mujoco/mujoco/mujoco.wasm'):path.resolve('src',file);
 const value=args.path.endsWith('?raw')?await fs.readFile(resolved,'utf8'):resolved;return {contents:'export default '+JSON.stringify(value),loader:'js'}
 });
}}]});
const nativeFetch=globalThis.fetch;
globalThis.fetch=async url=>typeof url==='string'&&url.startsWith('/')?new Response(await fs.readFile(url)):nativeFetch(url);
globalThis.onmessage=null;
let messages=[],waiters=[];
globalThis.postMessage=m=>{messages.push(m);if(m.type!=='frame'&&m.type!=='stats')console.log(m.type,JSON.stringify(m).slice(0,400));if(m.type==='stats')console.log('stats',m.steps,m.bestRate,m.actorLoss);for(let i=waiters.length-1;i>=0;i--)if(waiters[i].f(m)){waiters[i].r(m);waiters.splice(i,1)}};
const waitFor=f=>new Promise(r=>{let m=messages.find(f);if(m)r(m);else waiters.push({f,r})});
const waitIdle=async m=>{messages=[];await globalThis.onmessage({data:m});if(messages.some(x=>x.type==='error'))throw Error(messages.find(x=>x.type==='error').text);return messages};
await import('./.smoke-worker.mjs');await waitFor(x=>x.type==='ready');
const weights=JSON.parse(await fs.readFile('src/rewards.json')).default,config={weights,opponent:'idle',target:.9,budget:64,envs:2,rollout:32,epochs:1,lr:.00015,validationTrials:2,validationEvery:1,stopAtTarget:false,backend:'cpu',policy:'latest',trials:4,seed:490000};
await waitIdle({type:'step',config});let res=await waitIdle({type:'train',config});if(!res.some(x=>x.type==='stats'&&x.steps===64))throw Error('Training did not commit 64 steps');
res=await waitIdle({type:'test',config:{...config,opponent:'random'}});if(!res.some(x=>x.type==='testResult'&&x.result.trials===4))throw Error('Test did not complete');
res=await waitIdle({type:'download',kind:'latest'});await fs.writeFile(path.join(temp,'zumo_browser_actor.npz'),res.find(x=>x.type==='download').data);
res=await waitIdle({type:'download',kind:'json'});const data=res.find(x=>x.type==='download').data;await fs.writeFile(path.join(temp,'zumo_browser_checkpoint.json'),data);
await waitIdle({type:'load',name:'checkpoint.json',data:new TextEncoder().encode(data)});
console.log('SMOKE PASSED. Checkpoints:',temp);
await fs.unlink('.smoke-worker.mjs');
