#pragma once
#include <stdint.h>
#include <math.h>
struct LineCalibration { uint16_t magic; uint16_t black[3]; uint16_t white[3]; uint16_t check; };
namespace controller {
inline float clamp(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
// Sensor direction is determined by measured endpoints, not assumptions.
inline float scale01(float v, float atZero, float atOne) {
  return atOne == atZero ? 0.0f : clamp((v-atZero)/(atOne-atZero),0.0f,1.0f);
}
inline bool linePairValid(uint16_t black, uint16_t white, uint16_t minimumDelta) {
  return black > white ? black-white >= minimumDelta : white-black >= minimumDelta;
}
inline int16_t pwm(float action, int16_t maxPwm, int8_t sign) {
  if(!isfinite(action)) return 0;
  float v=clamp(action,-1,1)*maxPwm*sign;
  return (int16_t)(v>=0?v+0.5f:v-0.5f);
}
inline bool edge(const float* floor, float threshold) {
  return floor[0]>=threshold || floor[1]>=threshold || floor[2]>=threshold;
}
inline uint16_t checksum(const uint16_t* black,const uint16_t* white) {
  uint16_t c=0xB2E1;
  for(uint8_t i=0;i<3;i++){c=(uint16_t)((uint32_t)c*31u+black[i]);c=(uint16_t)((uint32_t)c*31u+white[i]);}
  return c;
}
}
