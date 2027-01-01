import unittest
import numpy as np
from environment import Sumo
from stages import Ram

class PushOut(unittest.TestCase):
    def put(self,env,poses):
        import mujoco
        poses=np.array(poses,float)
        env.data.qpos[env.qidx[:,:2]]=poses[:,:2]-env.base;env.data.qpos[env.qidx[:,2]]=poses[:,2]
        env.data.qvel[:]=0;mujoco.mj_forward(env.model,env.data)
    def finish(self,env,actions):
        for _ in range(100):
            _,_,done,info=env.step(actions)
            if done:return info
        self.fail("nobody left the ring")
    def test_shoved_out(self):
        env=Sumo(1,False,extended=True);env.reset(weight=1);self.put(env,[[.25,0,0],[.37,0,np.pi/2]])
        info=self.finish(env,[[.9,.9],[0,0]])
        self.assertEqual(info["winner"],0);self.assertTrue(info["left_ring"] and info["pushed_out"])
    def test_left_by_itself(self):
        env=Sumo(1,False,extended=True);env.reset();self.put(env,[[-.2,0,0],[.35,0,np.pi]])
        info=self.finish(env,[[0,0],[-.8,-.8]])
        self.assertEqual(info["winner"],0);self.assertTrue(info["left_ring"]);self.assertFalse(info["pushed_out"])
    def test_attacker_never_reverses_out(self):
        ram=Ram(np.random.default_rng(1));me=np.array([0.,0.,0.])
        for backing in (0,5):
            ram.backing=backing
            self.assertEqual(ram.act(np.array([.46,0,np.pi]),me,False).tolist(),[0,0])   # tail over the edge
        ram.backing=5;self.assertEqual(ram.act(np.array([.30,0,np.pi]),me,False).tolist(),[-.5,-.5])
        env=Sumo(7,True,extended=True)
        for _ in range(12):
            env.reset(stage="bump",learner=0);self.put(env,[[-.2,.2,0],[.41,0,np.pi]]);env.ram.backing=8
            for _ in range(60):
                _,_,done,info=env.step([[0,0],[0,0]])
                if done:break
            self.assertFalse(info["left_ring"] and info["winner"]==0 and not info["pushed_out"])
if __name__=="__main__":unittest.main()
