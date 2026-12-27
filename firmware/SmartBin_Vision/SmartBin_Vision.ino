// Smart Bin with camera check.
// The door opens only if the camera AND the sensors agree:
//   1. the PC says "bottle" with at least MIN_CONFIDENCE %
//   2. the entry sensor sees an object
//   3. the object is light enough (an empty bottle)
//   4. the bin is not full
// After one bottle, the entry must be empty again before the next one.
//
// Serial, 9600 baud, one message per line:
//   PC -> Arduino : B87        (bottle seen, 87 % confidence)
//   Arduino -> PC : OK 87      or   NO LOW | NO OBJECT | NO WEIGHT | NO FULL | NO SAME | NO BUSY | NO FORMAT
//                   OPEN, CRUSH, READY   (what the bin is doing)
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
const float EMPTY_CM       = 70.0, FULL_CM = 12.5;
const int   WEIGHT_MIN     = 20,   WEIGHT_MAX = 350;   // raw potentiometer values, not grams
const unsigned long OPEN_MS = 1500, CRUSH_MS = 2500, PAUSE_MS = 1000;

enum State { READY, OPEN, CRUSH, PAUSE };
State state = READY;
bool sameObject = false;                         // the last bottle is still at the entry
unsigned long since = 0;                         // when the current state started
char message[8];
byte length = 0;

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
  readSerial();
  unsigned long elapsed = millis() - since;      // still right when millis() wraps around

  if (state == OPEN && elapsed >= OPEN_MS) {
    door.write(0);
    digitalWrite(MOTOR_PIN, HIGH);
    enter(CRUSH, "Crushing", "CRUSH");
  } else if (state == CRUSH && elapsed >= CRUSH_MS) {
    digitalWrite(MOTOR_PIN, LOW);
    enter(PAUSE, "Thank you!", NULL);
  } else if (state == PAUSE && elapsed >= PAUSE_MS) {
    enter(READY, "Ready", "READY");
  }

  if (sameObject && state != OPEN && distanceCm(ENTRY_TRIG, ENTRY_ECHO) >= ENTRY_CLEAR_CM) {
    sameObject = false;
  }
}

// Collect characters until the end of the line, without blocking the loop
void readSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      message[length] = '\0';
      if (length > 0) decide(message);
      length = 0;
    } else if (length < sizeof(message) - 1) {
      message[length++] = c;
    }
  }
}

// The one place that decides whether the door may open
void decide(const char* text) {
  int confidence = parseConfidence(text);
  if (confidence < 0)                    { refuse("FORMAT", "Bad message");  return; }
  if (state != READY)                    { refuse("BUSY",   NULL);           return; }
  if (confidence < MIN_CONFIDENCE)       { refuse("LOW",    "Not a bottle"); return; }
  if (sameObject)                        { refuse("SAME",   NULL);           return; }
  if (fillPercent() >= 100)              { refuse("FULL",   "Bin full");     return; }
  if (distanceCm(ENTRY_TRIG, ENTRY_ECHO) > ENTRY_CM) { refuse("OBJECT", "Come closer"); return; }
  int weight = analogRead(WEIGHT_PIN);
  if (weight <= WEIGHT_MIN || weight > WEIGHT_MAX)   { refuse("WEIGHT", "Empty it first"); return; }

  Serial.print("OK ");
  Serial.println(confidence);
  door.write(90);
  sameObject = true;
  enter(OPEN, "Bottle OK", "OPEN");
}

// "B87" -> 87. Anything else -> -1
int parseConfidence(const char* text) {
  if (text[0] != 'B' || text[1] == '\0') return -1;
  int value = 0;
  for (int i = 1; text[i] != '\0'; i++) {
    if (text[i] < '0' || text[i] > '9') return -1;
    value = value * 10 + (text[i] - '0');
    if (value > 100) return -1;
  }
  return value;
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

float fillPercent() {
  float cm = distanceCm(LEVEL_TRIG, LEVEL_ECHO);
  return constrain((EMPTY_CM - cm) / (EMPTY_CM - FULL_CM) * 100.0, 0.0, 100.0);
}

float distanceCm(int trig, int echo) {
  digitalWrite(trig, LOW);
  delayMicroseconds(2);
  digitalWrite(trig, HIGH);
  delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  return us == 0 ? 300.0 : us * 0.0343 / 2.0;    // no echo = nothing there
}
