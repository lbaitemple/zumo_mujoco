export const CONTROL_DT=0.1;
export const MATCH_SECONDS=150;
// Heavier minus lighter robot, as a fraction of base weight. Copy of environment.py.
export const WEIGHT_DIFFERENCE=[.05,.30];
export const WEIGHT_NAMES={'1':'heavier','0':'equal','-1':'lighter'};
export const HORIZON=Math.round(MATCH_SECONDS/CONTROL_DT);
export function clock(seconds){const m=Math.floor(seconds/60),s=(seconds-m*60).toFixed(1).padStart(4,'0');return m+':'+s}
