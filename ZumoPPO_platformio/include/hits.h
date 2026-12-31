#pragma once
#include <Arduino.h>
#include "robot_config.h"

// Records the IMU around the hardest hits of a match, to compare with the lab.
// Kept in RAM: plug in USB before switching off, then send r. The next match
// starts a new record. Harder hits replace weaker ones of the same kind. Hits
// from behind are softer than head-on crashes, so they have their own places.
class HitLog {
public:
  struct Reading { uint8_t ms; int8_t x,y,turn; };  // ms since the previous one
private:
  static constexpr uint8_t BACK=3,OTHER=2;     // hits kept from behind, and others
  static constexpr uint8_t SLOTS=BACK+OTHER+1;  // plus the one being recorded
  static constexpr uint8_t BEFORE=8;   // readings up to and including the hit (power of 2)
  static constexpr uint8_t TOTAL=40;   // about 0.5 s in all
  struct Hit {
    uint8_t peak;            // 0: no hit yet, the first BEFORE readings go round
    uint8_t count,oldest;
    bool behind;             // pushed forward with nothing seen in front
    uint8_t seen;            // IR that saw something, bit 0 = first IR input
    int8_t left,right;       // motor command, percent
    uint16_t at;             // match time, 0.1 s
    Reading r[TOTAL];
  } hits[SLOTS];
  Hit *now=hits;
  uint8_t last=0;
  uint8_t speedingUp=0;      // readings left in which the motors may be the push
  static int8_t small(int16_t raw,uint8_t bits){
    raw>>=bits;return raw>127?127:raw<-127?-127:raw;
  }
public:
  bool still=false;          // hit test: motors stay off
  // Speeding up feels like a push from behind, so say when the motors do it.
  void ownPush(){speedingUp=16;}  // about 0.2 s
  void clear(){memset(hits,0,sizeof hits);now=hits;}
  void add(const int16_t *raw,uint16_t at,const float *command,uint8_t seen){
    Hit &h=*now;
    Reading &r=h.r[h.peak?h.count:h.count&(BEFORE-1)];
    pack(r,raw);
    r.ms=(uint8_t)millis()-last;last+=r.ms;
    const int8_t forward=IMU_SIGN_X*r.x;
    const uint8_t x=abs(r.x),y=abs(r.y),level=x>y?x:y;
    h.count++;
    if(speedingUp)speedingUp--;
    if(!h.peak){
      if(h.count==2*BEFORE)h.count=BEFORE;
      const bool behind=forward>=PUSH_LEVEL && x>=y && !(seen&0x0C) && !speedingUp;
      if(h.count<BEFORE || (!behind && level<(still?PUSH_LEVEL:HIT_LEVEL)))return;
      h.behind=behind;
      h.oldest=h.count;h.count=BEFORE;
      h.at=at;h.seen=seen;h.left=100*command[0];h.right=100*command[1];
    }
    if(h.count<=2*BEFORE && level>h.peak)h.peak=level;
    if(h.count<TOTAL)return;
    // Go on in an empty slot, or in the weakest of this kind if it has too many.
    uint8_t same=0;
    Hit *next=now,*empty=now;
    for(Hit *p=hits;p<hits+SLOTS;p++){
      if(!p->peak)empty=p;
      else if(p->behind==h.behind){same++;if(p->peak<next->peak)next=p;}
    }
    now=same>(h.behind?BACK:OTHER)?next:empty;
    now->peak=now->count=0;
  }
  // One reading as text. Steps of 0.3 m/s2 and 9 deg/s, the same as recorded.
  static void line(int32_t ms,const Reading &r){
    Serial.print(ms);
    comma(IMU_SIGN_X*31*r.x);comma(IMU_SIGN_Y*31*r.y);comma(IMU_SIGN_TURN*9*r.turn);
    Serial.println();
  }
  static void comma(int16_t v){Serial.print(',');Serial.print(v);}
  static void pack(Reading &r,const int16_t *raw){
    r.x=small(raw[0],7);r.y=small(raw[1],7);r.turn=small(raw[2],8);
  }
  static void heading(){Serial.println(F("ms,forward cm/s2,left cm/s2,turn left deg/s"));}
  void print(){
    int32_t shown=-1;
    for(uint8_t n=1;;n++){
      const Hit *h=nullptr;  // the next one in match order
      for(uint8_t i=0;i<SLOTS;i++)
        if(hits[i].peak && hits[i].at>shown && (!h || hits[i].at<h->at))h=&hits[i];
      if(!h){if(n==1)Serial.println(F("No hits recorded"));return;}
      shown=h->at;
      Serial.print(F("\nHIT "));Serial.print(n);
      if(h->behind)Serial.print(F(" FROM BEHIND"));
      Serial.print(F(" at "));Serial.print(h->at/10);Serial.print('.');Serial.print(h->at%10);
      Serial.print(F(" s, motors "));Serial.print(h->left);Serial.print(' ');Serial.print(h->right);
      Serial.print(F(", IR "));
      for(uint8_t i=0;i<6;i++)Serial.print((h->seen>>i)&1);
      Serial.println();heading();
      int16_t ms=0;
      for(uint8_t i=1;i<BEFORE;i++)ms-=h->r[(h->oldest+i)&(BEFORE-1)].ms;
      for(uint8_t i=0;i<h->count;i++){
        const Reading &r=h->r[i<BEFORE?(h->oldest+i)&(BEFORE-1):i];
        if(i)ms+=r.ms;
        line(ms,r);
      }
    }
  }
};
