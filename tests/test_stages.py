"""The five curriculum stages: where the opponent is, what it does, what counts as a pass."""
import json,unittest
from pathlib import Path
import numpy as np
from environment import Sumo,HORIZON,DT
from reward_config import DEFAULT_REWARD as W
from sim_pool import SimPool
from stages import CONFIG,STAGES,STAGE_KEYS,Ram,StageCurriculum,place
from evaluate_parallel import evaluate_parallel
from ppo import Actor
ROOT=Path(__file__).resolve().parents[1]

def bearing(me,other):
    e=np.arctan2(other[1]-me[1],other[0]-me[0])-me[2]
    return np.degrees(np.arctan2(np.sin(e),np.cos(e)))

class Stages(unittest.TestCase):
    def test_browser_copy(self):
        self.assertEqual(json.loads((ROOT/"web/src/curriculum_stages.json").read_text()),CONFIG)
        self.assertEqual(STAGE_KEYS,("none","front","left","right","bump","fight"))
    def test_opponent_starts_where_the_stage_says(self):
        rng=np.random.default_rng(3);seen={k:[] for k in STAGE_KEYS}
        for k in STAGE_KEYS:
            for _ in range(300):
                me,other=place(k,rng)
                self.assertLess(np.hypot(*me[:2]),.2)
                if k!="none":self.assertLess(np.hypot(*other[:2]),.4)
                seen[k].append(bearing(me,other))
        b={k:np.array(v) for k,v in seen.items()}
        self.assertLessEqual(abs(b["front"]).max(),45.01);self.assertTrue((b["front"]>0).any() and (b["front"]<0).any())
        self.assertTrue(((b["left"]>44.9)&(b["left"]<135.1)).all())
        self.assertTrue(((b["right"]<-44.9)&(b["right"]>-135.1)).all())
        self.assertGreater(abs(b["bump"]).min(),59.9);self.assertGreater(abs(b["bump"]).max(),170)
        self.assertTrue((b["bump"]>0).any() and (b["bump"]<0).any())
    def test_alone_means_no_opponent_anywhere(self):
        for learner in (0,1):
            env=Sumo(5);obs=env.reset(stage="none",learner=learner)
            for t in range(150):
                u=np.zeros((2,2));u[learner]=(-.4,.4);obs,reward,done,info=env.step(u)
                np.testing.assert_array_equal(obs[learner,3:9],0);self.assertFalse(info["contact"])
                self.assertEqual(done,t==149)
            self.assertTrue(info["truncated"]);self.assertEqual(info["winner"],learner)   # turned all the way round
            env.reset(stage="none",learner=learner)
            for _ in range(150):_,_,done,info=env.step(np.zeros((2,2)))
            self.assertTrue(done);self.assertIsNone(info["winner"])                      # never looked around
    def test_alone_leaving_the_ring_fails(self):
        env=Sumo(5,False);env.reset(stage="none",learner=1)
        env.data.qpos[env.qidx[1,:2]]=np.array([.51,0])-env.base[1];_,reward,done,info=env.step(np.zeros((2,2)))
        self.assertTrue(done);self.assertEqual(info["winner"],0);self.assertAlmostEqual(float(reward[1]),-W["loss_penalty"])
    def test_standing_opponent_stands_and_bump_hits_an_idle_robot(self):
        for k in ("front","left","right"):
            env=Sumo(6);env.reset(stage=k,learner=0);start=env.poses()[1]
            for _ in range(20):env.step([[0,0],[1,1]])                                   # its command is ignored
            np.testing.assert_allclose(env.poses()[1],start,atol=1e-3)
        side=0
        for seed in range(40):
            env=Sumo(seed);env.reset(stage="bump",learner=seed%2);hit=None
            for _ in range(25):
                before=env.poses();_,_,done,info=env.step(np.zeros((2,2)))
                if info["contact"]:hit=abs(bearing(before[seed%2],before[1-seed%2]));break
            self.assertIsNotNone(hit);side+=hit>45
        self.assertGreaterEqual(side,38)
    def test_running_out_of_time_is_not_a_loss(self):
        env=Sumo(7,False);obs=env.reset(stage="left",learner=0);first=obs[0,9]
        for t in range(300):obs,reward,done,info=env.step(np.zeros((2,2)))
        self.assertTrue(done and info["truncated"]);self.assertFalse(info["timeout"]);self.assertIsNone(info["winner"])
        self.assertGreater(float(reward[0]),-1.)
        self.assertAlmostEqual(float(first-obs[0,9]),300/HORIZON,places=4)
    def test_matches_are_unchanged(self):
        a,b=Sumo(11),Sumo(11);a.reset(stage="bump",learner=1);b.reset(stage="front",learner=0)
        for e in (a,b):e.rng=np.random.default_rng(77)
        np.testing.assert_array_equal(a.reset(),b.reset());self.assertIsNone(a.stage);self.assertEqual(a.clock,0)
    def test_moving_on(self):
        c=StageCurriculum();n=CONFIG["window"];need=int(np.ceil(CONFIG["pass_rate"]*n))
        for i in range(n-1):self.assertFalse(c.record("none",True,100))
        self.assertFalse(c.record("bump",True,100));self.assertEqual(len(c.recent),n-1)      # review drills do not count
        self.assertTrue(c.record("none",True,100));self.assertEqual(c.index,1)
        for i in range(n):passed=c.record("front",i<need-1,100)
        self.assertFalse(passed);self.assertEqual(c.index,1)
        rng=np.random.default_rng(1);picks=[c.pick(rng) for _ in range(2000)]
        self.assertEqual(set(picks),{"none","front"});self.assertAlmostEqual(picks.count("none")/2000,CONFIG["review"],delta=.04)
        same=StageCurriculum(**c.state());self.assertEqual((same.index,same.recent),(c.index,c.recent))
        c=StageCurriculum(4);last=int(np.ceil(STAGES["bump"]["pass_rate"]*n))
        for i in range(n):passed=c.record("bump",i<last,100)
        self.assertTrue(passed);self.assertFalse(c.finished)
        for i in range(n):passed=c.record("fight",i<int(np.ceil(STAGES["fight"]["pass_rate"]*n)),100)
        self.assertTrue(passed);self.assertTrue(c.finished)
        
    def test_own_pass_marks_and_main_training(self):
        c=StageCurriculum(pass_rates=[.57,.85,.85,.85,.75,.5])
        for i in range(100):passed=c.record("none",i<57,100)
        self.assertTrue(passed)                                                          # exactly on the mark counts
        c=StageCurriculum(pass_rates=[.58,.85,.85,.85,.75,.5])
        for i in range(100):passed=c.record("none",i<57,100)
        self.assertFalse(passed)
        rng=np.random.default_rng(4)
        for share in (0.,.5,1.):                                                         # equal tries while all last equally long
            c=StageCurriculum(6,match_share=share);picks=[c.pick(rng) for _ in range(3000)]
            self.assertAlmostEqual(picks.count("match")/3000,share,delta=.04)
            for k in STAGE_KEYS:self.assertAlmostEqual(picks.count(k)/3000,(1-share)/6,delta=.03)
    def test_shares_are_shares_of_time(self):
        rng=np.random.default_rng(6);last={"none":150,"front":40,"left":45,"right":45,"bump":110,"fight":350,"match":700}
        for c,want in ((StageCurriculum(5),{"fight":.7,"none":.06,"bump":.06}),(StageCurriculum(6),{"match":.5,"fight":1/12,"front":1/12})):
            spent=dict.fromkeys(last,0)
            for i in range(6000):
                k=c.pick(rng);c.record(k,False,last[k])
                if i>600:spent[k]+=last[k]
            for k,v in want.items():self.assertAlmostEqual(spent[k]/sum(spent.values()),v,delta=.03)
        same=StageCurriculum(**c.state());self.assertEqual(same.length,c.length)
    def test_pool_and_evaluation(self):
        with SimPool(2,2,13,extended=True) as pool:
            pool.reset([1,2],drills=[("none",0),(None,1)])
            for t in range(150):*_,done,_,_=pool.step(np.zeros((2,2,2)),drills=[("front",1),(None,0)])
            self.assertEqual(done.tolist(),[True,False]);self.assertEqual(pool.truncated.tolist(),[True,False]);self.assertEqual(pool.final.shape,(2,2,28))
            np.testing.assert_allclose(pool.final[0,0,7:9],5)                            # the state before the reset: opponent far away
        row,matches=evaluate_parallel(Actor.load(ROOT/"policies/seed.npz"),"stages",12,4242,4,2)
        self.assertEqual([m["stage"] for m in matches].count("bump"),2);self.assertEqual(row["wins"]+row["losses"]+row["draws"],12)
        self.assertEqual({(m["stage"],m["side"]) for m in matches},{(k,i) for k in STAGE_KEYS for i in (0,1)})
    def test_fight_is_against_a_network(self):
        good,poor=Actor.load(ROOT/"policies/trained.npz"),Actor.load(ROOT/"policies/seed.npz")
        row,_=evaluate_parallel(good,"fight",30,5151,15,2,other=poor);self.assertGreater(row["win_rate"],.6)
        row,_=evaluate_parallel(good,"fight",30,5151,15,2);self.assertGreater(row["losses"]+row["draws"],5)   # no rival given: its own copy
        env=Sumo(3,False);env.reset(stage="fight",learner=0);start=env.poses()[1]
        for _ in range(5):env.step([[0,0],[.5,.5]])
        self.assertGreater(np.linalg.norm(env.poses()[1,:2]-start[:2]),.05)                                   # it obeys its commands
    def test_only_the_lighter_robot_passes_the_fight_by_lasting(self):
        for weight,learner,passed in ((-1,0,True),(1,1,True),(1,0,False),(0,0,False),(0,1,False)):
            env=Sumo(4,False);env.reset(weight=weight,stage="fight",learner=learner)
            for _ in range(600):_,reward,done,info=env.step(np.zeros((2,2)))
            self.assertTrue(done and info["truncated"]);self.assertEqual(info["winner"],learner if passed else None)
            self.assertGreater(float(reward[learner]),-1.)

if __name__=="__main__":unittest.main()
