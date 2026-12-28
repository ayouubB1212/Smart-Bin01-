// Just enough of the Arduino world to run a sketch on a PC, with its own virtual clock.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <string>

typedef unsigned char byte;
enum { LOW = 0, HIGH = 1, INPUT = 0, OUTPUT = 1, A0 = 14 };

struct Board {
  double microsNow = 0;
  uint32_t clockStart = 0;                 // to test what happens when millis() starts again from 0
  double entryCm = 300, levelCm = 70;
  std::deque<double> nextEntryCm;          // the next readings of the entry sensor, before entryCm
  int weight = 0;
  int pins[20] = {0}, modes[20] = {0};
  bool pulsed[20] = {false};               // this trigger pin has just asked for a measurement
  int servo = -1;
  std::string lcd[2] = {std::string(16, ' '), std::string(16, ' ')};
};
extern Board board;
void event(const char* kind, const std::string& value);

inline uint32_t millis() { return board.clockStart + (uint32_t)(board.microsNow / 1000); }
inline void delay(unsigned long ms) { board.microsNow += ms * 1000.0; }
inline void delayMicroseconds(unsigned int us) { board.microsNow += us; }
inline void pinMode(int pin, int mode) { board.modes[pin] = mode; }
inline int analogRead(int pin) { return pin == A0 ? board.weight : 0; }
inline void digitalWrite(int pin, int value) {
  if (board.modes[pin] != OUTPUT) return;                    // like a real pin: too weak to drive anything
  if (value) board.pulsed[pin] = true;
  if (pin == 5 && board.pins[pin] != value) event("MOTOR", value ? "on" : "off");
  board.pins[pin] = value;
}
inline long pulseIn(int pin, int, unsigned long timeout) {   // trigger 7, echo 6 = entry. 9, 10 = level
  int trigger = pin == 6 ? 7 : pin == 10 ? 9 : 0;
  if (!board.pulsed[trigger]) { board.microsNow += timeout; return 0; }
  board.pulsed[trigger] = false;
  double cm = pin == 6 ? board.entryCm : board.levelCm;
  if (pin == 6 && !board.nextEntryCm.empty()) { cm = board.nextEntryCm.front(); board.nextEntryCm.pop_front(); }
  double us = cm > 400 ? 38000 : cm * 2 / 0.0343;             // nothing in range: HC-SR04 sends 38 ms
  if (cm < 0 || us > timeout) { board.microsNow += timeout; return 0; }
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
  void print(const char* s) { out += s; delay(strlen(s)); }     // 9600 baud: about 1 ms per character
  void print(int v) { print(std::to_string(v).c_str()); }
  template <class T> void println(T v) { print(v); event("SERIAL", out); out.clear(); }
};
extern SerialPort Serial;
