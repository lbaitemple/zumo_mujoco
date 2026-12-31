"""Approximate bistatic IR reflection model (not a calibrated optical simulation).

Target surfaces sample a planar envelope of the MuJoCo chassis and blade. Both
emitter and receiver must see the same outward-facing surface. The strongest
path in each simultaneously fired LED group is converted to 6 brightness counts.
Coordinates use x forward, y left; angles are in degrees from forward.
"""
import json
from pathlib import Path
import numpy as np

GEOMETRY=json.loads(Path(__file__).with_name("sensor_geometry.json").read_text())
SENSOR_VERSION=GEOMETRY["version"]
OBS_ORDER=GEOMETRY["observation_order"]
OBS_DIM=len(OBS_ORDER)
IMU=GEOMETRY["imu"]
LEVELS=GEOMETRY["brightness_levels"]
RANGE=GEOMETRY["range_m"]
NEAR=GEOMETRY["near_field_m"]
EMITTERS=GEOMETRY["emitters"]
RECEIVERS=GEOMETRY["receivers"]
DEVICES=EMITTERS+RECEIVERS
POS=np.array([[d["x"],d["y"]] for d in DEVICES])
a=np.deg2rad([d["angle_deg"] for d in DEVICES])
DIRECTION=np.column_stack([np.cos(a),np.sin(a)])
LIMIT=np.cos(np.deg2rad([d["half_angle_deg"] for d in EMITTERS]+[GEOMETRY["receiver_half_angle_deg"]]*3))
xmin,xmax,ymin,ymax=GEOMETRY["target_bounds_m"]
# Interior face sample locations (no double-counted corners).
SAMPLES=np.array([[x,y,nx,ny] for u in [.125,.375,.625,.875]
    for x,y,nx,ny in [(xmin,ymin+u*(ymax-ymin),-1,0),(xmax,ymin+u*(ymax-ymin),1,0),
                       (xmin+u*(xmax-xmin),ymin,0,-1),(xmin+u*(xmax-xmin),ymax,0,1)]])
def rotate(points,a):
    c,s=np.cos(a),np.sin(a)
    return points@np.array([[c,s],[-s,c]])
def near_gaps(center,a):
    """Distance from each device to the target's edge, inf if the target is not in front of it."""
    local=rotate(POS-center,-a)
    outside=np.maximum(np.maximum([xmin,ymin]-local,local-[xmax,ymax]),0)
    aim=center-POS
    ahead=np.sum(aim*DIRECTION,axis=1)>=.5*np.linalg.norm(aim,axis=1)
    return np.where(ahead,np.linalg.norm(outside,axis=1),np.inf)
def proximity(observer,target):
    """Return six normalized [0,1] counts, ordered by receiver then LED group."""
    observer,target=np.asarray(observer),np.asarray(target)
    rel=rotate((target[:2]-observer[:2])[None,:],-observer[2])[0]
    a=target[2]-observer[2]
    points=rotate(SAMPLES[:,:2],a)+rel
    normals=rotate(SAMPLES[:,2:],a)
    delta=points[None,:,:]-POS[:,None,:]
    distance=np.maximum(np.linalg.norm(delta,axis=2),1e-6)
    unit=delta/distance[:,:,None]
    direct=np.sum(unit*DIRECTION[:,None,:],axis=2)
    cone=np.clip((direct-LIMIT[:,None])/(1-LIMIT[:,None]),0,1)
    # Surface normal must face the emitter AND the receiver.
    incidence=np.clip(-np.sum(unit*normals[None,:,:],axis=2),0,1)
    strength=cone*np.sqrt(incidence)
    # The cones above do not overlap within a few centimetres, but real IR
    # receivers read strongest there. near_field_m=0 disables this correction.
    gap=near_gaps(rel,a)
    result=[]
    for receiver in range(4,7):
        for group in range(2):
            tx=slice(2*group,2*group+2)
            path=(distance[tx]+distance[receiver])/2
            envelope=np.clip(1-path/RANGE,0,1)
            power=np.max(strength[tx]*strength[receiver]*envelope)
            close=np.min(gap[tx])
            if max(close,gap[receiver])<NEAR:power=max(power,1-.25*(close+gap[receiver])/NEAR)
            result.append(np.ceil(np.clip(power,0,1)*LEVELS-1e-9)/LEVELS)
    return np.asarray(result,dtype=np.float32)
