// Pololu Zumo 32U4 OLED. Includes a trained 14 -> 12 -> 12 -> 2 actor.
// Test with o, s and t over USB; r and l print IMU readings. See robot_config.h for motor enable.
// USB always locks the drive. On battery, press A (heavier), B (lighter)
// or C (equal weight) to choose how your robot compares and start the match.
// Hold the button for 2 s for a hit test: the same, but the motors stay off.
#include <Arduino.h>
#include <EEPROM.h>
#include <Zumo32U4.h>
#include "robot_config.h"
#include "controller_math.h"
#include "zumo_actor.h"
#include "feedback.h"
#include "imu.h"
#include "hits.h"

Feedback panel;
Imu imu;
HitLog hitLog;

// Input order: floor L,C,R, then six IR counts / 6: left, front and right
// receiver, each read with the left LEDs and then with the right LEDs. Then
// match time left (1 to 0) and weight (+1 heavier, 0 equal, -1 lighter). Last
// the IMU, averaged since the previous decision: forward and left acceleration
// and turn rate, all 0 at rest.
static_assert(zumo_rl::INPUTS==14,
              "Unsupported actor: this sketch needs the 14-input lab.");
// Both the browser and Python exporters expose these names.
constexpr unsigned long ACTOR_BYTES=sizeof(zumo_rl::W0)+sizeof(zumo_rl::b0)+
    sizeof(zumo_rl::W1)+sizeof(zumo_rl::b1)+sizeof(zumo_rl::W2)+sizeof(zumo_rl::b2);

// The browser and the supplied exporter store W0 row-major in flash.
constexpr uint16_t HIDDEN1 = sizeof(zumo_rl::b0)/sizeof(float);
static_assert(sizeof(zumo_rl::W0)==zumo_rl::INPUTS*HIDDEN1*sizeof(float),
              "Inconsistent first-layer shape");
Zumo32U4Motors motors;
Zumo32U4LineSensors lineSensors;
Zumo32U4ProximitySensors proximity;
Zumo32U4ButtonA buttonA;
Zumo32U4ButtonB buttonB;
Zumo32U4ButtonC buttonC;

// EEPROM calibration is independent of policy weights. Uploading new firmware
// normally preserves EEPROM; this record is validated on every boot.
constexpr uint16_t CAL_MAGIC = 0x5A35;
LineCalibration cal;
bool calibrated=true, capturedBlack=true, capturedWhite=true;
unsigned int rawFloor[3];
float floorObs[3]={0,0,0}, previous[2]={0,0};
uint8_t irCounts[6]={0,0,0,0,0,0}, irSeen=0;  // irSeen: bit 0 = first IR input
float irObs[6]={0,0,0,0,0,0};
float imuObs[3]={0,0,0};

enum Mode : uint8_t { IDLE, ARMING, RUNNING, BACKOFF };
Mode mode=IDLE;
// Require stable release, press, and release after boot or any lockout.
// During arming and driving a raw press stops immediately.
enum KeyPhase : uint8_t { NEED_UP, NEED_DOWN, NEED_RELEASE };
KeyPhase phase=NEED_UP;
uint8_t lastKeys=0, chosen=0;  // bit 0 = A, bit 1 = B, bit 2 = C
int8_t weight=0;               // +1 heavier, 0 equal, -1 lighter
uint32_t changedKeys=0, pressed=0;
constexpr uint16_t DEBOUNCE_MS=30;
const __FlashStringHelper *lastStop=nullptr;
uint16_t peakL=0,peakR=0;
int16_t lastSum=0;  // of the two motor commands, to notice speeding up
uint32_t armStart=0, runStart=0, lastFloor=0, lastPolicy=0, backoffStart=0;
unsigned long maxInferenceUs=0;
uint16_t policySteps=0;
int8_t searchDir=1;    // +1 spins right, -1 spins left
uint8_t blindTicks=0;  // consecutive decisions with no IR return

uint8_t keys(){
  return (buttonA.isPressed()?1:0)|(buttonB.isPressed()?2:0)|(buttonC.isPressed()?4:0);
}
const __FlashStringHelper *weightName(){
  return hitLog.still?F("HIT TEST"):weight>0?F("HEAVIER"):weight<0?F("LIGHTER"):F("EQUAL");
}
// Shared by the match, the s preview and the t test. Exact lab order.
void fillObs(float *obs,float timeLeft){
  for(uint8_t i=0;i<3;i++)obs[i]=floorObs[i];
  for(uint8_t i=0;i<6;i++)obs[3+i]=irObs[i];
  obs[9]=timeLeft; obs[10]=weight;
  for(uint8_t i=0;i<3;i++)obs[11+i]=imuObs[i];
}

