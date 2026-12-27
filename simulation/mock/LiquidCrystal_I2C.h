#pragma once
#include "Arduino.h"
struct LiquidCrystal_I2C {
  int col = 0, row = 0;
  LiquidCrystal_I2C(int, int, int) {}
  void init() {}
  void backlight() {}
  void clear() { board.lcd[0] = board.lcd[1] = std::string(16, ' '); }
  void setCursor(int c, int r) { col = c; row = r; }
  void print(const char* s) { for (; *s && col < 16; s++) board.lcd[row][col++] = *s; }
};
