"""Five-stage curriculum: alone, opponent in front, left, right, then bumped.

Settings live in curriculum_stages.json (web/src holds the browser copy). Bearings
are measured from the learner's nose, positive to its left; side 0 means either.
"""
import json
from pathlib import Path
import numpy as np

CONFIG=json.loads(Path(__file__).with_name("curriculum_stages.json").read_text())
STAGES={s["key"]:s for s in CONFIG["stages"]}
STAGE_KEYS=tuple(STAGES)
AWAY=(3.,3.)          # where the other robot is parked when the learner is alone
START_RADIUS=.18      # learner starts within this distance of the centre
OPPONENT_RADIUS=.38   # and the opponent within this, both clear of the border

def place(stage,rng):
    """Learner pose and opponent pose for one drill."""
    s=STAGES[stage];yaw=rng.uniform(-np.pi,np.pi)
    if "bearing_deg" not in s:
        r,a=START_RADIUS*np.sqrt(rng.random()),rng.uniform(-np.pi,np.pi)
        return np.array([r*np.cos(a),r*np.sin(a),yaw]),np.array([*AWAY,0.])
    while True:
        r,a=START_RADIUS*np.sqrt(rng.random()),rng.uniform(-np.pi,np.pi)
        me=np.array([r*np.cos(a),r*np.sin(a)])
        side=s["side"] or (1 if rng.random()<.5 else -1)
        aim=yaw+side*np.deg2rad(rng.uniform(*s["bearing_deg"]))
        other=me+rng.uniform(*s.get("distance_m",CONFIG["distance_m"]))*np.array([np.cos(aim),np.sin(aim)])
        if np.hypot(*other)<=OPPONENT_RADIUS:break
    # The ramming robot starts pointed at the learner; a standing one faces anywhere.
    facing=aim+np.pi if stage=="bump" else rng.uniform(-np.pi,np.pi)
    return np.array([*me,yaw]),np.array([*other,facing])

class Ram:
    """Drives at the learner, pushes for a moment and backs off; stops after a few hits."""
    def __init__(self,rng):
        self.speed=rng.uniform(*CONFIG["ram"]["speed"]);self.pushing=self.backing=0;self.hits=CONFIG["ram"]["hits"]
    def act(self,pose,target,contact):
        if self.backing>0:
            self.backing-=1
            return np.array([-.5,-.5])
        if self.hits==0:return np.zeros(2)
        if contact:
            self.pushing+=1
            if self.pushing>=CONFIG["ram"]["push_steps"]:self.pushing=0;self.hits-=1;self.backing=CONFIG["ram"]["back_steps"]
        error=np.arctan2(target[1]-pose[1],target[0]-pose[0])-pose[2]
        turn=.6*np.clip(1.5*np.arctan2(np.sin(error),np.cos(error)),-1,1)
        v=self.speed*max(0.,np.cos(error))
        return np.clip([v-turn,v+turn],-1,1)

PASS_RATES=[s.get("pass_rate",CONFIG["pass_rate"]) for s in CONFIG["stages"]]

class StageCurriculum:
    """Moves on once the learner passes enough of its last drills in the current stage.

    After the last stage comes main training: every try is a random stage, or, for
    match_share of the tries, a full match ("match").
    """
    def __init__(self,index=0,recent=(),pass_rates=None,match_share=None):
        self.index=int(index);self.recent=[bool(x) for x in recent]
        self.pass_rates=list(pass_rates or PASS_RATES)
        self.match_share=CONFIG["match_share"] if match_share is None else match_share
    @property
    def finished(self):return self.index>=len(STAGE_KEYS)
    @property
    def rate(self):return float(np.mean(self.recent)) if self.recent else 0.
    def pick(self,rng):
        if self.finished:
            return "match" if rng.random()<self.match_share else STAGE_KEYS[int(rng.integers(len(STAGE_KEYS)))]
        if self.index and rng.random()<CONFIG["review"]:return STAGE_KEYS[int(rng.integers(self.index))]
        return STAGE_KEYS[self.index]
    def record(self,stage,passed):
        """True when this result completes the current stage."""
        if self.finished or stage!=STAGE_KEYS[self.index]:return False
        self.recent=(self.recent+[bool(passed)])[-CONFIG["window"]:]
        if len(self.recent)<CONFIG["window"] or self.rate<self.pass_rates[self.index]-1e-9:return False
        self.index+=1;self.recent=[]
        return True
    def state(self):return {"index":self.index,"recent":list(self.recent)}
