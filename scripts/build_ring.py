"""Apply ring_markings.json: refresh the browser copies and the MuJoCo ring picture."""
import json,struct,sys,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import ring

COPIES=("ring_markings.json","ring_font.json")

def picture(size=1400):
    """Top view of the ring as RGB, first row = far side (+y)."""
    n=size*2;axis=((np.arange(n)+.5)/n*2-1)*ring.RADIUS
    x,y=np.meshgrid(axis,-axis)
    rgb=np.zeros((n,n,3));rgb[:]=(22,24,28)
    rgb[ring.line_cover(x,y,1e-9)>.5]=(139,90,43)
    rgb[np.hypot(x,y)>=ring.EDGE]=(240,242,244)
    rgb[ring.ink(x,y)]=(16,18,20)
    return rgb.reshape(size,2,size,2,3).mean(axis=(1,3)).round().astype(np.uint8)

def png(rgb):
    h,w,_=rgb.shape
    chunk=lambda tag,data:struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    raw=b"".join(b"\0"+row.tobytes() for row in rgb)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b"")

if __name__=="__main__":
    for name in COPIES:(ROOT/"web/src"/name).write_bytes((ROOT/name).read_bytes())
    (ROOT/"models/ring.png").write_bytes(png(picture()))
    # Same test points, new expected readings, so browser/Python agreement is still checked.
    fixture=ROOT/"web/test/ring-fixtures.json";rows=json.loads(fixture.read_text())
    for row in rows:row["expected"]=float(ring.floor_brightness(row["xy"],row["brown"]))
    fixture.write_text(json.dumps(rows,indent=1))
    print("Updated the browser copies, models/ring.png and test points. Rebuild the browser lab with: cd web && npm run build")
