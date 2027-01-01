"""Actual MuJoCo rigid-body contacts, planar differential-track force model."""
from pathlib import Path
import math
import numpy as np
import mujoco
from proximity import proximity, OBS_DIM, SENSOR_VERSION, IMU
from ring import RADIUS, EDGE, LINES, floor_brightness
from reward_config import resolve_reward
from stages import CONFIG as STAGE_CONFIG,STAGES,Ram,place

MODEL=Path(__file__).resolve().parent/"models"/"sumo.xml"
DT=.1
MATCH_SECONDS=150
HORIZON=round(MATCH_SECONDS/DT)
# Heavier robot minus lighter robot, as a fraction of the base weight. Drawn per
# match. web/src/match.js holds the browser copy.
WEIGHT_DIFFERENCE=(.05,.30)
HALF_TRACK=.0425
MAX_SPEED=.30
# N per m/s of track speed error. Strong enough that grip, not the motor, limits a
# shove, as on a real Zumo. A weaker motor would hide any weight advantage.
MOTOR_GAIN=8.
# Robot frame x forward, y left.
PUSH_STEPS=5       # a robot that leaves within 0.5 s of contact was pushed out
FLOOR=np.array([[.050,.035],[.053,0.],[.050,-.035]])

class Sumo:
    def __init__(self,seed=0,randomize=True,extended=False,reward_version="v2",reward_weights=None):
        self.extended=extended
        self.reward_version=reward_version
        self.reward_weights=resolve_reward(reward_weights)
        self.model=mujoco.MjModel.from_xml_path(str(MODEL))
        self.data=mujoco.MjData(self.model)
        self.rng=np.random.default_rng(seed)
        self.randomize=randomize
        self.ids=[mujoco.mj_name2id(self.model,mujoco.mjtObj.mjOBJ_BODY,n) for n in ("A","B")]
        self.geom_owners={i:int(self.model.geom_bodyid[i]) for i in range(self.model.ngeom)}
        self.qidx=np.array([[self.model.jnt_qposadr[mujoco.mj_name2id(self.model,mujoco.mjtObj.mjOBJ_JOINT,k+"_"+j)] for j in ("x","y","yaw")] for k in ("A","B")])
        self.vidx=np.array([[self.model.jnt_dofadr[mujoco.mj_name2id(self.model,mujoco.mjtObj.mjOBJ_JOINT,k+"_"+j)] for j in ("x","y","yaw")] for k in ("A","B")])
        self.base=np.array([self.model.body_pos[b,:2] for b in self.ids])
        self.nstep=round(DT/self.model.opt.timestep)
        self.gains=np.ones((2,2))
        self.traction=np.ones(2)
        self.latency=np.zeros(2,dtype=int)
        self.base_mass=self.model.body_mass[self.ids].copy()
        self.base_inertia=self.model.body_inertia[self.ids].copy()
        self.weight=np.zeros(2,dtype=int);self.weight_ratio=np.ones(2)
        self.brown=float(np.mean(LINES["brightness_range"]))
        self.prev_actions=np.zeros((2,2))
        self.last_applied=np.zeros((2,2))
        self.t=self.clock=0; self.ended=False; self.stage=None
        self.motion=np.zeros((2,3));self.felt=np.zeros((2,3))
        self.reset()

    def reset(self,easy=False,weight=None,stage=None,learner=0):
        """weight: robot A compared with B, +1 heavier, 0 equal, -1 lighter, None random.
        stage: a curriculum drill for robot `learner` instead of a full match (stages.py)."""
        mujoco.mj_resetData(self.model,self.data)
        direction=self.rng.uniform(-np.pi,np.pi)
        vec=np.array([np.cos(direction),np.sin(direction)])
        pos=np.array([vec*self.rng.uniform(.14,.22),-vec*self.rng.uniform(.14,.22)])
        spread=.18 if easy else np.pi
        yaw=np.array([direction+np.pi,direction])+self.rng.uniform(-spread,spread,2)
        self.data.qpos[self.qidx[:,:2]]=pos-self.base
        self.data.qpos[self.qidx[:,2]]=yaw
        self.prev_actions[:]=0.; self.last_applied[:]=0.
        self.t=self.clock=0; self.ended=False; self.stage=None
        self.apart=PUSH_STEPS         # control steps since the robots last touched
        self.felt=np.zeros((2,3))
        self.motion=np.zeros((2,3))   # forward and left acceleration (m/s2), turn rate (rad/s)
        self.gains=self.rng.uniform(.85,1.15,(2,2)) if self.randomize else np.ones((2,2))
        self.traction=self.rng.uniform(.8,1.2,2) if self.randomize else np.ones(2)
        self.latency=(self.rng.random(2)<.12).astype(int) if self.randomize else np.zeros(2,dtype=int)
        # How bright brown looks to an IR floor sensor varies with paint and light.
        self.brown=self.rng.uniform(*LINES["brightness_range"]) if self.randomize else float(np.mean(LINES["brightness_range"]))
        # What is left of the IMU's offset after the robot zeroes it, and its scale error.
        self.imu_offset=self.rng.normal(0,IMU["offset"],(2,3)) if self.randomize else np.zeros((2,3))
        self.imu_gain=self.rng.normal(1,IMU["gain_error"],(2,3)) if self.randomize else np.ones((2,3))
        category=int(self.rng.integers(-1,2)) if self.randomize else 0
        difference=self.rng.uniform(*WEIGHT_DIFFERENCE) if self.randomize else float(np.mean(WEIGHT_DIFFERENCE))
        if weight is not None:category=int(weight)
        self.weight=np.array([category,-category])
        self.weight_ratio=1+self.weight*difference/2
        self.model.body_mass[self.ids]=self.base_mass*self.weight_ratio
        self.model.body_inertia[self.ids]=self.base_inertia*self.weight_ratio[:,None]
        if stage is not None:self.start_drill(stage,learner)
        mujoco.mj_forward(self.model,self.data)
        return self.observations()

    def start_drill(self,stage,learner):
        self.stage=stage;self.learner=int(learner);self.alone=stage=="none"
        poses=np.empty((2,3));poses[learner],poses[1-learner]=place(stage,self.rng)
        self.data.qpos[self.qidx[:,:2]]=poses[:,:2]-self.base
        self.data.qpos[self.qidx[:,2]]=poses[:,2]
        self.limit=round(STAGES[stage]["seconds"]/DT)
        # Drills are short, so start the match clock anywhere: the actor sees every time left.
        self.clock=int(self.rng.integers(HORIZON-self.limit))
        self.start_yaw=poses[learner,2];self.ram=Ram(self.rng) if stage=="bump" else None;self.touched=False

    def poses(self):
        return np.column_stack((self.data.qpos[self.qidx[:,:2]]+self.base,self.data.qpos[self.qidx[:,2]]))

    def raw_floor(self,poses):
        allfloor=[]
        for x,y,a in poses:
            c,s=math.cos(a),math.sin(a)
            xy=FLOOR@np.array([[c,s],[-s,c]])+np.array([x,y])
            # 1=white border, 0=black surface; includes border text and start lines.
            allfloor.append(floor_brightness(xy,self.brown))
        return np.array(allfloor)

    def observations(self):
        poses=self.poses()
        obs=np.column_stack((self.raw_floor(poses),
                             np.stack([proximity(poses[i],poses[1-i]) for i in range(2)])))
        if self.randomize:
            # Floor analog noise; IR counts use six discrete brightness levels.
            obs[:,:3]=np.clip(obs[:,:3]+self.rng.normal(0.,.015,(2,3)),0,1)
        # The robot knows these two without a sensor: its clock and the button pressed.
        obs=np.column_stack((obs,np.full(2,1-(self.clock+self.t)/HORIZON),self.weight,self.imu()))
        return obs.astype(np.float32)

    def imu(self):
        """Average acceleration and turn rate over the last control step, as the robot reads them.
        A push fades out over a few steps instead of vanishing after one: the actor has no memory."""
        motion=self.motion*self.imu_gain+self.imu_offset
        if self.randomize:motion=motion+self.rng.normal(0,IMU["noise"],(2,3))
        self.felt=IMU["memory"]*self.felt+motion
        return np.clip(self.felt/IMU["scale"],-1,1)

    def global_observation(self,i,obs):
        p=self.poses(); v=self.data.qvel[self.vidx]
        vals=[]
        for j in (i,1-i):
            x,y,a=p[j]
            vals.extend([x/RADIUS,y/RADIUS,math.cos(a),math.sin(a),
                         v[j,0]/MAX_SPEED,v[j,1]/MAX_SPEED,v[j,2]/6.])
        return np.concatenate((np.clip(vals,-5,5),obs[i])).astype(np.float32)

    @staticmethod
    def shield(action,floor):
        action=np.clip(np.asarray(action,dtype=float),-1,1)
        if np.max(floor)>.65 and np.mean(action)>0.:
            return np.array([-.45,-.45])
        return action

    def contact(self):
        for c in self.data.contact:
            own1=self.geom_owners[int(c.geom1)]
            own2=self.geom_owners[int(c.geom2)]
            if {own1,own2}==set(self.ids):return True
        return False

    def apply_forces(self,actions):
        p=self.poses();v=self.data.qvel[self.vidx]
        for i,body in enumerate(self.ids):
            a=p[i,2]; c,s=math.cos(a),math.sin(a)
            fwd=v[i,0]*c+v[i,1]*s
            side=-v[i,0]*s+v[i,1]*c; w=v[i,2]
            track_v=np.array([fwd-HALF_TRACK*w,fwd+HALF_TRACK*w])
            target=MAX_SPEED*actions[i]*self.gains[i]
            # Velocity-dependent motor traction and lateral scrub; ground
            # locomotion approximation (contacts between chassis use MuJoCo).
            tr=self.traction[i]*self.weight_ratio[i]  # grip grows with weight
            forces=np.clip(MOTOR_GAIN*(target-track_v),-1.1*tr,1.1*tr)
            thrust=float(np.sum(forces))
            sideways=float(np.clip(-4.0*side,-1.6*tr,1.6*tr))
            torque=HALF_TRACK*(forces[1]-forces[0])
            self.data.xfrc_applied[body]=[thrust*c-sideways*s,thrust*s+sideways*c,0,0,0,torque]

    def step(self,actions):
        if self.ended:raise RuntimeError("reset after terminal match")
        actions=np.asarray(actions,dtype=float)
        if actions.shape!=(2,2) or not np.all(np.isfinite(actions)):raise ValueError("expected finite action (2,2)")
        old=self.poses()
        if self.stage is not None:
            # In a drill the simulator drives the other robot, except in the fight against a network.
            i=self.learner;actions=actions.copy()
            if self.ram:actions[1-i]=self.ram.act(old[1-i],old[i],self.touched)
            elif self.stage!="fight":actions[1-i]=0.
        raw=self.raw_floor(old)
        # Optional one-control-tick delay; shield evaluates current true local
        # floor signal after the delay in this sim, before actuator application.
        delayed=np.where(self.latency[:,None]>0,self.prev_actions,actions)
        self.prev_actions=np.clip(actions,-1,1)
        applied=np.array([self.shield(delayed[i],raw[i]) for i in range(2)])
        self.last_applied=applied.copy()
        contact=False; winner=None; exits=np.zeros(2,dtype=bool)
        gained=np.zeros((2,2));time=self.data.time
        for _ in range(self.nstep):
            self.apply_forces(applied)
            speed=self.data.qvel[self.vidx[:,:2]].copy();yaw=self.data.qpos[self.qidx[:,2]].copy()
            mujoco.mj_step(self.model,self.data)
            dx,dy=(self.data.qvel[self.vidx[:,:2]]-speed).T
            gained+=np.column_stack((dx*np.cos(yaw)+dy*np.sin(yaw),dy*np.cos(yaw)-dx*np.sin(yaw)))
            contact=contact or self.contact()
            exits=np.linalg.norm(self.poses()[:,:2],axis=1)>=RADIUS
            if self.stage is not None and self.alone:exits[1-self.learner]=False
            if np.any(exits):break
        mujoco.mj_forward(self.model,self.data)
        new=self.poses(); self.t+=1
        self.motion=np.column_stack((gained,new[:,2]-old[:,2]))/(self.data.time-time)
        timeout=bool(self.stage is None and not np.any(exits) and self.t>=HORIZON)
        # A drill that runs out is cut short, not lost: trainers bootstrap its value.
        truncated=bool(self.stage is not None and not np.any(exits) and self.t>=self.limit)
        self.ended=bool(np.any(exits) or timeout or truncated); self.touched=contact
        self.apart=0 if contact else self.apart+1
        # Out soon after contact means pushed out; otherwise the robot left by itself.
        left=bool(np.any(exits)); pushed=left and self.apart<PUSH_STEPS
        # Only the lighter robot wins on time. Equal weights draw.
        if timeout and self.weight[0]:winner=0 if self.weight[0]<0 else 1
        # Alone, the learner passes by staying on the ring and looking all the way round.
        # In the fight a lighter robot also passes by lasting: time is on its side.
        if truncated and self.stage=="fight" and self.weight[self.learner]<0:winner=self.learner
        if truncated and self.alone and abs(new[self.learner,2]-self.start_yaw)>=2*np.pi:winner=self.learner
        if np.any(exits):
            if exits[0]!=exits[1]: winner=1 if exits[0] else 0
            if self.reward_version=="v2":
                w=self.reward_weights
                rewards=np.array([w["win_bonus"],-w["loss_penalty"]] if winner==0 else
                                 [-w["loss_penalty"],w["win_bonus"]] if winner==1 else
                                 [-w["draw_penalty"],-w["draw_penalty"]])
            else:
                rewards=np.array([15.,-15.] if winner==0 else [-15.,15.] if winner==1 else [-3.,-3.])
        else:
            if self.reward_version=="v2":
                rewards=self.shaping_v2(old,new,applied,contact,self.reward_weights,self.weight,self.stage is not None and self.alone)
                if self.stage is not None and self.alone:rewards[self.learner]+=self.search_reward(old[self.learner],new[self.learner])
                if timeout:
                    w=self.reward_weights
                    rewards+=np.array([-w["draw_penalty"] if winner is None else w["win_bonus"] if winner==i else -w["loss_penalty"] for i in range(2)])
            else:
                rewards=self.shaping(old,new,applied,contact)
                if timeout:rewards+=np.array([-3. if winner is None else 15. if winner==i else -15. for i in range(2)])
        return self.observations(),rewards.astype(np.float32),self.ended,{"winner":winner,"contact":contact,"draw":self.ended and winner is None,"timeout":timeout,"truncated":truncated,"left_ring":left,"pushed_out":pushed,"weight":self.weight.copy(),"applied":applied.copy()}

    def search_reward(self,old,new):
        """Alone on the ring: drive forward and keep turning the same way to look around."""
        step=(new[0]-old[0])*math.cos(old[2])+(new[1]-old[1])*math.sin(old[2])
        turned=abs(new[2]-self.start_yaw)-abs(old[2]-self.start_yaw)
        return STAGE_CONFIG["search_forward"]*float(np.clip(step/(MAX_SPEED*DT),0,1))+STAGE_CONFIG["search_turn"]*turned

    @staticmethod
    def shaping_v2(old,new,actions,contact,reward_weights=None,weight=(0,0),alone=False):
        w=resolve_reward(reward_weights)
        # Signed progress avoids repeated out-and-back reward harvesting.
        r0=np.linalg.norm(old[:,:2],axis=1)
        r1=np.linalg.norm(new[:,:2],axis=1)
        d0=np.linalg.norm(old[1,:2]-old[0,:2])
        d1=np.linalg.norm(new[1,:2]-new[0,:2])
        # Time is on the lighter robot's side, so waiting costs it nothing.
        rewards=np.array([0. if weight[i]<0 else -w["time_penalty"] for i in range(2)])
        for i in range(2):
            j=1-i
            def facing(p):
                dx,dy=p[j,:2]-p[i,:2]
                return math.cos(math.atan2(dy,dx)-p[i,2])
            if not alone:
                rewards[i]+=w["heading"]*(facing(new)-facing(old))
                rewards[i]+=w["approach"]*(d0-d1)*max(.15,(facing(old)+1)*.5)
            # Credit sustained forward contact and signed outward displacement.
            if contact and actions[i].mean()>.15 and facing(old)>.3:
                progress=r1[j]-r0[j]
                rewards[i]+=w["push"]*progress+w["contact_bonus"]
                # Penalize forward contact with negligible outward opponent progress.
                if progress<.001:rewards[i]-=w["stall_penalty"]
            # Signed boundary potential also rewards retreat.
            rewards[i]-=w["boundary_progress"]*(max(0,r1[i]-.30)-max(0,r0[i]-.30))
            rewards[i]-=w["edge_penalty"]*float(r1[i]>.40)
            rewards[i]-=w["turn_penalty"]*abs(actions[i,0]-actions[i,1])
        return np.clip(rewards,-1.,1.)

    @staticmethod
    def shaping(old,new,actions,contact):
        radii0=np.linalg.norm(old[:,:2],axis=1);radii1=np.linalg.norm(new[:,:2],axis=1)
        dist0=np.linalg.norm(old[1,:2]-old[0,:2]);dist1=np.linalg.norm(new[1,:2]-new[0,:2])
        r=np.full(2,-.015)
        for i in range(2):
            j=1-i
            def align(p):
                dx,dy=p[j,:2]-p[i,:2]
                return math.cos(math.atan2(dy,dx)-p[i,2])
            facing=align(old)
            r[i]+=.30*(align(new)-facing)
            if actions[i].mean()>.1 and facing>.45:
                r[i]+=4*max(0,dist0-dist1)
                if contact:r[i]+=12*max(0,radii1[j]-radii0[j])
            r[i]-=8*max(0,max(0,radii1[i]-.32)-max(0,radii0[i]-.32))
            if radii1[i]>.40:r[i]-=.08
        return r

def rule(obs):
    l,c,r=obs[:3]
    ll,lr,fl,fr,rl,rr=obs[3:9]
    pl,pf,pr=max(ll,lr,fl),max(fl,fr),max(rl,rr,fr)
    if c>.60 or (l>.60 and r>.60):return np.array([-.65,-.65])
    if l>.60:return np.array([.5,-.4])
    if r>.60:return np.array([-.4,.5])
    if max(pl,pf,pr)<.04:return np.array([.35,-.35])
    # Turn proportionally toward strongest side channel, advance with front return.
    diff=float(np.clip(pl-pr,-1.,1.))
    v=.25+.70*pf
    return np.clip([v-.7*diff,v+.7*diff],-1,1)

def opponent_action(mode,obs,rng,actor=None):
    if mode=="idle":return np.zeros(2)
    if mode=="forward":return np.ones(2)*.8
    if mode=="random":return rng.uniform(-1,1,2)
    if mode=="rule":return rule(obs)
    if mode=="policy":return actor.act(obs)
    raise ValueError(mode)
