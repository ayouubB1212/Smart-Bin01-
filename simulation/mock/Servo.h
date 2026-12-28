#pragma once
#include "Arduino.h"
struct Servo {
  bool attached = false;
  void attach(int pin) { attached = pin == 8; }
  void detach() { attached = false; }
  void write(int angle) {
    if (!attached) return;
    if (angle != board.servo) event("DOOR", angle > 0 ? "open" : "closed");
    board.servo = angle;
  }
};
