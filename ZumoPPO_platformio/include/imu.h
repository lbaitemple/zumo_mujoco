#pragma once
#include <Arduino.h>
#include "robot_config.h"
#include "controller_math.h"

// LSM6DS33 accelerometer and gyro (Zumo 32U4 OLED, or LCD board v1.1), read by
// polling. This is much smaller than Wire plus Zumo32U4IMU. Every wait has a
// limit, so a silent sensor cannot hang the robot: its inputs just read 0.
class Imu {
  static constexpr uint8_t ADDRESS=0x6B;
  int32_t sums[3]={0,0,0};      // x acceleration, y acceleration, turn rate
  float rest[3]={0,0,0};        // the same three while standing still
  float felt[3]={0,0,0};        // what the actor sees: a push fades out over a few decisions
  uint8_t count=0;
  bool step(uint8_t control,uint8_t expected){
    TWCR=control|_BV(TWINT)|_BV(TWEN);
    for(uint16_t n=1000;n;n--)if(TWCR&_BV(TWINT))return (TWSR&0xF8)==expected;
    return false;
  }
  bool send(uint8_t value,uint8_t expected){TWDR=value;return step(0,expected);}
  void stop(){
    TWCR=_BV(TWINT)|_BV(TWEN)|_BV(TWSTO);
    for(uint8_t n=200;n && (TWCR&_BV(TWSTO));n--);
  }
  bool select(uint8_t reg){
    return step(_BV(TWSTA),0x08) && send(ADDRESS<<1,0x18) && send(reg,0x28);
  }
  bool write(uint8_t reg,uint8_t value){
    const bool ok=select(reg) && send(value,0x28);stop();return ok;
  }
public:
  bool ok=false;
  int16_t last[3]={0,0,0};      // latest raw reading: x, y, turn
  bool begin(){
    digitalWrite(SDA,HIGH);digitalWrite(SCL,HIGH);  // pull-ups
    TWSR=0;TWBR=((F_CPU/400000UL)-16)/2;
    // Accelerometer 104 Hz, 8 g, 50 Hz filter; gyro 104 Hz, 1000 deg/s.
    return ok=write(0x12,0x44) && write(0x10,0x4F) && write(0x11,0x48);
  }
  void clear(){sums[0]=sums[1]=sums[2]=0;count=0;}
  void forget(){clear();felt[0]=felt[1]=0;}
  // Adds one reading to the average for the next decision.
  void sample(){
    int16_t v[5]={0,0,0,0,0};  // gyro x y z, acceleration x y
    bool good=select(0x22) && step(_BV(TWSTA),0x10) && send((ADDRESS<<1)|1,0x40);
    for(uint8_t i=0;good && i<10;i++){
      good=i<9?step(_BV(TWEA),0x50):step(0,0x58);
      reinterpret_cast<uint8_t*>(v)[i]=TWDR;
    }
    stop();ok=good;
    if(!good)return;
    last[0]=v[3];last[1]=v[4];last[2]=v[2];
    if(count<255){for(uint8_t i=0;i<3;i++)sums[i]+=last[i];count++;}
  }
  // The average since the last clear, in the lab's units: 1 = 3 m/s2 or 10 rad/s.
  void average(float *out){
    static const float SCALE[3]={IMU_SIGN_X*7.9788e-4f,IMU_SIGN_Y*7.9788e-4f,IMU_SIGN_TURN*6.1087e-5f};
    for(uint8_t i=0;i<3;i++)out[i]=count?(float)sums[i]/count*SCALE[i]:rest[i];
    clear();
  }
  // Call after standing still: removes the sensor's offset and any slope.
  void zero(){average(rest);forget();}
  // Once per decision. The 0.7 is "memory" in the lab's sensor_geometry.json:
  // the actor has no memory, so this keeps a push visible for about 0.5 s.
  void read(float *out){
    average(out);
    for(uint8_t i=0;i<3;i++){
      felt[i]=out[i]-rest[i]+(i<2?0.7f*felt[i]:0);
      out[i]=controller::clamp(felt[i],-1,1);
    }
  }
};
