// Just enough of the Arduino world to run a sketch on a PC, with its own virtual clock.
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>

typedef unsigned char byte;
enum { LOW = 0, HIGH = 1, INPUT = 0, OUTPUT = 1, A0 = 14 };

struct Board {
  double microsNow = 0;
  double entryCm = 300, levelCm = 70;
  int weight = 0;
  int pins[20] = {0};
  int servo = -1;
  std::string lcd[2] = {std::string(16, ' '), std::string(16, ' ')};
};
extern Board board;
void event(const char* kind, const std::string& value);

inline unsigned long millis() { return (unsigned long)(board.microsNow / 1000); }
inline void delay(unsigned long ms) { board.microsNow += ms * 1000.0; }
inline void delayMicroseconds(unsigned int us) { board.microsNow += us; }
inline void pinMode(int, int) {}
inline int analogRead(int) { return board.weight; }
inline void digitalWrite(int pin, int value) {
  if (pin == 5 && board.pins[pin] != value) event("MOTOR", value ? "on" : "off");
  board.pins[pin] = value;
}
inline long pulseIn(int pin, int, unsigned long timeout) {   // echo 6 = entry, 10 = level
  double us = (pin == 6 ? board.entryCm : board.levelCm) * 2 / 0.0343;
  if (us > timeout) { board.microsNow += timeout; return 0; }
  board.microsNow += us;
  return (long)us;
}
template <class T, class L, class H> T constrain(T x, L low, H high) {
  return x < low ? (T)low : x > high ? (T)high : x;
}

struct SerialPort {
  std::deque<char> in;
  std::string out;
  void begin(long) {}
  int available() { return (int)in.size(); }
  int read() { char c = in.front(); in.pop_front(); return c; }
  void print(const char* s) { out += s; }
  void print(int v) { out += std::to_string(v); }
  template <class T> void println(T v) { print(v); event("SERIAL", out); out.clear(); }
};
extern SerialPort Serial;
