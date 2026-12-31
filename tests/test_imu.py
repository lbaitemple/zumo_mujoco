"""The simulated IMU: directions, a hit from each side, noise, and old policies."""
import unittest
from pathlib import Path
import numpy as np
from environment import Sumo
from proximity import IMU,OBS_ORDER,OBS_DIM
from ppo import Actor
ROOT=Path(__file__).resolve().parents[1]

def struck(bearing_deg,push=2.5):
    """Robot A stands still facing +x and B drives into it from that bearing. Largest reading."""
    env=Sumo(1,False);env.reset();b=np.deg2rad(bearing_deg);peak=np.zeros(3)
    poses=np.array([[0,0,0],[.14*np.cos(b),.14*np.sin(b),b+np.pi]])
    env.data.qpos[env.qidx[:,:2]]=poses[:,:2]-env.base;env.data.qpos[env.qidx[:,2]]=poses[:,2]
    for _ in range(6):
        obs,*_=env.step([[0,0],[1,1]]);peak=np.where(abs(obs[0,11:])>abs(peak),obs[0,11:],peak)
    return peak

class ImuTests(unittest.TestCase):
    def test_order(self):
        self.assertEqual(OBS_DIM,14);self.assertEqual(OBS_ORDER[11:],["acceleration_forward","acceleration_left","turn_rate_left"])
    def test_driving(self):
        env=Sumo(1,False);obs=env.reset();np.testing.assert_allclose(obs[:,11:],0,atol=1e-9)
        obs,*_=env.step([[1,1],[-1,-1]])
        self.assertGreater(obs[0,11],.3);self.assertLess(obs[1,11],-.3)
        first=obs[0,11];obs,*_=env.step([[1,1],[-1,-1]])                              # steady speed: only the fading push is left
        self.assertAlmostEqual(obs[0,11],IMU["memory"][0]*first,delta=.03)
        env=Sumo(1,False);env.reset(stage="none",learner=0)
        for _ in range(4):env.step([[.5,.5],[0,0]])
        obs,*_=env.step([[0,0],[0,0]]);self.assertLess(obs[0,11],-.1)                 # braking
        env=Sumo(1,False);env.reset();obs,*_=env.step([[-1,1],[1,-1]]);self.assertGreater(obs[0,13],.3);self.assertLess(obs[1,13],-.3)
    def test_hits(self):
        self.assertGreater(struck(180)[0],.05)                                        # from behind: thrown forward
        self.assertLess(struck(0)[0],-.05)                                            # head-on: thrown back
        self.assertLess(struck(90)[1],-.05);self.assertGreater(struck(-90)[1],.05)    # from the left: thrown right
    def test_noise_and_offset(self):
        env=Sumo(3);x=[];offsets=[]
        for _ in range(200):
            obs=env.reset();offsets.append(env.imu_offset);x.append(obs[:,11:])
        x=np.array(x).reshape(-1,3)*IMU["scale"]
        np.testing.assert_allclose(x.std(0),np.hypot(IMU["noise"],IMU["offset"]),rtol=.2)
        np.testing.assert_allclose(np.array(offsets).reshape(-1,3).std(0),IMU["offset"],rtol=.2)
    def test_policy_without_imu_is_widened(self):
        rng=np.random.default_rng(5);p=Actor(rng).params();old={**p,"W0":p["W0"][:11]};new=Actor.from_params(old)
        x=rng.normal(size=(20,14)).astype(np.float32);y=x.copy();y[:,11:]=0
        np.testing.assert_allclose(new.act(x),new.act(y));np.testing.assert_array_equal(new.net.p["W0"][:11],old["W0"])

if __name__=="__main__":unittest.main()
