"""Robot weights, the two match inputs, and who wins when time runs out."""
import re,unittest
from pathlib import Path
import numpy as np
from environment import Sumo,HORIZON,WEIGHT_DIFFERENCE
from reward_config import DEFAULT_REWARD as W
ROOT=Path(__file__).resolve().parents[1]

def run_out_the_clock(weight):
    env=Sumo(4,False);env.reset(weight=weight);env.t=HORIZON-1
    _,reward,done,info=env.step(np.zeros((2,2)));assert done and info["timeout"]
    return reward,info

class MatchRules(unittest.TestCase):
    def test_only_the_lighter_robot_wins_on_time(self):
        reward,info=run_out_the_clock(-1)          # robot A lighter
        self.assertEqual(info["winner"],0);self.assertFalse(info["draw"])
        self.assertAlmostEqual(float(reward[0]),W["win_bonus"],places=3)
        self.assertAlmostEqual(float(reward[1]),-W["loss_penalty"]-W["time_penalty"],places=3)
        self.assertEqual(run_out_the_clock(1)[1]["winner"],1)   # robot A heavier
        reward,info=run_out_the_clock(0)
        self.assertIsNone(info["winner"]);self.assertTrue(info["draw"])
        np.testing.assert_allclose(reward,-W["draw_penalty"]-W["time_penalty"],atol=1e-3)
    def test_push_out_beats_weight(self):
        for weight in (-1,0,1):
            env=Sumo(4,False);env.reset(weight=weight)
            env.data.qpos[env.qidx[1,:2]]=np.array([.499,0])-env.base[1];env.data.qpos[env.qidx[1,2]]=0
            env.data.qvel[env.vidx[1,0]]=.3;_,_,done,info=env.step([[0,0],[-1,-1]])
            if not done:env.data.qpos[env.qidx[1,0]]=.51-env.base[1,0];_,_,done,info=env.step([[0,0],[0,0]])
            self.assertTrue(done);self.assertEqual(info["winner"],0);self.assertFalse(info["timeout"])
    def test_inputs(self):
        env=Sumo(4,False);obs=env.reset(weight=1)
        np.testing.assert_allclose(obs[:,9:11],[[1,1],[1,-1]])
        env.t=HORIZON//2-1;obs,_,_,_=env.step(np.zeros((2,2)))
        np.testing.assert_allclose(obs[:,9],[.5,.5])
    def test_weights_are_physical_and_varied(self):
        env=Sumo(9);seen=set()
        for _ in range(60):
            env.reset();seen.add(int(env.weight[0]));mass=env.model.body_mass[env.ids]
            gap=(mass[0]-mass[1])/env.base_mass[0]*env.weight[0]
            self.assertTrue(gap==0 if env.weight[0]==0 else WEIGHT_DIFFERENCE[0]<=gap<=WEIGHT_DIFFERENCE[1])
        self.assertEqual(seen,{-1,0,1})
    def test_heavier_robot_wins_a_straight_shove(self):
        for weight in (-1,1):
            env=Sumo(4,False);env.reset(weight=weight)
            env.data.qpos[env.qidx[:,:2]]=np.array([[-.06,0],[.06,0]])-env.base;env.data.qpos[env.qidx[:,2]]=[0,np.pi]
            for _ in range(80):
                _,_,done,_=env.step([[1,1],[1,1]])
                if done:break
            self.assertGreater(env.poses()[:,0].mean()*weight,.02)
    def test_browser_copy(self):
        text=(ROOT/"web/src/match.js").read_text()
        self.assertEqual(tuple(map(float,re.search(r"WEIGHT_DIFFERENCE=\[([^\]]+)\]",text)[1].split(","))),WEIGHT_DIFFERENCE)

if __name__=="__main__":unittest.main()
