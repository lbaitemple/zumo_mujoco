import loadMujoco from '@mujoco/mujoco';
import wasmURL from '@mujoco/mujoco/mujoco.wasm?url';
import xml from './sumo.xml?raw';
import {proximity} from './proximity.js';
import {RADIUS as R,LINES,floorBrightness} from './ring.js';
const TAU=2*Math.PI, MAX=.30, HALF=.0425, MOTOR_GAIN=8; // see environment.py
import {HORIZON,WEIGHT_DIFFERENCE} from "./match.js";
export {CONTROL_DT,MATCH_SECONDS,HORIZON} from "./match.js";
export const clip=(x,l,h)=>Math.max(l,Math.min(h,x));
export class RNG{
  constructor(seed){this.state=(Number(seed)>>>0)||12345}
  next(){let t=this.state=(this.state+0x6D2B79F5)>>>0;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296}
  uniform(a,b){return a+(b-a)*this.next()}
  normal(){return Math.sqrt(-2*Math.log(Math.max(1e-12,this.next())))*Math.cos(TAU*this.next())}
}
export async function initPhysics(){
  const m=await loadMujoco({locateFile:(path)=>path.endsWith('.wasm')?wasmURL:path});
  const model=m.MjModel.from_xml_string(xml);
  if(model.nq!==6||model.nv!==6)throw Error('Unexpected Zumo model state layout');
  // One MuJoCo model serves every arena, so each arena sets its own weights before stepping.
  const ids=['A','B'].map(n=>m.mj_name2id(model,m.mjtObj.mjOBJ_BODY.value,n));
  return {m,model,mass:ids.map(id=>model.body_mass[id]),inertia:ids.map(id=>[0,1,2].map(k=>model.body_inertia[id*3+k]))};
}
const floorOffsets=[[.050,.035],[.053,0],[.050,-.035]];
const radius=p=>Math.hypot(p[0],p[1]);
const dist=p=>Math.hypot(p[1][0]-p[0][0],p[1][1]-p[0][1]);
const mean=a=>(a[0]+a[1])*.5;
const floor=(p,brown)=>floorOffsets.map(([dx,dy])=>floorBrightness(p[0]+dx*Math.cos(p[2])-dy*Math.sin(p[2]),p[1]+dx*Math.sin(p[2])+dy*Math.cos(p[2]),brown));
function shield(a,f){a=a.map(x=>clip(x,-1,1));return Math.max(...f)>.65&&mean(a)>0?[-.45,-.45]:a}
const MIXED=['random','idle','forward','rule'];
// 'mixed' picks one opponent for a whole match.
export const pickOpponent=(mode,rng)=>mode==='mixed'?MIXED[Math.floor(rng.next()*MIXED.length)]:mode;
export function opponent(mode,o,rng,actorFn){
 if(mode==='idle')return [0,0];if(mode==='forward')return [.8,.8];if(mode==='random')return [rng.uniform(-1,1),rng.uniform(-1,1)];if(mode==='policy')return actorFn(o);
 const [l,c,r,ll,lr,fl,fr,rl,rr]=o,pl=Math.max(ll,lr,fl),pf=Math.max(fl,fr),pr=Math.max(rl,rr,fr);
 if(c>.60||(l>.60&&r>.60))return [-.65,-.65];if(l>.60)return [.5,-.4];if(r>.60)return [-.4,.5];
 if(Math.max(pl,pf,pr)<.04)return [.35,-.35];const diff=clip(pl-pr,-1,1),v=.25+.7*pf;return [clip(v-.7*diff,-1,1),clip(v+.7*diff,-1,1)]
}
export function rewardTerms(old,p,a,contact,w,i,weight=0){
 const j=1-i, facing=(x)=>Math.cos(Math.atan2(x[j][1]-x[i][1],x[j][0]-x[i][0])-x[i][2]);
 const f=facing(old), progress=radius(p[j])-radius(old[j]), pushing=contact&&mean(a[i])>.15&&f>.3;
 const terms={time:weight<0?0:-w.time_penalty,heading:w.heading*(facing(p)-f),approach:w.approach*(dist(old)-dist(p))*Math.max(.15,(f+1)*.5),push:pushing?w.push*progress:0,contact:pushing?w.contact_bonus:0,stalemate:pushing&&progress<.001?-w.stall_penalty:0,boundary:-w.boundary_progress*(Math.max(0,radius(p[i])-.30)-Math.max(0,radius(old[i])-.30)),edge:-(radius(p[i])>.40?w.edge_penalty:0),turn:-w.turn_penalty*Math.abs(a[i][0]-a[i][1]),terminal:0,clip_adjustment:0};
 return terms;
}
export class Arena{
 constructor(core,seed,randomize=true){
  this.m=core.m;this.model=core.model;this.core=core;this.d=new this.m.MjData(core.model);this.rng=new RNG(seed);this.randomize=randomize;
  this.gid=new this.m.IntBuffer(1);this.normal=new this.m.DoubleBuffer(3);
  this.ids=['A','B'].map(n=>this.m.mj_name2id(this.model,this.m.mjtObj.mjOBJ_BODY.value,n));this.base=this.ids.map(id=>[this.model.body_pos[id*3],this.model.body_pos[id*3+1]]);
  this.q=['A','B'].map(n=>['x','y','yaw'].map(j=>this.model.jnt_qposadr[this.m.mj_name2id(this.model,this.m.mjtObj.mjOBJ_JOINT.value,n+'_'+j)]));
  this.v=['A','B'].map(n=>['x','y','yaw'].map(j=>this.model.jnt_dofadr[this.m.mj_name2id(this.model,this.m.mjtObj.mjOBJ_JOINT.value,n+'_'+j)]));
  this.reset();
 }
 // weight: robot A compared with B, +1 heavier, 0 equal, -1 lighter, null random.
 reset(easy=false,seed=null,weight=null){
  if(seed!==null)this.rng=new RNG(seed);
  this.m.mj_resetData(this.model,this.d);const q=this.d.qpos,direction=this.rng.uniform(-Math.PI,Math.PI),vx=Math.cos(direction),vy=Math.sin(direction);
  const pos=[this.rng.uniform(.14,.22),-this.rng.uniform(.14,.22)],spread=easy?0.18:Math.PI;
  for(let i=0;i<2;i++){q[this.q[i][0]]=vx*pos[i]-this.base[i][0];q[this.q[i][1]]=vy*pos[i]-this.base[i][1];q[this.q[i][2]]=direction+(i===0?Math.PI:0)+this.rng.uniform(-spread,spread)}
  this.prev=[[0,0],[0,0]];this.applied=[[0,0],[0,0]];this.t=0;this.done=false;
  this.gain=[0,1].map(()=>[0,1].map(()=>this.randomize?this.rng.uniform(.85,1.15):1));
  this.traction=[0,1].map(()=>this.randomize?this.rng.uniform(.8,1.2):1);
  this.latency=[0,1].map(()=>this.randomize&&this.rng.next()<.12);
  // How bright brown looks to an IR floor sensor varies with paint and light.
  const [dim,bright]=LINES.brightness_range;this.brown=this.randomize?this.rng.uniform(dim,bright):(dim+bright)/2;
  const [least,most]=WEIGHT_DIFFERENCE,drawn=this.randomize?Math.floor(this.rng.next()*3)-1:0,difference=this.randomize?this.rng.uniform(least,most):(least+most)/2,category=weight??drawn;
  this.weight=[category,0-category];this.ratio=this.weight.map(x=>1+x*difference/2);this.setMass();
  this.m.mj_forward(this.model,this.d);return this.observe()
 }
 setMass(){this.ids.forEach((id,i)=>{this.model.body_mass[id]=this.core.mass[i]*this.ratio[i];for(let k=0;k<3;k++)this.model.body_inertia[id*3+k]=this.core.inertia[i][k]*this.ratio[i]})}
 poses(){const q=this.d.qpos;return [0,1].map(i=>[q[this.q[i][0]]+this.base[i][0],q[this.q[i][1]]+this.base[i][1],q[this.q[i][2]]])}
 velocities(){const q=this.d.qvel;return [0,1].map(i=>this.v[i].map(j=>q[j]))}
 observe(){
  const poses=this.poses();
  return poses.map((pose,i)=>{
   const flo=floor(pose,this.brown),prox=proximity(pose,poses[1-i]);
   return flo.map(x=>this.randomize?clip(x+.015*this.rng.normal(),0,1):x).concat(prox,[1-this.t/HORIZON,this.weight[i]])
  })
 }
 global(i,obs,inDim){const ps=this.poses(),vs=this.velocities(),g=[];for(const j of [i,1-i]){const p=ps[j],v=vs[j];g.push(p[0]/R,p[1]/R,Math.cos(p[2]),Math.sin(p[2]),v[0]/MAX,v[1]/MAX,v[2]/6)}return g.map(x=>clip(x,-5,5)).concat(obs[i].slice(0,inDim))}
 hasContact(){
  if(this.d.ncon===0)return false;const cs=this.d.contact,gb=this.model.geom_bodyid;let hit=false;
  for(let i=0;i<this.d.ncon;i++){const c=cs.get(i);if(c){const g1=gb[c.geom1],g2=gb[c.geom2];hit=hit||((g1===this.ids[0]&&g2===this.ids[1])||(g1===this.ids[1]&&g2===this.ids[0]));c.delete()}if(hit)break}cs.delete();return hit
 }
 step(actions,w){
  if(this.done)throw Error('Reset terminal arena first');
  this.setMass();
  const old=this.poses();const delayed=actions.map((a,i)=>this.latency[i]?this.prev[i]:a);this.prev=actions.map(a=>a.map(x=>clip(x,-1,1)));
  const applied=this.applied=delayed.map((a,i)=>shield(a,floor(old[i],this.brown)));let exits=[false,false],contact=false;
  for(let k=0;k<20;k++){
   const p=this.poses(),v=this.velocities(),f=this.d.xfrc_applied;
   for(let i=0;i<2;i++){const c=Math.cos(p[i][2]),s=Math.sin(p[i][2]),fwd=v[i][0]*c+v[i][1]*s,side=-v[i][0]*s+v[i][1]*c,wz=v[i][2],tr=this.traction[i]*this.ratio[i],l=clip(MOTOR_GAIN*(MAX*applied[i][0]*this.gain[i][0]-(fwd-HALF*wz)),-1.1*tr,1.1*tr),r=clip(MOTOR_GAIN*(MAX*applied[i][1]*this.gain[i][1]-(fwd+HALF*wz)),-1.1*tr,1.1*tr),sideways=clip(-4*side,-1.6*tr,1.6*tr),n=this.ids[i]*6;f[n]=(l+r)*c-sideways*s;f[n+1]=(l+r)*s+sideways*c;f[n+2]=f[n+3]=f[n+4]=0;f[n+5]=HALF*(r-l)}
   this.m.mj_step(this.model,this.d);contact=contact||this.hasContact();exits=this.poses().map(p=>radius(p)>=R);if(exits.some(Boolean))break
  }
  this.m.mj_forward(this.model,this.d);const p=this.poses();this.t++;const timeout=!exits.some(Boolean)&&this.t>=HORIZON;this.done=exits.some(Boolean)||timeout;
  let winner=exits[0]!==exits[1]?(exits[0]?1:0):null;
  // Only the lighter robot wins on time. Equal weights draw.
  if(timeout&&this.weight[0])winner=this.weight[0]<0?0:1;
  const terms=[0,1].map(i=>rewardTerms(old,p,applied,contact,w,i,this.weight[i]));
  let rewards=terms.map(t=>{const raw=Object.values(t).reduce((a,b)=>a+b,0),reward=clip(raw,-1,1);t.clip_adjustment=reward-raw;return reward});
  if(exits.some(Boolean)){rewards=[0,1].map(i=>winner===null?-w.draw_penalty:winner===i?w.win_bonus:-w.loss_penalty);for(let i=0;i<2;i++){for(let k in terms[i])terms[i][k]=0;terms[i].terminal=rewards[i]}}
  else if(this.done){for(let i=0;i<2;i++){const end=winner===null?-w.draw_penalty:winner===i?w.win_bonus:-w.loss_penalty;rewards[i]+=end;terms[i].terminal=end}}
  const obs=this.observe();return {obs,rewards,terms,done:this.done,winner,timeout,contact,p,applied,t:this.t}
 }
 dispose(){this.gid.delete();this.normal.delete();this.d.delete()}
}
