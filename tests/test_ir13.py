"""Tests for the physical geometry approximation and the 14-input observation contract (3 floor, 6 IR, time left, weight, 3 IMU)."""
import unittest,json, tempfile
from pathlib import Path
import numpy as np
from proximity import proximity, OBS_DIM, OBS_ORDER
from ppo import Actor
from environment import Sumo
ROOT=Path(__file__).resolve().parents[1]
class SensorModel(unittest.TestCase):
    def test_geometry(self):
        front=proximity([0,0,0],[.20,0,0])
        left=proximity([0,0,0],[0,.20,0])
        right=proximity([0,0,0],[0,-.20,0])
        self.assertGreater(front[2],0)
        self.assertAlmostEqual(front[2],front[3])
        self.assertGreater(left[0],0)
        self.assertGreater(right[5],0)
        np.testing.assert_allclose(left,right[::-1])
        np.testing.assert_array_equal(proximity([0,0,0],[-.2,0,0]),np.zeros(6))
        np.testing.assert_array_equal(proximity([0,0,0],[.15,.15,0]),np.zeros(6))
        np.testing.assert_allclose(front*6,np.round(front*6))
    def test_actor_observation(self):
        env=Sumo(20,False)
        obs,_,_,_=env.step([[.5,-.4],[.1,.3]])
        self.assertEqual(obs.shape,(2,14))
        self.assertEqual(env.global_observation(0,obs).shape,(28,))
        np.testing.assert_allclose(obs[:,3:9]*6,np.round(obs[:,3:9]*6))
        self.assertEqual(Actor.load(ROOT/'policies/seed.npz').net.dims,(14,12,12,2))
        self.assertEqual(len(OBS_ORDER),OBS_DIM)
        np.testing.assert_array_equal(Actor().act(obs).shape,(2,2))
        for n in (6,9,10,13):
            with self.assertRaises(ValueError):Actor(dims=(n,16,16,2))
    def test_browser_native_geometry_fixture(self):
        fixtures=json.loads((ROOT/'web/test/proximity-fixtures.json').read_text())
        for row in fixtures:
            np.testing.assert_allclose(proximity(row['observer'],row['target']),row['expected'],atol=1e-6)
        self.assertEqual((ROOT/'sensor_geometry.json').read_bytes(),(ROOT/'web/src/sensor_geometry.json').read_bytes())
