"""Record drills in Python for web/test/stages.test.mjs to replay in the browser simulator."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np
from environment import Sumo
from ppo import Actor
from stages import STAGE_KEYS

actor=Actor.load(ROOT/"policies/trained.npz");drills=[]
for k in range(10):
    stage,side=STAGE_KEYS[k%5],k%2
    env=Sumo(k,False);obs=env.reset(stage=stage,learner=side)
    drill={"stage":stage,"learner":side,"poses":env.poses().tolist(),"clock":env.clock,"speed":env.ram.speed if env.ram else None,"steps":[]}
    for _ in range(40):
        u=np.zeros((2,2));u[side]=actor.act(obs[side]);obs,reward,done,_=env.step(u)
        drill["steps"].append({"action":u[side].tolist(),"poses":np.round(env.poses(),6).tolist(),"obs":np.round(obs[side].astype(float),5).tolist(),"reward":round(float(reward[side]),6)})
        if done:break
    drills.append(drill)
(ROOT/"web/test/stage-fixtures.json").write_text(json.dumps(drills,separators=(",",":")))
