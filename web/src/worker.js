import {initPhysics,Arena,RNG,opponent,clip} from './physics.js';
import {readNPZ,writeNPZ,clone,randomNet,toJSON,fromJSON,forward,act,sample,selectBackend,PPO} from './policy.js';
import {policyBundle} from './export.js';
import seedURL from './seed.npz?url';
import profiles from './rewards.json';
const send=(type,data={})=>postMessage({type,...data}), yieldNow=()=>new Promise(r=>setTimeout(r,0)), delay=ms=>new Promise(r=>setTimeout(r,ms));
let core,seedActor,actor,critic,best=null,bestRate=-1,bestKey='',optimizer=null,backend='cpu',busy='loading',abort=false;
let tested=null;
let steps=0,updates=0,episodes=0,history=[],recent=[],validation=null,preview,previewObs,previewReturn=0,previewContact=false,trainedWeights=JSON.stringify(profiles.default),settings={weights:{...profiles.default},opponent:'random',target:.9};
const rng=new RNG(31221),makeCritic=()=>randomNet([14+actor.dims[0],64,64,1],rng);
function report(extra={}){send('stats',{steps,updates,episodes,dims:actor.dims,bestRate,validation,history,recent:counts(recent),backend,...extra})}
function counts(a){return {wins:a.filter(x=>x==='win').length,losses:a.filter(x=>x==='loss').length,draws:a.filter(x=>x==='draw').length}}
function result(w,side){return w===null?'draw':w===side?'win':'loss'}
function command(o,i,mode,r){return opponent(mode,o[i].slice(0,actor.dims[0]),r,()=>act(seedActor,o[i].slice(0,seedActor.dims[0])))}
function actions(a,o,side,mode,r){const out=[];out[side]=a;out[1-side]=command(o,1-side,mode,r);return out}
function status(text){send('status',{text,busy})}
function setBusy(b,text){busy=b;abort=false;status(text)}
function resetPreview(){previewObs=preview.reset();previewReturn=0;previewContact=false;send('frame',{p:preview.poses(),obs:previewObs[0],applied:[[0,0],[0,0]],t:0,terms:{},reward:0,total:0,contact:false,side:0,done:false})}
function show(r,side,total,contact){send('frame',{p:r.p,obs:r.obs[side],applied:r.applied,t:r.t,terms:r.terms[side],reward:r.rewards[side],total,contact,side,done:r.done,result:r.done?result(r.winner,side):null})}
function previewStep(){if(preview.done)resetPreview();const r=preview.step(actions(act(actor,previewObs[0].slice(0,actor.dims[0])),previewObs,0,settings.opponent,preview.rng),settings.weights);previewObs=r.obs;previewReturn+=r.rewards[0];previewContact||=r.contact;show(r,0,previewReturn,previewContact);return r.done}
function getConfig(c){const w={};for(const k in profiles.default){const n=Number(c.weights?.[k]);if(!Number.isFinite(n)||n<0||n>(["win_bonus","loss_penalty","draw_penalty"].includes(k)?1000:100))throw Error('Invalid reward: '+k);w[k]=n}let o=c.opponent;if(!['random','forward','idle','rule','policy'].includes(o))throw Error('Invalid opponent');const target=Number(c.target);if(!(target>0&&target<=1))throw Error('Target must be between 0 and 100%');return {...settings,...c,weights:w,opponent:o,target}}
function apply(c){settings=getConfig(c)}
function disposeOpt(){optimizer?.dispose();optimizer=null}
function resetBest(){best=null;bestRate=-1;bestKey='';validation=null;history=[]}
async function evaluate(a,mode,trials,seed,w,label,display=false){
 const arena=new Arena(core,seed);let wins=0,losses=0,draws=0,contacts=0,returns=0;
 try{for(let n=0;n<trials&&!abort;n++){
  const side=n%2,rng=new RNG(seed+1000000+n);let obs=arena.reset(false,seed+n),r,ret=0,hit=false;
  while(!arena.done&&!abort){r=arena.step(actions(act(a,obs[side].slice(0,a.dims[0])),obs,side,mode,rng),w);obs=r.obs;ret+=r.rewards[side];hit||=r.contact;if(display&&n===0&&r.t%4===0)show(r,side,ret,hit);if(r.t%24===0)await yieldNow()}
  if(abort)break;const s=result(r.winner,side);if(s==='win')wins++;else if(s==='loss')losses++;else draws++;contacts+=Number(hit);returns+=ret;
  if(display){show(r,side,ret,hit);send('testProgress',{done:n+1,trials})}
  else if((n+1)%4===0)status('Validation '+(n+1)+' / '+trials);
  await yieldNow()
 }
 }finally{arena.dispose()}
 let n=wins+losses+draws;const p=n?wins/n:0,z=1.96,den=1+z*z/Math.max(1,n),center=(p+z*z/(2*Math.max(1,n)))/den,half=z*Math.sqrt((p*(1-p)+z*z/(4*Math.max(1,n)))/Math.max(1,n))/den;
 return {label,opponent:mode,wins,losses,draws,trials:n,requested:trials,winRate:p,contactRate:n?contacts/n:0,meanReturn:n?returns/n:0,ci:[Math.max(0,center-half),Math.min(1,center+half)],seed,complete:n===trials}
}
async function validate(cfg){
 validation=await evaluate(actor,cfg.opponent,cfg.validationTrials,90000,cfg.weights,'Validation');
 if(validation.complete){if(validation.winRate>bestRate){bestRate=validation.winRate;best=clone(actor)}history.push({steps,rate:validation.winRate,best:bestRate});history=history.slice(-100)}
 report();return validation.complete&&validation.winRate>=cfg.target
}
function number(v,min,max,name,whole=true){v=Number(v);if(!Number.isFinite(v)||v<min||v>max||(whole&&!Number.isInteger(v)))throw Error('Invalid '+name);return v}
async function train(c){
 const cfg=getConfig(c);const budget=number(c.budget,32,1000000,'transitions'),envs=number(c.envs,1,16,'arenas'),rollout=number(c.rollout,16,256,'rollout'),epochs=number(c.epochs,1,10,'epochs'),lr=number(c.lr,.000001,.03,'learning rate',false);
 cfg.validationTrials=number(c.validationTrials,2,200,'validation trials');cfg.validationEvery=number(c.validationEvery,1,100,'validation interval');
 const key=JSON.stringify([cfg.weights,cfg.opponent,cfg.validationTrials]);
 if(trainedWeights!==JSON.stringify(cfg.weights)){critic=makeCritic();disposeOpt();send('notice',{text:'Reward changed: kept actor, reset critic and Adam.'})}if(bestKey!==key){resetBest();bestKey=key}
 trainedWeights=JSON.stringify(cfg.weights);apply(cfg);setBusy('train','Selecting PPO compute backend…');
 let arenas=[];
 try{
  if(!optimizer||optimizer.lr!==lr||cfg.backend!==backend&&cfg.backend!=='auto'){disposeOpt();backend=await selectBackend(cfg.backend);optimizer=new PPO(actor,critic,lr)}
  report();let targetReached=await validate(cfg);
  if(abort)return;
  if(targetReached&&cfg.stopAtTarget){status('Validation target reached; run independent test.');return}
  for(let i=0;i<envs;i++){const ar=new Arena(core,Math.floor(rng.next()*2e9));arenas.push({ar,obs:ar.reset(),side:i%2,ret:0,contact:false})}
  let start=steps,started=performance.now(),lastVal=updates;const d=actor.dims[0],gd=critic.dims[0];
  while(steps-start<budget&&!abort){
   const tmax=Math.min(rollout,Math.floor((budget-(steps-start))/envs));if(tmax===0)break;
   const n=tmax*envs,x=new Float32Array(n*d),g=new Float32Array(n*gd),z=new Float32Array(n*2),lp=new Float32Array(n),adv=new Float32Array(n),ret=new Float32Array(n),rewards=new Float32Array(n),values=new Float32Array(n),done=new Uint8Array(n);
   for(let t=0;t<tmax&&!abort;t++){for(let i=0;i<envs;i++){const e=arenas[i],k=t*envs+i,o=e.obs[e.side].slice(0,d),global=e.ar.global(e.side,e.obs,d),s=sample(actor,o,rng);
    x.set(o,k*d);g.set(global,k*gd);z.set(s.z,k*2);lp[k]=s.lp;values[k]=forward(critic,global)[0];
    const r=e.ar.step(actions(s.a,e.obs,e.side,cfg.opponent,rng),cfg.weights);rewards[k]=r.rewards[e.side];done[k]=Number(r.done);e.ret+=rewards[k];e.contact||=r.contact;e.obs=r.obs;
    if(i===0&&t%8===0)show(r,e.side,e.ret,e.contact);
    if(r.done){recent.push(result(r.winner,e.side));recent=recent.slice(-100);episodes++;e.side=1-e.side;e.obs=e.ar.reset();e.ret=0;e.contact=false}
   }
   if(t%8===0)await yieldNow()
   }
   if(abort)break;
   for(let i=0;i<envs;i++){const e=arenas[i];let next=forward(critic,e.ar.global(e.side,e.obs,d))[0],gae=0;for(let t=tmax-1;t>=0;t--){const k=t*envs+i,mask=1-done[k];gae=rewards[k]+.99*next*mask-values[k]+.99*.95*mask*gae;adv[k]=gae;ret[k]=gae+values[k];next=values[k]}}
   const mean=adv.reduce((a,b)=>a+b,0)/n,sd=Math.sqrt(adv.reduce((a,b)=>a+(b-mean)**2,0)/n)+1e-8;for(let i=0;i<n;i++)adv[i]=(adv[i]-mean)/sd;
   const res=await optimizer.update({x,g,z,lp,adv,ret},epochs,Math.min(128,n),rng);actor=res.actor;critic=res.critic;steps+=n;updates++;
   status('PPO update '+updates+' · '+(steps-start).toLocaleString()+' / '+budget.toLocaleString()+' transitions');
   report({actorLoss:res.actorLoss,criticLoss:res.criticLoss,speed:(steps-start)*1000/(performance.now()-started),runSteps:steps-start,budget});
   if(!abort&&(updates-lastVal>=cfg.validationEvery||steps-start>=budget-envs+1)){targetReached=await validate(cfg);lastVal=updates;if(targetReached&&cfg.stopAtTarget)break}
   await yieldNow()
  }
  if(!abort&&lastVal!==updates)await validate(cfg);
  if(!abort)send('notice',{text:bestRate>=cfg.target?'Validation target reached. Verify using unseen test seeds.':'Training budget complete. Validation target not met.'})
 }catch(e){disposeOpt();throw e}finally{arenas.forEach(x=>x.ar.dispose())}
}
async function download(kind,cfg){
 if(kind==='tested'){if(!tested)throw Error('Complete an independent test first.');send('download',{name:'zumo_policy_export.zip',mime:'application/zip',data:policyBundle(tested.actor,tested.result,tested.target,tested.weights)});return}
 if(kind==='best'&&!best)throw Error('No completed validation yet. Train first.');
 if(kind==='json'){const current=cfg?getConfig(cfg):settings;const saved={format:'zumo-browser-ppo-v1',actor:toJSON(actor),critic:toJSON(critic),best:best?toJSON(best):null,bestRate,bestKey,steps,updates,episodes,trainedWeights:JSON.parse(trainedWeights),weights:current.weights,opponent:current.opponent,target:current.target,history,ui:Object.fromEntries(['backend','budget','envs','rollout','epochs','lr','validationTrials','validationEvery','trials','seed','policy','stopAtTarget'].filter(k=>current[k]!==undefined).map(k=>[k,current[k]]))};send('download',{name:'zumo_checkpoint.json',mime:'application/json',data:JSON.stringify(saved)})}
 else send('download',{name:kind==='best'?'champion.npz':'latest.npz',mime:'application/octet-stream',data:writeNPZ(kind==='best'?best:actor)})
}
async function loadCheckpoint(data,name){
 let newA,newC,newBest=null,s=null;if(name.toLowerCase().endsWith('.npz')){newA=readNPZ(data);newC=randomNet([14+newA.dims[0],64,64,1],rng)}
 else{s=JSON.parse(new TextDecoder().decode(data));if(s.format!=='zumo-browser-ppo-v1')throw Error('Not a Zumo browser checkpoint');newA=fromJSON(s.actor,true);newC=fromJSON(s.critic,false);if(newC.dims[0]!==14+newA.dims[0])throw Error('Critic input mismatch');if(s.best)newBest=fromJSON(s.best,true);if(newBest&&newBest.dims.join(',')!==newA.dims.join(','))throw Error('Best actor mismatch');settings=getConfig({weights:s.weights,opponent:s.opponent,target:s.target})}
 disposeOpt();trainedWeights=JSON.stringify(s?.trainedWeights||settings.weights);actor=newA;critic=newC;steps=s?number(s.steps,0,1e12,'steps'):0;updates=s?number(s.updates,0,1e12,'updates'):0;episodes=s?number(s.episodes,0,1e12,'episodes'):0;recent=[];resetBest();if(s&&newBest){best=newBest;bestRate=number(s.bestRate,0,1,'best rate',false);bestKey=String(s.bestKey);history=Array.isArray(s.history)?s.history.filter(x=>Number.isFinite(x.steps)&&Number.isFinite(x.rate)&&Number.isFinite(x.best)).slice(-100):[]}
 send('config',{weights:settings.weights,opponent:settings.opponent,target:settings.target,ui:s?.ui});resetPreview();report();send('loaded',{name});send('notice',{text:'Checkpoint loaded. Adam starts fresh.'})
}
onmessage=async({data:m})=>{
 if(m.type==='pause'){abort=true;return}
 if(busy!=='idle'){send('notice',{text:'Pause the current operation first.'});return}
 try{
  if(m.type==='train')await train(m.config);
  else if(m.type==='test'){apply(m.config);const chosen=m.config.policy==='best'&&best?best:actor;const label=chosen===best?'Best validation actor':'Latest actor';const trials=number(m.config.trials,1,1000,'test trials'),seed=number(m.config.seed,0,2e9,'seed');if(seed<90000+200&&seed+trials>90000)throw Error('Test seeds overlap validation seeds; choose a different test seed');setBusy('test','Running independent test…');const r=await evaluate(chosen,settings.opponent,trials,seed,settings.weights,label,true);if(r.complete)tested={actor:clone(chosen),result:r,target:settings.target,weights:{...settings.weights}};send('testResult',{result:r,target:settings.target,hasTested:!!tested})}
  else if(m.type==='play'){apply(m.config);setBusy('play','Playing deterministic policy…');while(!abort){if(previewStep())break;await delay(100/(m.speed||1))}}
  else if(m.type==='step'){apply(m.config);previewStep()}
  else if(m.type==='reset'){resetPreview()}
  else if(m.type==='download')await download(m.kind,m.config);
  else if(m.type==='load')await loadCheckpoint(m.data,m.name);
  else if(m.type==='restart'){disposeOpt();trainedWeights=JSON.stringify(settings.weights);actor=clone(seedActor);critic=makeCritic();steps=updates=episodes=0;recent=[];resetBest();resetPreview();report();send('loaded',{name:'Bundled seed policy'})}
 }catch(e){send('error',{text:e.message||String(e)})}
 finally{busy='idle';status(abort?'Paused · committed weights retained':'Ready');abort=false}
};
(async()=>{try{status('Loading MuJoCo WebAssembly and seed policy…');core=await initPhysics();seedActor=readNPZ(await (await fetch(seedURL)).arrayBuffer());actor=clone(seedActor);critic=makeCritic();preview=new Arena(core,12345);resetPreview();busy='idle';send('ready');status('Ready · MuJoCo physics loaded');report()}catch(e){send('error',{text:'Initialization: '+(e.message||e)});busy='failed';status('Initialization failed')}})();
