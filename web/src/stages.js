// Browser copy of stages.py. Settings: curriculum_stages.json.
import config from './curriculum_stages.json';
export const CONFIG=config,STAGES=config.stages,STAGE_KEYS=STAGES.map(s=>s.key);
export const isStage=mode=>STAGE_KEYS.includes(mode);
const byKey=Object.fromEntries(STAGES.map(s=>[s.key,s])),clip=(x,l,h)=>Math.max(l,Math.min(h,x));
const START_RADIUS=.18,OPPONENT_RADIUS=.38,AWAY=[3,3,0];
export const stageSeconds=key=>byKey[key].seconds,passRate=key=>byKey[key].pass_rate??config.pass_rate;
// Learner pose and opponent pose for one drill.
export function place(key,rng){
 const s=byKey[key],yaw=rng.uniform(-Math.PI,Math.PI),spot=()=>{const r=START_RADIUS*Math.sqrt(rng.next()),a=rng.uniform(-Math.PI,Math.PI);return [r*Math.cos(a),r*Math.sin(a)]};
 if(!s.bearing_deg)return [[...spot(),yaw],AWAY];
 for(;;){
  const me=spot(),side=s.side||(rng.next()<.5?1:-1),aim=yaw+side*rng.uniform(...s.bearing_deg)*Math.PI/180,d=rng.uniform(...(s.distance_m||config.distance_m)),x=me[0]+d*Math.cos(aim),y=me[1]+d*Math.sin(aim);
  // The ramming robot starts pointed at the learner; a standing one faces anywhere.
  if(Math.hypot(x,y)<=OPPONENT_RADIUS)return [[...me,yaw],[x,y,key==='bump'?aim+Math.PI:rng.uniform(-Math.PI,Math.PI)]]
 }
}
// Drives at the learner, pushes for a moment and backs off; stops after a few hits.
export class Ram{
 constructor(rng){this.speed=rng.uniform(...config.ram.speed);this.pushing=this.backing=0;this.hits=config.ram.hits}
 act(pose,target,contact){
  if(this.backing>0){this.backing--;return [-.5,-.5]}
  if(this.hits===0)return [0,0];
  if(contact&&++this.pushing>=config.ram.push_steps){this.pushing=0;this.hits--;this.backing=config.ram.back_steps}
  const e=Math.atan2(target[1]-pose[1],target[0]-pose[0])-pose[2],turn=.6*clip(1.5*Math.atan2(Math.sin(e),Math.cos(e)),-1,1),v=this.speed*Math.max(0,Math.cos(e));
  return [clip(v-turn,-1,1),clip(v+turn,-1,1)]
 }
}
// Checks the pass marks (one per stage) and the share of full matches in main training.
export function courseSettings(c={}){
 const rates={};for(const s of STAGES){const v=Number(c.passRates?.[s.key]??passRate(s.key));if(!(v>=.05&&v<=1))throw Error('Pass mark must be between 5 and 100%');rates[s.key]=v}
 const share=Number(c.matchShare??config.match_share);if(!(share>=0&&share<=1))throw Error('Full matches must be between 0 and 100%');
 return {passRates:rates,matchShare:share}
}
const share=a=>a.length?a.filter(Boolean).length/a.length:0,add=(a,x)=>[...(a||[]),Boolean(x)].slice(-config.window);
// Moves on once the learner passes enough of its last drills in the current stage. After the
// last stage comes main training: every try is a random stage, or for matchShare of them a full match.
export class StageCurriculum{
 constructor(saved={},settings=courseSettings()){
  const i=Number(saved.index),list=a=>Array.isArray(a)?a.map(Boolean).slice(-config.window):[];
  this.index=Number.isInteger(i)?clip(i,0,STAGE_KEYS.length):0;this.recent=list(saved.recent);this.passed=Array.isArray(saved.passed)?saved.passed.slice(0,this.index):[];
  this.main=Object.fromEntries([...STAGE_KEYS,'match'].map(k=>[k,list(saved.main?.[k])]));this.settings=settings
 }
 get finished(){return this.index>=STAGE_KEYS.length}
 get rate(){return share(this.recent)}
 pick(rng){
  const any=n=>STAGE_KEYS[Math.floor(rng.next()*n)];
  if(this.finished)return rng.next()<this.settings.matchShare?'match':any(STAGE_KEYS.length);
  return this.index&&rng.next()<config.review?any(this.index):STAGE_KEYS[this.index]
 }
 // True when this result completes the current stage.
 record(key,passed){
  if(this.finished){this.main[key]=add(this.main[key],passed);return false}
  if(key!==STAGE_KEYS[this.index])return false;
  this.recent=add(this.recent,passed);
  if(this.recent.length<config.window||this.rate<this.settings.passRates[key]-1e-9)return false;
  this.passed[this.index]=this.rate;this.index++;this.recent=[];return true
 }
 state(){return {index:this.index,recent:this.recent,passed:this.passed,main:this.main}}
 summary(){return {index:this.index,rate:this.rate,tries:this.recent.length,passed:this.passed,main:Object.fromEntries(Object.entries(this.main).map(([k,a])=>[k,{rate:share(a),tries:a.length}]))}}
}
