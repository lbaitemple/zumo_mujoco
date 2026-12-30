// Browser copy of ring.py: white border with black text and two brown lines.
import markings from './ring_markings.json' with {type:'json'};
import font from './ring_font.json' with {type:'json'};
export const RADIUS=.50,EDGE=.445,LINES=markings.start_lines,TEXT=markings.border_text;
const SPOT=.006,clip01=x=>Math.max(0,Math.min(1,x));
const glyphs=TEXT.enabled&&TEXT.text?[...TEXT.text.toUpperCase()].map(ch=>{if(!font[ch])throw Error('Border text character missing from ring_font.json: '+ch);return font[ch].split(' ')}):[];
const GRID=Array.from({length:7},(_,row)=>glyphs.map(g=>g[row]).join('0')),COLS=GRID[0].length;
const CELL=TEXT.height_m/7,MIDDLE=(EDGE+RADIUS)/2,INNER=MIDDLE-TEXT.height_m/2,COLUMN=CELL/MIDDLE,PERIOD=2*Math.PI/Math.max(1,TEXT.repeats);
if(TEXT.height_m>RADIUS-EDGE)throw Error('Border text is taller than the white border');
if(COLS*COLUMN>PERIOD)throw Error('Border text is too long: shorten it, or lower repeats or height_m');
const LINE_CENTRE=(LINES.outer_separation_m-LINES.width_m)/2;
function ink(x,y){
 const row=Math.floor((Math.hypot(x,y)-INNER)/CELL);if(row<0||row>6)return 0;
 let turn=(Math.atan2(y,x)+Math.PI/2)/PERIOD;turn=(turn-Math.floor(turn+.5))*PERIOD;
 return GRID[row][Math.floor(turn/COLUMN+COLS/2)]==='1'?1:0;
}
function lineCover(x,y){
 if(!LINES.enabled)return 0;
 return clip01((LINES.width_m/2-Math.abs(Math.abs(x)-LINE_CENTRE))/SPOT+.5)*clip01((LINES.length_m/2-Math.abs(y))/SPOT+.5);
}
export function floorBrightness(x,y,brown){
 let white=clip01((Math.hypot(x,y)-EDGE+SPOT/2)/SPOT);
 if(white>0){const h=SPOT/3;white*=1-(1-TEXT.brightness)*(ink(x,y)+ink(x+h,y)+ink(x-h,y)+ink(x,y+h)+ink(x,y-h))/5}
 return Math.max(white,brown*lineCover(x,y));
}
// Canvas path of the text, robot-world metres, y up. Built from the same grid.
export function drawMarkings(ctx,cx,cy,scale){
 ctx.save();ctx.fillStyle='#8b5a2b';
 if(LINES.enabled)for(const s of [-1,1])ctx.fillRect(cx+(s*LINE_CENTRE-LINES.width_m/2)*scale,cy-LINES.length_m/2*scale,LINES.width_m*scale,LINES.length_m*scale);
 ctx.fillStyle='#10151a';ctx.beginPath();
 for(let k=0;COLS&&k<TEXT.repeats;k++)for(let row=0;row<7;row++)for(let c=0;c<COLS;c++){
  if(GRID[row][c]!=='1')continue;let end=c;while(GRID[row][end]==='1')end++;
  const a=-Math.PI/2+k*PERIOD,from=-(a+(c-COLS/2)*COLUMN),to=-(a+(end-COLS/2)*COLUMN),r=(INNER+row*CELL)*scale;
  ctx.moveTo(cx+r*Math.cos(from),cy+r*Math.sin(from));ctx.arc(cx,cy,r,from,to,true);ctx.arc(cx,cy,r+CELL*scale+.3,to,from,false);ctx.closePath();c=end;
 }
 ctx.fill();ctx.restore();
}
