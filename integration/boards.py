"""The Arduino, real or simulated, behind the same two methods: send() and read()."""
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOCK = ROOT / "simulation" / "mock"


def bottle_message(percent):
    """87 -> "B87:13". The two numbers must add up to 100, so a damaged message is noticed."""
    return f"B{percent}:{100 - percent}"


class RealBoard:
    """A real Arduino on a USB port, for example COM3 or /dev/ttyACM0."""

    def __init__(self, port):
        import time
        import serial                          # pip install pyserial
        self.port = serial.Serial(port, 9600, timeout=0)
        time.sleep(2)                          # the Arduino restarts when the port opens
        self.buffer = ""

    def send(self, percent):
        self.port.write((bottle_message(percent) + "\n").encode())

    def read(self):
        self.buffer += self.port.read(256).decode(errors="ignore")
        *lines, self.buffer = self.buffer.split("\n")
        return [line.strip() for line in lines if line.strip()]


class SimulatedBoard:
    """The real .ino file, compiled for the PC and run on a virtual clock (needs g++)."""

    def __init__(self, sketch="SmartBin_Vision", fault=("", "")):
        """fault = (right text, wrong text): breaks the sketch on purpose, to check that a test sees it."""
        source = (ROOT / "firmware" / sketch / f"{sketch}.ino").read_text(encoding="utf-8")
        if fault[0] not in source:
            raise ValueError(f"{fault[0]} is not in the sketch")
        source = source.replace(*fault, 1)
        source = source.replace("unsigned long", "uint32_t")   # 32 bits, as on the Arduino
        # The Arduino IDE declares functions for you; plain C++ does not.
        functions = re.findall(r"^((?:void|int|float|bool) \w+\([^)]*\)) \{", source, re.M)
        enums = re.findall(r"^enum \w+ \{[^}]*\};", source, re.M)
        for text in enums:
            source = source.replace(text, "")
        self.folder = tempfile.TemporaryDirectory()
        code = Path(self.folder.name) / "sketch.cpp"
        code.write_text("\n".join(['#include "Arduino.h"', *enums, *(f + ";" for f in functions), source]),
                        encoding="utf-8")
        program = Path(self.folder.name) / "sketch"
        subprocess.run(["g++", "-std=c++17", "-I", str(MOCK), str(code), str(MOCK / "main.cpp"),
                        "-o", str(program)], check=True)
        self.process = subprocess.Popen([str(program)], stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, text=True, encoding="utf-8")
        self.events, self.unread, self.now = [], [], 0

    def _command(self, text):
        self.process.stdin.write(text + "\n")
        self.process.stdin.flush()
        for line in self.process.stdout:
            first, second, *rest = line.rstrip("\n").split(" ", 2)
            if first == "DONE":
                self.now = int(second)
                return
            self.events.append((int(first), second, rest[0] if rest else ""))
            if second == "SERIAL":
                self.unread.append(rest[0])

    def sensors(self, **values):               # entry (cm), level (cm), weight (0-1023)
        for name, value in values.items():
            self._command(f"SET {name} {value}")

    def run(self, ms):
        self._command(f"RUN {ms}")

    def send(self, percent):
        self._command("TX " + bottle_message(percent))

    def send_text(self, text):
        self._command(f"TX {text}")

    def read(self):
        lines, self.unread = self.unread, []
        return lines

    def close(self):
        self.process.stdin.close()
        self.process.wait()
        self.process.stdout.close()
        self.folder.cleanup()
