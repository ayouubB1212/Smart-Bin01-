// Smart Bin with camera check.
// The door opens only if the camera AND the sensors agree:
//   1. the PC says "bottle" with at least MIN_CONFIDENCE %
//   2. the entry sensor sees an object
//   3. the object is light enough (an empty bottle)
//   4. the bin is not full
// The crusher starts only when the entry is empty. If something comes back while it runs,
// it stops and the door opens again. If something stays for 10 s, it may be a hand: the door stays open
// until the entry is empty, then it closes without crushing.
// (Software is not enough for real safety: a real bin also needs a switch on the door.)
//
// Serial, 9600 baud, one message per line:
//   PC -> Arduino : B87:13     bottle, 87 % sure. 87 + 13 = 100 proves that the message is not damaged.
//   Arduino -> PC : OK 87      or   NO LOW | NO OBJECT | NO WEIGHT | NO FULL | NO SAME | NO BUSY
//                                      NO FORMAT | NO SENSOR
//                   OPEN, CLOSE, CRUSH, STOP, GIVE UP, READY   (what the bin is doing)
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <Servo.h>

LiquidCrystal_I2C lcd(0x27, 16, 2);
Servo door;

// Same wiring as the hackathon prototype
const int WEIGHT_PIN = A0;                       // potentiometer: simulated weight
const int LEVEL_TRIG = 9,  LEVEL_ECHO = 10;      // how full the bin is
const int ENTRY_TRIG = 7,  ENTRY_ECHO = 6;       // object in front of the door
const int SERVO_PIN  = 8;
const int MOTOR_PIN  = 5;                        // through a motor driver, never directly

const int   MIN_CONFIDENCE = 70;                 // percent
const float ENTRY_CM       = 10.0, ENTRY_CLEAR_CM = 30.0;
const float FULL_CM        = 12.5;     // distance to the bottles: 70 = empty bin
const int   WEIGHT_MIN     = 20,   WEIGHT_MAX = 350;   // raw potentiometer values, not grams
const unsigned long CLOSE_MS = 500, CRUSH_MS = 2500, PAUSE_MS = 1000;
const unsigned long CLEAR_MS = 1000;             // the entry must stay empty this long
const unsigned long GIVE_UP_MS = 10000;          // something stays at the entry: keep the door open, do not crush
const float MAX_CM = 300.0;                      // a longer distance means: nothing in range

enum State { READY, OPEN, HELD, CLOSING, CRUSH, PAUSE };
State state = READY;
unsigned long since = 0;                         // when the current state started
unsigned long lastSeen = 0;                      // last time something was at the entry
bool sameObject = false;                         // the last accepted object has not left yet
bool givenUp = false;                            // it stayed too long at the entry: do not crush
char message[9];
byte length = 0;
bool tooLong = false;

void setup() {
  Serial.begin(9600);
  pinMode(LEVEL_TRIG, OUTPUT); pinMode(LEVEL_ECHO, INPUT);
  pinMode(ENTRY_TRIG, OUTPUT); pinMode(ENTRY_ECHO, INPUT);
  pinMode(MOTOR_PIN, OUTPUT);
  digitalWrite(MOTOR_PIN, LOW);
  door.attach(SERVO_PIN);
  door.write(0);
  lcd.init();
  lcd.backlight();
  show("Ready");
}

void loop() {
  readSerial();                                  // first: what follows must know that the door has opened
  if (distanceCm(ENTRY_TRIG, ENTRY_ECHO) < ENTRY_CLEAR_CM) lastSeen = millis();
  bool entryClear = millis() - lastSeen >= CLEAR_MS;
  if (entryClear && state == READY && sameObject) {
    sameObject = false;
    show("Ready");
  }

  unsigned long elapsed = millis() - since;      // still right when millis() starts again from 0
  bool cameBack = millis() - lastSeen < elapsed; // seen since the current state started

  if (state == OPEN && entryClear) {
    door.write(0);
    enter(CLOSING, "Closing", "CLOSE");
  } else if (state == OPEN && elapsed >= GIVE_UP_MS) {
    givenUp = true;                              // maybe a hand: never close the door on it
    enter(HELD, "Take it back", "GIVE UP");
  } else if (state == HELD && entryClear) {
    door.write(0);
    enter(CLOSING, "Closing", "CLOSE");
  } else if (state == CLOSING && cameBack) {
    door.write(90);
    enter(OPEN, "Hands away", "OPEN");
  } else if (state == CLOSING && elapsed >= CLOSE_MS && givenUp) {
    givenUp = false;
    enter(PAUSE, "Try again", NULL);
  } else if (state == CLOSING && elapsed >= CLOSE_MS) {
    enter(CRUSH, "Crushing", "CRUSH");           // before the motor: a broken LCD can block the sketch
    digitalWrite(MOTOR_PIN, HIGH);
  } else if (state == CRUSH && cameBack) {
    digitalWrite(MOTOR_PIN, LOW);                // a hand? stop first, then open
    door.write(90);
    enter(OPEN, "Hands away", "STOP");
  } else if (state == CRUSH && elapsed >= CRUSH_MS) {
    digitalWrite(MOTOR_PIN, LOW);
    sameObject = false;                          // crushed: the next object is a new one
    enter(PAUSE, "Thank you!", NULL);
  } else if (state == PAUSE && elapsed >= PAUSE_MS) {
    enter(READY, "Ready", "READY");
  }
}

