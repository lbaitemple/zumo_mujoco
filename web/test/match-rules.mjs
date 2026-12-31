// Real MuJoCo check of the timeout rules, the two match inputs and robot weights.
import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';import {build} from 'esbuild';
const out='.match-rules-physics.mjs';
await build({entryPoints:['src/physics.js'],bundle:true,platform:'node',target:'node22',format:'esm',packages:'external',outfile:out,plugins:[{name:'assets',setup(b){
 b.onResolve({filter:/\?(raw|url)$/},a=>({path:a.path,namespace:'asset'}));
 b.onLoad({filter:/.*/,namespace:'asset'},async a=>({contents:'export default '+JSON.stringify(a.path.endsWith('?raw')?await fs.readFile(path.resolve('src',a.path.split('?')[0]),'utf8'):path.resolve('node_modules/@mujoco/mujoco/mujoco.wasm')),loader:'js'}));
}}]});
const {initPhysics,Arena,HORIZON}=await import('../'+out),core=await initPhysics(),w=JSON.parse(await fs.readFile('src/rewards.json')).default,still=[[0,0],[0,0]],near=(x,y)=>assert(Math.abs(x-y)<1e-3,x+' != '+y);
const runOut=weight=>{const a=new Arena(core,4,false);a.reset(false,null,weight);a.t=HORIZON-1;const r=a.step(still,w);assert(r.done&&r.timeout);return r};
let r=runOut(-1);assert.equal(r.winner,0);near(r.rewards[0],w.win_bonus);near(r.rewards[1],-w.loss_penalty-w.time_penalty);
assert.equal(runOut(1).winner,1);r=runOut(0);assert.equal(r.winner,null);near(r.rewards[0],-w.draw_penalty-w.time_penalty);
// Arenas share one MuJoCo model, so step two with opposite weights in turn: neither may leak into the other.
const a=new Arena(core,1,false),b=new Arena(core,1,false),middle=e=>(e.poses()[0][0]+e.poses()[1][0])/2;
for(const [e,weight] of [[a,1],[b,-1]]){e.reset(false,null,weight);[[-.06,0],[.06,Math.PI]].forEach(([x,yaw],i)=>{e.d.qpos[e.q[i][0]]=x-e.base[i][0];e.d.qpos[e.q[i][1]]=-e.base[i][1];e.d.qpos[e.q[i][2]]=yaw})}
for(let k=0;k<30;k++)for(const e of [a,b])if(!e.done)e.step([[1,1],[1,1]],w);
assert(middle(a)>.02&&middle(b)<-.02,'heavier robot must win a straight shove');
assert.deepEqual(a.reset(false,3,1).map(o=>o.slice(9,11)),[[1,1],[1,-1]]);
await fs.unlink(out);console.log('Match rules passed: lighter wins on time, equal draws, heavier wins a straight shove.');
