#pragma once
#include <Arduino.h>
#include <Zumo32U4.h>
#include "robot_config.h"

// Pololu's OLED driver saves the shared button/USB pins around each transfer.
// Use only the first 10 columns of the 11x4 layout to avoid a clipped glyph.
class Feedback {
  using Text = const __FlashStringHelper *;
  Zumo32U4Buzzer sound;
#if USE_OLED
  Zumo32U4OLED oled;
  Text previousTitle = nullptr;
  uint32_t noticeStart = 0;
  bool showingNotice = false;

  void row(uint8_t y, Text text){
    oled.gotoXY(0,y);
    if(text) oled.print(text);
  }
  void beginFrame(Text title){
    previousTitle=title;
    oled.noAutoDisplay();
    oled.clear();
    row(0,title);
  }
  void hold(){
    noticeStart=millis();
    showingNotice=true;
  }
#endif
  uint32_t lastSecond = 0;

public:
  void beep(uint16_t hz, uint16_t ms){
    if(BUZZER_VOLUME) sound.playFrequency(hz,ms,BUZZER_VOLUME);
  }
  void hush(){
    if(BUZZER_VOLUME) sound.stopPlaying();
  }
  void begin(){
#if USE_OLED
    oled.setLayout11x4();
#endif
    beep(1200,55);
  }

#if USE_OLED
  // Each distinct idle screen has a unique flash-resident title. Render on
  // transitions only. Messages expire without delaying button/sensor checks.
  void idle(Text title, Text line1=nullptr, Text line2=nullptr, Text line3=nullptr){
    if(showingNotice && (uint32_t)(millis()-noticeStart)<2200) return;
    showingNotice=false;
    if(previousTitle==title) return;
    beginFrame(title);
    row(1,line1); row(2,line2); row(3,line3);
    oled.display();
  }
#endif
  void notice(Text title, Text next, uint16_t hz, uint16_t ms){
#if USE_OLED
    beginFrame(title);
    row(2,next);
    oled.display();
    hold();
#else
    (void)title; (void)next;
#endif
    beep(hz,ms);
  }
  void stopped(Text why, uint16_t steps, uint16_t left, uint16_t right){
    // Caller must have set both PWM commands to zero before this transfer.
#if USE_OLED
    beginFrame(F("STOPPED"));
    row(1,why);
    row(2,F("Steps "));oled.print(steps);
    row(3,F("P "));oled.print(left);oled.print('/');oled.print(right);
    oled.display();
    hold();
#else
    (void)why; (void)steps; (void)left; (void)right;
#endif
    lastSecond=0;
    beep(440,180);
  }
  void countdown(uint32_t remainingMs, Text weight){
    const uint32_t sec=1+(remainingMs-1)/1000;
    if(sec==lastSecond)return;
    lastSecond=sec;
#if USE_OLED
    showingNotice=false;
    beginFrame(F("START IN"));
    row(1,nullptr);oled.print(sec);
    row(2,weight);
    row(3,F("Btn cancel"));
    oled.display();
#else
    (void)weight;
#endif
    beep(1000,65);
  }
  void running(Text weight){
    lastSecond=0;
#if USE_OLED
    beginFrame(F("RUNNING"));
    row(1,weight);
    row(2,F("Btn stops"));
    oled.display();
#else
    (void)weight;
#endif
    // Ends before the first 100 ms policy tick. Do not redraw while driving.
    beep(2000,65);
  }
};
