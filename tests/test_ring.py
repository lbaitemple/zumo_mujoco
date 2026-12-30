"""Ring markings: brown starting lines, black border text, and matching copies."""
import json,sys,unittest,zlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import ring,build_ring
from environment import Sumo

class Ring(unittest.TestCase):
    def test_surface(self):
        line=(ring.LINES["outer_separation_m"]-ring.LINES["width_m"])/2
        points=[[0,0],[line,0],[-line,0],[line+.02,0],[line,.08],[.30,.30]]
        np.testing.assert_allclose(ring.floor_brightness(points,.4),[0,.4,.4,0,0,0],atol=1e-9)
        a=np.linspace(-np.pi,np.pi,20000);r=ring.MIDDLE
        border=ring.floor_brightness(np.column_stack((r*np.cos(a),r*np.sin(a))),.4)
        self.assertAlmostEqual(border.max(),1.);self.assertLess(border.min(),.1)
    def test_text_never_blacks_out_the_whole_border(self):
        # Some plain white must remain along every direction out of the ring.
        a=np.linspace(-np.pi,np.pi,3600)[:,None];r=np.arange(ring.EDGE,ring.RADIUS,.001)[None]
        v=ring.floor_brightness(np.stack((r*np.cos(a),r*np.sin(a)),-1),.4)
        self.assertGreater(v.max(axis=1).min(),.9)
    def test_brown_varies_between_matches_and_can_be_fixed(self):
        env=Sumo(3);seen={env.reset() is None or round(env.brown,6) for _ in range(5)}
        lo,hi=ring.LINES["brightness_range"]
        self.assertEqual(len(seen),5);self.assertTrue(all(lo<=v<=hi for v in seen))
        self.assertAlmostEqual(Sumo(3,False).brown,(lo+hi)/2)
    def test_copies_match_settings(self):
        for name in build_ring.COPIES:
            self.assertEqual((ROOT/name).read_bytes(),(ROOT/"web/src"/name).read_bytes(),"run python scripts/build_ring.py")
        data=(ROOT/"models/ring.png").read_bytes();want=build_ring.picture();h,w,_=want.shape
        at=data.index(b"IDAT");pixels=zlib.decompress(data[at+4:at+4+int.from_bytes(data[at-4:at],"big")])
        got=np.frombuffer(pixels,np.uint8).reshape(h,1+3*w)[:,1:].reshape(h,w,3)
        self.assertLess(np.mean(np.any(got!=want,axis=2)),.001,"run python scripts/build_ring.py")
    def test_browser_fixture(self):
        for row in json.loads((ROOT/"web/test/ring-fixtures.json").read_text()):
            self.assertAlmostEqual(float(ring.floor_brightness(row["xy"],row["brown"])),row["expected"],places=9)

if __name__=="__main__":unittest.main()
