"""Ring surface: white border with black text, and two brown starting lines.

Edit ring_markings.json, then run `python scripts/build_ring.py`. The floor
sensors and every picture of the ring use this one description, so what you
see is what the robots sense. web/src/ring.js is the browser copy.
"""
import json
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
RADIUS=.50          # outer edge of the white border, metres
EDGE=.445           # inner edge of the white border
MARKINGS=json.loads((HERE/"ring_markings.json").read_text(encoding="utf-8"))
FONT=json.loads((HERE/"ring_font.json").read_text(encoding="utf-8"))
SPOT=.006           # width of the floor area one sensor averages over
LINES=MARKINGS["start_lines"]
TEXT=MARKINGS["border_text"]

def _text_grid(text):
    text=text.upper()
    unknown=sorted(set(text)-set(FONT))
    if unknown:raise ValueError(f"border text has characters missing from ring_font.json: {unknown}")
    glyphs=[FONT[ch].split() for ch in text]
    return np.array([[c=="1" for c in "0".join(g[row] for g in glyphs)] for row in range(7)],bool)

GRID=_text_grid(TEXT["text"]) if TEXT["enabled"] and TEXT["text"] else np.zeros((7,0),bool)
CELL=TEXT["height_m"]/7
MIDDLE=(EDGE+RADIUS)/2
INNER=MIDDLE-TEXT["height_m"]/2
COLUMN=CELL/MIDDLE                       # angle covered by one font column
PERIOD=2*np.pi/max(1,TEXT["repeats"])
if TEXT["height_m"]>RADIUS-EDGE:raise ValueError("border text is taller than the white border")
if GRID.shape[1]*COLUMN>PERIOD:raise ValueError("border text is too long: shorten it, or lower repeats or height_m")

def ink(x,y):
    """True where black text covers the border. Letter tops point at the centre."""
    x,y=np.asarray(x,float),np.asarray(y,float)
    if not GRID.shape[1]:return np.zeros(np.broadcast(x,y).shape,bool)
    row=np.floor((np.hypot(x,y)-INNER)/CELL).astype(int)
    turn=(np.arctan2(y,x)+np.pi/2)/PERIOD
    turn=(turn-np.floor(turn+.5))*PERIOD
    col=np.floor(turn/COLUMN+GRID.shape[1]/2).astype(int)
    ok=(row>=0)&(row<7)&(col>=0)&(col<GRID.shape[1])
    return ok&GRID[np.clip(row,0,6),np.clip(col,0,GRID.shape[1]-1)]

def line_cover(x,y,soft=SPOT):
    """How much of a sensor spot is on a brown starting line, 0..1."""
    x,y=np.asarray(x,float),np.asarray(y,float)
    if not LINES["enabled"]:return np.zeros(np.broadcast(x,y).shape)
    centre=(LINES["outer_separation_m"]-LINES["width_m"])/2
    across=np.clip((LINES["width_m"]/2-np.abs(np.abs(x)-centre))/soft+.5,0,1)
    along=np.clip((LINES["length_m"]/2-np.abs(y))/soft+.5,0,1)
    return across*along

_SAMPLES=np.array([[0,0],[1,0],[-1,0],[0,1],[0,-1]])*SPOT/3
def floor_brightness(xy,brown):
    """Calibrated floor reading for points (N,2): 0 black surface, 1 plain white border."""
    xy=np.asarray(xy,float);x,y=xy[...,0],xy[...,1]
    white=np.clip((np.hypot(x,y)-EDGE+SPOT/2)/SPOT,0,1)
    if np.any(white>0):
        p=xy[...,None,:]+_SAMPLES
        white=white*(1-(1-TEXT["brightness"])*ink(p[...,0],p[...,1]).mean(axis=-1))
    return np.maximum(white,brown*line_cover(x,y))
