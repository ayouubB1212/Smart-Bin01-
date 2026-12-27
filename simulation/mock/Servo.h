#pragma once
#include "Arduino.h"
struct Servo {
  void attach(int) {}
  void detach() {}
  void write(int angle) {
    if (angle != board.servo) event("DOOR", angle > 0 ? "open" : "closed");
    board.servo = angle;
  }
};