bool validCal(const LineCalibration &c) {
  if(c.magic!=CAL_MAGIC || c.check!=controller::checksum(c.black,c.white)) return false;
  for(uint8_t i=0;i<3;i++)
    if(!controller::linePairValid(c.black[i],c.white[i],MIN_LINE_DELTA)) return false;
  return true;
}
void stopRobot(const __FlashStringHelper *why) {
  motors.setSpeeds(0,0);
  ledYellow(false); ledRed(false);
  if(why){
    lastStop=why;
    panel.stopped(why,policySteps,peakL,peakR);
  }
  mode=IDLE; previous[0]=previous[1]=0; phase=NEED_UP; changedKeys=millis();
}
void readFloor() {
  lineSensors.read(rawFloor);
  if(calibrated) for(uint8_t i=0;i<3;i++)
    floorObs[i]=controller::scale01(rawFloor[i],cal.black[i],cal.white[i]);
  lastFloor=millis();
}
bool atEdge() { return !calibrated || controller::edge(floorObs,EDGE_THRESHOLD); }
void readIR() {
  proximity.read();
  // Same order as the lab. Comparing the pairs tells left from right.
  irCounts[0]=proximity.countsLeftWithLeftLeds();
  irCounts[1]=proximity.countsLeftWithRightLeds();
  irCounts[2]=proximity.countsFrontWithLeftLeds();
  irCounts[3]=proximity.countsFrontWithRightLeds();
  irCounts[4]=proximity.countsRightWithLeftLeds();
  irCounts[5]=proximity.countsRightWithRightLeds();
  uint8_t levels=proximity.getNumBrightnessLevels();
  for(uint8_t i=6;i--;){
    const uint8_t rx=i/2;  // receiver: 0 left, 1 front, 2 right
    uint8_t near=IR_NEAR[rx] ? IR_NEAR[rx] : levels;
    irObs[i]=controller::scale01(irCounts[i],IR_CLEAR[rx],near);
    irSeen=irSeen<<1|(irCounts[i]>IR_CLEAR[rx]);
  }
}
bool irConfigOK() {
  const uint8_t levels=proximity.getNumBrightnessLevels();
  for(uint8_t i=0;i<3;i++){
    const uint8_t near=IR_NEAR[i]?IR_NEAR[i]:levels;
    if(near<=IR_CLEAR[i] || near>levels) return false;
  }
  return true;
}
bool configReady() {
  return MOTOR_OUTPUT_ENABLED && calibrated && irConfigOK();
}
bool stopRequested() {
  if(usbPowerPresent()){stopRobot(F("USB"));return true;}
  if(keys()){stopRobot(F("button"));return true;}
  return false;
}
void motorAction(float l,float r) {
  if(!MOTOR_OUTPUT_ENABLED || !isfinite(l) || !isfinite(r)){stopRobot(F("output"));return;}
  const int16_t left=controller::pwm(l,MAX_PWM,MOTOR_SIGN_L);
  const int16_t right=controller::pwm(r,MAX_PWM,MOTOR_SIGN_R);
  if(stopRequested())return;
  const int16_t sum=left*MOTOR_SIGN_L+right*MOTOR_SIGN_R;
  if(sum-lastSum>MAX_PWM/2)hitLog.ownPush();
  lastSum=sum;
  if(!hitLog.still)motors.setSpeeds(left,right);
  if(abs(left)>peakL)peakL=abs(left);
  if(abs(right)>peakR)peakR=abs(right);
  if(mode==RUNNING)policySteps++;
}
void startRun(){
  readFloor();
  if(stopRequested())return;
  if(!configReady() || atEdge()){stopRobot(F("floor"));return;}
  previous[0]=previous[1]=0; blindTicks=0; lastSum=0;
  imu.zero();
  hitLog.clear();
  panel.running(weightName());
  runStart=lastPolicy=millis(); mode=RUNNING; ledYellow(true);
}
// Edge supervision is independent of the normal PPO decision.
// Default: stop and disarm. Optional bounded reverse; no repeated back-off.
void edgeEvent() {
  motors.setSpeeds(0,0);
  if(!ENABLE_EDGE_RECOVERY || (uint32_t)(millis()-runStart)>=RUN_LIMIT_MS){stopRobot(F("edge"));return;}
  // After reversing, search away from the side that touched white.
  if(floorObs[0]!=floorObs[2])searchDir=floorObs[0]>floorObs[2]?1:-1;
  blindTicks=0;
  mode=BACKOFF;backoffStart=millis();
  motorAction(-BACKOFF_COMMAND,-BACKOFF_COMMAND);
}
// One IMU reading for the next decision and for the hit recorder. A decision
// takes about 30 ms, so this is also called inside it: hits can be shorter.
void feel(){
  imu.sample();
  if(imu.ok)hitLog.add(imu.last,(millis()-runStart)/100,previous,irSeen);
}
void policyTick() {
  // Observation vector has exact browser ordering.
  float obs[14],out[2]={0};
  const uint32_t beginUs=micros();
  readFloor();
  if(atEdge()){edgeEvent();return;}
  readIR();
  feel();
  imu.read(imuObs);
  // After IR_CLEAR. First three readings point left, last three point right.
  const float seenL=irObs[0]+irObs[1]+irObs[2], seenR=irObs[3]+irObs[4]+irObs[5];
  const bool seen=seenL>0||seenR>0;
  ledRed(seen);  // red LED on = an IR sensor sees something
  if(seenL!=seenR)searchDir=seenL>seenR?-1:1;
  fillObs(obs,controller::clamp(1.0f-(float)(millis()-runStart)/RUN_LIMIT_MS,0,1));
  uint32_t inferenceStart=micros();
  zumo_actor(obs,out);
  unsigned long elapsed=micros()-inferenceStart;
  if(elapsed>maxInferenceUs)maxInferenceUs=elapsed;
  feel();
  // Refresh safety inputs after inference before any new motor command.
  readFloor();
  if(stopRequested())return;
  if((uint32_t)(millis()-runStart)>=RUN_LIMIT_MS){stopRobot(F("time limit"));return;}
  if((uint32_t)(micros()-beginUs)>=CONTROL_MS*1000UL){stopRobot(F("slow tick"));return;}
  if(!isfinite(out[0]) || !isfinite(out[1])){stopRobot(F("output"));return;}
  if(atEdge()){edgeEvent();return;}
  if(seen)blindTicks=0;
  else if(ENABLE_SEARCH && weight>=0){  // a lighter robot may prefer to stay away
    if(blindTicks<SCAN_TICKS){out[0]=searchDir*SEARCH_COMMAND;out[1]=-out[0];}
    if(++blindTicks>=SCAN_TICKS+DRIVE_TICKS)blindTicks=0;
  }
  // Previous command is the normalized actor action, not PWM or measured speed.
  if(hitLog.still)out[0]=out[1]=0;
  previous[0]=controller::clamp(out[0],-1,1);
  previous[1]=controller::clamp(out[1],-1,1);
  motorAction(previous[0],previous[1]);
}
void captureFloor(bool white) {
  stopRobot(nullptr); panel.hush(); calibrated=false;
  uint32_t sums[3]={0,0,0};
  for(uint8_t n=0;n<16;n++){
    lineSensors.read(rawFloor);for(uint8_t i=0;i<3;i++)sums[i]+=rawFloor[i];delay(8);
  }
  uint16_t *dst=white?cal.white:cal.black;
  for(uint8_t i=0;i<3;i++)dst[i]=(uint16_t)(sums[i]/16);
  if(white)capturedWhite=true;else capturedBlack=true;
  panel.notice(white?F("WHITE OK"):F("BLACK OK"),
    capturedWhite && capturedBlack?F("v to save"):(white?F("b on black"):F("w on white")),1400,55);
  Serial.print(white?F("White captured, raw L C R: "):F("Black captured, raw L C R: "));
  for(uint8_t i=0;i<3;i++){Serial.print(dst[i]);Serial.print(' ');}Serial.println();
  Serial.println(F("Capture both b (black) and w (white), then v to save"));
}
void saveCalibration(){
  stopRobot(nullptr);
  if(!capturedBlack||!capturedWhite){
    panel.notice(F("NEED BOTH"),F("Send b,w,v"),330,240);
    Serial.println(F("Capture b and w first."));return;
  }
  cal.magic=CAL_MAGIC;cal.check=controller::checksum(cal.black,cal.white);
  calibrated=validCal(cal);
  if(calibrated){
    EEPROM.put(0,cal);capturedBlack=capturedWhite=false;
    panel.notice(F("CAL SAVED"),F("s on black"),1800,140);
    Serial.println(F("Calibration saved. s on black"));
  }else{
    capturedBlack=capturedWhite=false;
    panel.notice(F("CAL FAILED"),F("Redo b,w,v"),330,240);
    Serial.println(F("Invalid contrast. Redo b,w,v"));
  }
}
// Serial diagnostics only run with the drive stopped. Keep the last run
// in RAM so reconnecting USB after an untethered trial can explain a stop.
const __FlashStringHelper *sideName(uint8_t i){
  return i==0?F("  Left   "):i==1?F("  Center "):F("  Right  ");
}
const __FlashStringHelper *moveName(int16_t l,int16_t r){
  if(l<0 && r>0)return F("spin left");
  if(l>0 && r<0)return F("spin right");
  if(l<=0 && r<=0)return l||r?F("reverse"):F("stop");
  if(abs(l-r)<50)return F("forward");
  return l>r?F("curve right"):F("curve left");
}
void printStatus(){
  readFloor(); readIR();
  Serial.println(F("\n===== STATUS (motors off) ====="));
  // Everything that would prevent a start, then the readings behind it.
  Serial.println(F("Can start a match?"));
  bool ready=true;
  if(!calibrated){ready=false;Serial.println(F("  NO: floor not calibrated (b on black, w on white, v)"));}
  if(!MOTOR_OUTPUT_ENABLED){ready=false;Serial.println(F("  NO: MOTOR_OUTPUT_ENABLED is false"));}
  if(!irConfigOK()){ready=false;Serial.println(F("  NO: bad IR_CLEAR / IR_NEAR"));}
  if(calibrated && atEdge()){ready=false;Serial.println(F("  NO: floor sensor sees white, move to black"));}
  if(keys()){ready=false;Serial.println(F("  NO: a button is held down"));}
  if(usbPowerPresent()){
    Serial.println(ready?F("  YES, after you unplug USB"):F("  NO: USB is connected"));
  }else if(ready)Serial.println(F("  YES"));
  const uint16_t battery=readBatteryMillivolts();
  Serial.print(F("Battery: "));Serial.print(battery);Serial.print(F(" mV"));
  Serial.println(battery<1000?F("  <- check battery switch"):F(""));

  Serial.print(F("Floor (0%=black 100%=white, edge at "));
  Serial.print((int)(100*EDGE_THRESHOLD+0.5f));Serial.println(F("%)"));
  for(uint8_t i=0;i<3;i++){
    Serial.print(sideName(i));
    if(calibrated){
      Serial.print((int)(100*floorObs[i]+0.5f));Serial.print(F("% "));
      Serial.print(floorObs[i]>=EDGE_THRESHOLD?F("WHITE"):F("black"));
    }
    Serial.print(F("  raw="));Serial.println(rawFloor[i]);
  }

  Serial.println(F("IR (0=nothing 6=very close)"));
  for(uint8_t i=0;i<3;i++){
    Serial.print(i==1?F("  Front  "):sideName(i));
    Serial.print(F("left LEDs="));Serial.print(irCounts[2*i]);
    Serial.print(F(" right LEDs="));Serial.print(irCounts[2*i+1]);
    if(IR_CLEAR[i]){Serial.print(F("  (ignores 1-"));Serial.print(IR_CLEAR[i]);Serial.print(')');}
    Serial.println(irObs[2*i]>0||irObs[2*i+1]>0?F("  OBJECT"):F("  clear"));
  }

  float m[3];
  imu.clear();
  for(uint8_t i=0;i<10;i++){imu.sample();delay(10);}
  imu.average(m);
  Serial.print(F("IMU"));
  if(!imu.ok)Serial.println(F(": NOT ANSWERING, its inputs stay 0"));
  else{
    Serial.print(F(" (level and still: near 0)  X="));Serial.print((int)(300*m[0]));
    Serial.print(F(" Y="));Serial.print((int)(300*m[1]));
    Serial.print(F(" cm/s2  turn="));Serial.print((int)(573*m[2]));Serial.println(F(" deg/s"));
  }

  if(calibrated && irConfigOK()){
    float obs[14],out[2];
    fillObs(obs,1);
    zumo_actor(obs,out);
    const int16_t l=controller::pwm(out[0],MAX_PWM,1),r=controller::pwm(out[1],MAX_PWM,1);
    Serial.print(F("Policy would (vs opponent, I am "));Serial.print(weightName());
    Serial.print(F("): "));Serial.println(moveName(l,r));
    Serial.print(F("  left="));Serial.print(l);Serial.print(F(" right="));Serial.print(r);
    Serial.print(F(" of max "));Serial.println(MAX_PWM);
    if(atEdge())Serial.println(ENABLE_EDGE_RECOVERY?
      F("  but in a match white makes it back up first"):F("  but in a match white makes it stop"));
  }

  Serial.println(F("Last match"));
  Serial.print(F("  Stopped by: "));Serial.println(lastStop?lastStop:F("none since power-up"));
  Serial.print(F("  Decisions: "));Serial.print(policySteps);
  Serial.print(F("  Slowest policy: "));Serial.print(maxInferenceUs);Serial.println(F(" us"));
  Serial.print(F("  Peak motor: left="));Serial.print(peakL);Serial.print(F(" right="));Serial.println(peakR);
}
void benchmark(){
  stopRobot(nullptr);panel.hush();
  float obs[14]={0},out[2];
  uint32_t total=0,longest=0,worstTick=0;bool ok=true;
  for(uint8_t i=0;i<20;i++){
    obs[0]=(float)i/20.0f;
    if(i==1){obs[4]=1;obs[5]=0.5f;obs[8]=1;obs[9]=1;obs[10]=-1;}
    uint32_t tickBegin=micros();readFloor();readIR();
    uint32_t begin=micros();zumo_actor(obs,out);uint32_t dt=micros()-begin;
    readFloor();uint32_t whole=micros()-tickBegin;if(whole>worstTick)worstTick=whole;
    total+=dt;if(dt>longest)longest=dt;
#ifdef ZUMO_ZERO_REFERENCE
    // Checked against a NumPy reference exported with these weights.
    if(i==0 && (fabsf(out[0]-zumo_rl::REF_L)>0.001f ||
                fabsf(out[1]-zumo_rl::REF_R)>0.001f))ok=false;
#endif
    if(!isfinite(out[0])||!isfinite(out[1])||fabsf(out[0])>1.0001f||fabsf(out[1])>1.0001f)ok=false;
  }
  if(ok && worstTick < CONTROL_MS*1000UL)panel.notice(F("TEST OK"),F("Check time"),1700,100);
  else panel.notice(F("TEST FAIL"),F("See USB"),330,240);
  Serial.print(F("\n===== SELF-TEST (motors off) =====\nPolicy output correct: "));Serial.println(ok?F("YES"):F("NO"));
  Serial.print(F("Policy time: average "));Serial.print(total/20);Serial.print(F(" us, longest (us) "));Serial.println(longest);
  Serial.print(F("Slowest full step (us): "));Serial.println(worstTick);
  Serial.println(F("Must be under 100000 us"));
}
// Live IMU readings with the motors off, until any key is sent.
void live(){
  HitLog::heading();
  HitLog::Reading r;
  const uint32_t begin=millis();
  while(!Serial.available() && usbPowerPresent()){
    imu.sample();
    HitLog::pack(r,imu.last);HitLog::line(millis()-begin,r);
    delay(9);
  }
}
void help(){
  Serial.println(F("s status | t self-test | r recorded hits | l live IMU | o screen+beep test | x stop\nCalibrate: b on black, w on white, v save"));
  Serial.println(F("Unplug. Start: A heavier B lighter C equal. Any button stops."));
}
void idleSerial(){
  while(Serial.available()){
    switch(Serial.read()){
      case 'b':captureFloor(false);break;
      case 'w':captureFloor(true);break;
      case 'v':saveCalibration();if(calibrated)printStatus();break;
      case 's':printStatus();break;
      case 't':benchmark();break;
      case 'r':hitLog.print();break;
      case 'l':live();break;
      case 'o':
        panel.notice(F("ZUMO PPO"),F("CUE TEST"),1600,180);
        Serial.println(F("Cue test. Motors off."));
        break;
      case 'x':stopRobot(F("serial"));break;
      case '?':help();break;
    }
  }
}
void idleMessage();
void setup() {
  motors.setSpeeds(0,0);
  lineSensors.initThreeSensors();proximity.initThreeSensors();
  imu.begin();
  proximity.read(); // initialize brightness table before config checks
  EEPROM.get(0,cal);calibrated=validCal(cal);
  Serial.begin(115200); // do not wait for USB
  ledYellow(false);
  readFloor();
  panel.begin();
  idleMessage();
}
void idleMessage(){
#if USE_OLED
  if(!calibrated){
    if(capturedBlack && capturedWhite)panel.idle(F("BOTH READY"),F("Send v"));
    else if(capturedBlack)panel.idle(F("USE WHITE"),F("Send w"));
    else if(capturedWhite)panel.idle(F("USE BLACK"),F("Send b"));
    else panel.idle(F("CALIBRATE"),F("USB serial"),F("b on black"),F("w on white"));
  }
  else if(!MOTOR_OUTPUT_ENABLED)panel.idle(F("MOTORS OFF"),F("Set motor"),F("flag true"),F("Re-upload"));
  else if(!irConfigOK())panel.idle(F("IR CONFIG"),F("Check IR"),F("settings"));
  else if(usbPowerPresent())panel.idle(F("USB LOCK"),F("Battery on"),F("then"),F("unplug USB"));
  else if(atEdge())panel.idle(F("EDGE"),F("Move onto"),F("black"));
  else if(keys())panel.idle(F("RELEASE"));
  else panel.idle(F("MY ROBOT:"),F("A heavier"),F("B lighter"),F("C equal"));
#endif
}
void idleTick(){
  if(usbPowerPresent()){
    ledYellow(false); phase=NEED_UP;
    if(Serial.available())idleSerial();
    changedKeys=millis(); return;
  }
  const uint8_t k=keys();
  if(k!=lastKeys){lastKeys=k;changedKeys=millis();}
  if(!configReady()){
    ledYellow(false);phase=NEED_UP;changedKeys=millis();return;
  }
  if((uint32_t)(millis()-lastFloor)>=100 || (phase==NEED_RELEASE && !k))readFloor();
  if(atEdge()){
    ledYellow(false);
    if(k || phase==NEED_RELEASE)lastStop=F("edge");
    phase=NEED_UP;changedKeys=millis();return;
  }
  ledYellow((millis()%1000)<120);
  if((uint32_t)(millis()-changedKeys)<DEBOUNCE_MS)return;
  if(phase==NEED_UP && !k)phase=NEED_DOWN;
  else if(phase==NEED_DOWN && k){
    // Exactly one button chooses the weight. Two at once starts over.
    chosen=k; pressed=millis(); phase=(k==1||k==2||k==4)?NEED_RELEASE:NEED_UP;
  }
  else if(phase==NEED_RELEASE && k && k!=chosen)phase=NEED_UP;
  else if(phase==NEED_RELEASE && !k){
    if(stopRequested())return;
    weight=chosen==1?1:chosen==2?-1:0;
    hitLog.still=(uint32_t)(millis()-pressed)>1500;
    policySteps=0; maxInferenceUs=0; peakL=peakR=0;
    mode=ARMING;armStart=millis();ledYellow(true);
    panel.countdown(ARM_DELAY_MS,weightName());
  }
}
void loop() {
  if(mode==IDLE){idleTick();if(mode==IDLE)idleMessage();return;}
  if(stopRequested())return;
  const uint32_t now=millis();
  if(mode==ARMING){
    ledYellow(((now-armStart)/125)%2==0);
    if((uint32_t)(now-lastFloor)>=FLOOR_POLL_MS){
      readFloor();if(atEdge()){stopRobot(F("edge"));return;}
      // The robot stands still in the last second: take that as zero.
      if((uint32_t)(now-armStart)<ARM_DELAY_MS-1000)imu.clear();
      imu.sample();
    }
    if((uint32_t)(now-armStart)>=ARM_DELAY_MS)startRun();
    else panel.countdown(ARM_DELAY_MS-(now-armStart),weightName());
    return;
  }
  if((uint32_t)(now-runStart)>=RUN_LIMIT_MS){stopRobot(F("time limit"));return;}
  if(mode==BACKOFF){
    if((uint32_t)(now-backoffStart)>=BACKOFF_MS){
      motors.setSpeeds(0,0);readFloor();
      if(atEdge()){stopRobot(F("edge"));return;}
      lastPolicy=millis();mode=RUNNING;imu.forget();
    }
    return;
  }
  if((uint32_t)(now-lastFloor)>=FLOOR_POLL_MS){
    readFloor();if(atEdge()){edgeEvent();return;}
    feel();
  }
  const uint32_t elapsed=millis()-lastPolicy;
  if(elapsed>=CONTROL_MS){
    if(elapsed>=2UL*CONTROL_MS){stopRobot(F("late tick"));return;}
    lastPolicy=millis();policyTick();
  }
}
