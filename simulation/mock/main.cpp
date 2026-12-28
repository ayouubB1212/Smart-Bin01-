// Runs a sketch step by step. Commands on stdin, events on stdout:
//   SET entry|level|weight <value>    change what a sensor sees (SET clock: move millis())
//                                     SET next <cm>: one reading of the entry sensor, before the others
//                                     a distance below 0 = broken cable, no answer
//   TX <text>                         send one line to the Arduino
//   RUN <ms>                          let the virtual clock advance
#include "Arduino.h"
#include <iostream>
#include <sstream>

Board board;
SerialPort Serial;
void setup();
void loop();

void event(const char* kind, const std::string& value) {
  printf("%.0f %s %s\n", board.microsNow / 1000, kind, value.c_str());
}

int main() {
  setup();
  std::string line, lcd;
  while (std::getline(std::cin, line)) {
    std::istringstream words(line);
    std::string command, name;
    words >> command;
    if (command == "SET") {
      double value;
      words >> name >> value;
      if (name == "clock") board.clockStart = (uint32_t)value;
      if (name == "next") board.nextEntryCm.push_back(value);
      if (name == "entry") board.entryCm = value;
      if (name == "level") board.levelCm = value;
      if (name == "weight") board.weight = (int)value;
    } else if (command == "TX") {
      std::getline(words >> std::ws, name);
      for (char c : name + "\n") Serial.in.push_back(c);
    } else if (command == "RUN") {
      double ms;
      words >> ms;
      double end = board.microsNow + ms * 1000;
      while (board.microsNow < end) { loop(); board.microsNow += 1000; }
    }
    if (board.lcd[0] + "|" + board.lcd[1] != lcd) {
      lcd = board.lcd[0] + "|" + board.lcd[1];
      event("LCD", lcd);
    }
    printf("DONE %.0f\n", board.microsNow / 1000);
    fflush(stdout);
  }
}
