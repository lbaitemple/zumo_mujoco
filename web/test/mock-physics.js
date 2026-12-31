// Integration-test double. Not included in the production simulator.
export {CONTROL_DT,MATCH_SECONDS,HORIZON} from '../src/match.js';
export const clip=(x,l,h)=>Math.max(l,Math.min(h,x));
export class RNG{
 constructor(seed){this.state=(Number(seed)>>>0)||12345}
 next(){let t=this.state=(this.state+0x6D2B79F5)>>>0;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return ((t^(t>>>14))>>>0)/4294967296}
 uniform(a,b){return a+(b-a)*this.next()}
 normal(){return Math.sqrt(-2*Math.log(Math.max(1e-12,this.next())))*Math.cos(2*Math.PI*this.next())}
}
export async function initPhysics(){return {}}
export function opponent(){return [0,0]}
export const pickOpponent=mode=>mode;
export class Arena{
 constructor(core,seed){this.rng=new RNG(seed);this.reset()}
 reset(easy=false,seed=null,weight=null,drill=null){this.done=false;this.t=0;this.limit=1500;this.seed=seed;this.drill=drill;return this.obs=Array.from({length:2},()=>Array(14).fill(.2))}
 poses(){return [[0,0,0],[.2,0,3.14]]}
 global(i,obs,d){return Array(14+d).fill(.2)}
 step(applied,w){
  const lost=globalThis.mockHalfLost&&(globalThis.mockTries=(globalThis.mockTries||0)+1)%2;const k=this.seed===null?-1:this.seed-1000000000,n=k<0?0:k%500,round=k<0?-1:Math.floor(k/500);
  // 450 pass, 449 fail; next block fails; then 450, 451, 460 pass.
  const counts=[450,449,449,450,451,460],wins=counts[round]??500,side=n%2;
  this.done=true;this.t=1;
  return {t:1,done:true,p:this.poses(),obs:this.obs,applied,rewards:[1,-1],terms:[{},{}],contact:true,winner:k<0&&this.drill?(lost?1-this.drill.learner:this.drill.learner):n<wins?side:1-side}
 }
 dispose(){}
}