// Collect characters until the end of the line, without blocking the loop
void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      message[length] = '\0';
      if (tooLong) refuse("FORMAT", NULL);
      else if (length > 0) decide(message);
      length = 0;
      tooLong = false;
      return;                                    // one line per loop: look at the sensors again
    } else if (length < sizeof(message) - 1) {
      message[length++] = c;
    } else {
      tooLong = true;
    }
  }
}

// The one place that decides whether the door may open
void decide(const char* text) {
  int confidence = parseConfidence(text);
  if (confidence < 0)                    { refuse("FORMAT", NULL);           return; }
  if (state != READY)                    { refuse("BUSY",   NULL);           return; }
  if (confidence < MIN_CONFIDENCE)       { refuse("LOW",    "Not a bottle"); return; }
  if (distanceCm(ENTRY_TRIG, ENTRY_ECHO) == 0) { refuse("SENSOR", "Check sensor"); return; }
  if (sameObject)                        { refuse("SAME",   "Clear the entry"); return; }
  float level = distanceCm(LEVEL_TRIG, LEVEL_ECHO);
  if (level == 0 || level >= MAX_CM)     { refuse("SENSOR", "Check sensor"); return; }
  if (level <= FULL_CM)                  { refuse("FULL",   "Bin full");     return; }
  if (!objectAtEntry())                  { refuse("OBJECT", "Come closer");  return; }
  int weight = analogRead(WEIGHT_PIN);
  if (weight <= WEIGHT_MIN || weight > WEIGHT_MAX)   { refuse("WEIGHT", "Empty it first"); return; }

  Serial.print("OK ");
  Serial.println(confidence);
  door.write(90);
  sameObject = true;
  lastSeen = millis();                           // the bottle is there: the door must not close at once
  enter(OPEN, "Bottle OK", "OPEN");
}

// Two measurements, because one echo can be wrong
bool objectAtEntry() {
  float first = distanceCm(ENTRY_TRIG, ENTRY_ECHO);
  delay(30);
  float second = distanceCm(ENTRY_TRIG, ENTRY_ECHO);
  return first > 0 && first <= ENTRY_CM && second > 0 && second <= ENTRY_CM;
}

// "B87:13" -> 87. Anything else -> -1
int parseConfidence(const char* text) {
  if (text[0] != 'B') return -1;
  int numbers[2] = {0, 0}, digits[2] = {0, 0}, part = 0;
  for (int i = 1; text[i] != '\0'; i++) {
    if (text[i] == ':' && part == 0) {
      part = 1;
    } else if (text[i] >= '0' && text[i] <= '9' && digits[part] < 3) {
      numbers[part] = numbers[part] * 10 + (text[i] - '0');
      digits[part]++;
    } else {
      return -1;
    }
  }
  bool complete = digits[0] > 0 && digits[1] > 0;
  return complete && numbers[0] + numbers[1] == 100 ? numbers[0] : -1;
}

void refuse(const char* reason, const char* lcdText) {
  Serial.print("NO ");
  Serial.println(reason);
  if (lcdText != NULL) show(lcdText);
}

void enter(State next, const char* lcdText, const char* serialText) {
  state = next;
  since = millis();
  show(lcdText);
  if (serialText != NULL) Serial.println(serialText);
}

void show(const char* text) {
  lcd.setCursor(0, 0);
  lcd.print("                ");
  lcd.setCursor(0, 0);
  lcd.print(text);
}

// Nothing in range: the HC-SR04 still answers, with a long pulse (about 38 ms).
// No answer at all (broken cable) gives 0 cm: like a hand on the sensor, so the motor cannot run.
float distanceCm(int trig, int echo) {
  digitalWrite(trig, LOW);
  delayMicroseconds(2);
  digitalWrite(trig, HIGH);
  delayMicroseconds(10);
  digitalWrite(trig, LOW);
  return pulseIn(echo, HIGH, 50000) * 0.0343 / 2.0;
}
