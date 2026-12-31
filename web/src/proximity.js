// Same approximate planar bistatic model as proximity.py.
import geometry from './sensor_geometry.json' with {type:'json'};
export const SENSOR_VERSION=geometry.version, OBS_ORDER=geometry.observation_order, OBS_DIM=OBS_ORDER.length, IMU=geometry.imu;
export const EMITTERS=geometry.emitters, RECEIVERS=geometry.receivers;
const RAD=Math.PI/180, clamp=x=>Math.max(0,Math.min(1,x)), levels=geometry.brightness_levels;
const devices=[...EMITTERS,...RECEIVERS].map(d=>({...d,ux:Math.cos(d.angle_deg*RAD),uy:Math.sin(d.angle_deg*RAD),limit:Math.cos((d.half_angle_deg??geometry.receiver_half_angle_deg)*RAD)}));
const [xmin,xmax,ymin,ymax]=geometry.target_bounds_m;
const samples=[.125,.375,.625,.875].flatMap(u=>[[xmin,ymin+u*(ymax-ymin),-1,0],[xmax,ymin+u*(ymax-ymin),1,0],[xmin+u*(xmax-xmin),ymin,0,-1],[xmin+u*(xmax-xmin),ymax,0,1]]);
// The cones do not overlap within a few centimetres, but real IR receivers read
// strongest there. near_field_m=0 disables this correction. Mirrors proximity.py.
const NEAR=geometry.near_field_m;
function nearField(best,rx,ry,ca,sa){
 const gap=devices.map(d=>{
  const ax=rx-d.x,ay=ry-d.y;if(ax*d.ux+ay*d.uy<.5*Math.hypot(ax,ay))return Infinity;
  const lx=-ax*ca-ay*sa,ly=ax*sa-ay*ca;
  return Math.hypot(Math.max(xmin-lx,lx-xmax,0),Math.max(ymin-ly,ly-ymax,0));
 });
 for(let rec=0;rec<3;rec++)for(let g=0;g<2;g++){
  const close=Math.min(gap[2*g],gap[2*g+1]),far=gap[rec+4];
  if(Math.max(close,far)<NEAR)best[rec*2+g]=Math.max(best[rec*2+g],1-.25*(close+far)/NEAR);
 }
}
export function proximity(observer,target){
 const [x,y,a]=observer,c=Math.cos(a),s=Math.sin(a),dx=target[0]-x,dy=target[1]-y,rx=dx*c+dy*s,ry=-dx*s+dy*c;
 const ca=Math.cos(target[2]-a),sa=Math.sin(target[2]-a),best=Array(6).fill(0);
 for(const [px,py,nx,ny] of samples){
  const qx=rx+px*ca-py*sa,qy=ry+px*sa+py*ca,vx=nx*ca-ny*sa,vy=nx*sa+ny*ca;
  const strength=[],dist=[];
  for(const d of devices){
   const xx=qx-d.x,yy=qy-d.y,r=Math.max(Math.hypot(xx,yy),1e-6),ux=xx/r,uy=yy/r;
   dist.push(r);
   strength.push(clamp((ux*d.ux+uy*d.uy-d.limit)/(1-d.limit))*Math.sqrt(clamp(-ux*vx-uy*vy)));
  }
  for(let rec=0;rec<3;rec++)for(let tx=0;tx<4;tx++){
   const j=rec*2+Math.floor(tx/2),r=rec+4;
   best[j]=Math.max(best[j],strength[tx]*strength[r]*clamp(1-(dist[tx]+dist[r])/(2*geometry.range_m)));
  }
 }
 nearField(best,rx,ry,ca,sa);
 return best.map(v=>Math.ceil(clamp(v)*levels-1e-9)/levels);
}
