// Curriculum rules, start positions, and drills replayed against the Python simulator.
import fs from 'node:fs/promises';import path from 'node:path';import assert from 'node:assert/strict';import {build} from 'esbuild';
const out='.stage-test.mjs';await fs.writeFile('.stage-entry.js',"export * from './src/physics.js';export * from './src/stages.js';");
await build({entryPoints:['.stage-entry.js'],bundle:true,platform:'node',target:'node22',format:'esm',packages:'external',outfile:out,plugins:[{name:'assets',setup(b){
 b.onResolve({filter:/\?(raw|url)$/},a=>({path:a.path,namespace:'asset'}));
 b.onLoad({filter:/.*/,namespace:'asset'},async a=>({contents:'export default '+JSON.stringify(a.path.endsWith('?raw')?await fs.readFile(path.resolve('src',a.path.split('?')[0]),'utf8'):path.resolve('node_modules/@mujoco/mujoco/mujoco.wasm')),loader:'js'}));
}}]});
const M=await import('../'+out),{RNG,place,StageCurriculum,STAGE_KEYS,CONFIG,initPhysics,Arena}=M,rng=new RNG(8);
for(const key of STAGE_KEYS)for(let n=0;n<500;n++){
 const [me,other]=place(key,rng),e=Math.atan2(other[1]-me[1],other[0]-me[0])-me[2],b=Math.atan2(Math.sin(e),Math.cos(e))*180/Math.PI;
 assert(Math.hypot(me[0],me[1])<.2);if(key!=='none')assert(Math.hypot(other[0],other[1])<.4);
 assert({none:true,front:Math.abs(b)<=45.01,left:b>44.9&&b<135.1,right:b<-44.9&&b>-135.1,bump:Math.abs(b)>59.9}[key],key+' '+b)
}
const c=new StageCurriculum(),n=CONFIG.window;
for(let i=0;i<n-1;i++)assert(!c.record('none',true));assert(!c.record('bump',true));assert(c.record('none',true));assert.equal(c.index,1);
for(let i=0;i<n;i++)assert(!c.record('front',i<CONFIG.pass_rate*n-1));
const picks=Array.from({length:3000},()=>c.pick(rng));assert.deepEqual([...new Set(picks)].sort(),['front','none']);assert(Math.abs(picks.filter(k=>k==='none').length/3000-CONFIG.review)<.04);
assert.deepEqual(new StageCurriculum(c.state()).state(),c.state());assert.equal(new StageCurriculum({index:99}).index,5);assert.equal(new StageCurriculum({index:'x'}).index,0);
const core=await initPhysics(),weights=JSON.parse(await fs.readFile('src/rewards.json')).default,drills=JSON.parse(await fs.readFile('test/stage-fixtures.json'));let steps=0;
for(const d of drills){
 const a=new Arena(core,1,false);a.reset(false,null,0,{stage:d.stage,learner:d.learner});
 d.poses.forEach((p,i)=>{a.d.qpos[a.q[i][0]]=p[0]-a.base[i][0];a.d.qpos[a.q[i][1]]=p[1]-a.base[i][1];a.d.qpos[a.q[i][2]]=p[2]});a.clock=d.clock;a.startYaw=d.poses[d.learner][2];if(a.ram)a.ram.speed=d.speed;a.m.mj_forward(a.model,a.d);
 for(const s of d.steps){const u=[[1,1],[1,1]];u[d.learner]=s.action;const r=a.step(u,weights);steps++;
  r.p.flat().forEach((v,i)=>assert(Math.abs(v-s.poses.flat()[i])<.02,d.stage+' pose'));r.obs[d.learner].forEach((v,i)=>{if(i<3||i>8)assert(Math.abs(v-s.obs[i])<.08,d.stage+' input '+i)});assert(Math.abs(r.rewards[d.learner]-s.reward)<.01,d.stage+' reward '+r.rewards[d.learner]+' '+s.reward)}
}
await fs.unlink(out);await fs.unlink('.stage-entry.js');console.log('Stages passed: start positions, moving on, and '+steps+' drill steps matching Python.');process.exit(0);
