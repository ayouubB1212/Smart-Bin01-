"""Run:  python -m unittest discover -v     (the Arduino tests need g++)"""
import shutil
import unittest

from integration.boards import SimulatedBoard
from integration.gate import BottleGate


class TestGate(unittest.TestCase):
    def run_gate(self, confidences):
        gate = BottleGate(0.70, 5)
        return [p for p in map(gate.update, confidences) if p is not None]

    def test_tape_is_ignored(self):
        self.assertEqual(self.run_gate([0.58] * 100), [])

    def test_one_lucky_frame_is_not_enough(self):
        self.assertEqual(self.run_gate([0.2, 0.95, 0.2] * 20), [])

    def test_one_yes_per_bottle(self):
        self.assertEqual(self.run_gate([0.90] * 50 + [0.0] * 10 + [0.80] * 50), [90, 80])

    def test_can_retry_after_refusal(self):
        gate = BottleGate(0.70, 5)
        for _ in range(5):
            gate.update(0.9)
        gate.refused(wait=10)
        self.assertEqual([gate.update(0.9) for _ in range(15)], [None] * 14 + [90])


@unittest.skipUnless(shutil.which("g++"), "g++ is not installed")
class TestFirmware(unittest.TestCase):
    def setUp(self):
        self.board = SimulatedBoard()
        self.board.sensors(entry=8, level=50, weight=200)     # good bottle, bin half empty
        self.addCleanup(self.board.close)

    def answer(self, text):
        self.board.send_text(text)
        self.board.run(10)
        return self.board.read()

    def test_good_bottle_opens_then_crushes_then_ready(self):
        self.assertEqual(self.answer("B87"), ["OK 87", "OPEN"])
        self.board.run(6000)
        self.assertEqual(self.board.read(), ["CRUSH", "READY"])
        actions = [(k, v) for _, k, v in self.board.events if k in ("DOOR", "MOTOR")]
        self.assertEqual(actions, [("DOOR", "closed"), ("DOOR", "open"), ("DOOR", "closed"),
                                   ("MOTOR", "on"), ("MOTOR", "off")])

    def test_threshold_is_exact(self):
        self.assertEqual(self.answer("B69"), ["NO LOW"])
        self.assertEqual(self.answer("B70"), ["OK 70", "OPEN"])

    def test_each_sensor_can_say_no(self):
        for change, reason in [({"entry": 40}, "NO OBJECT"), ({"weight": 800}, "NO WEIGHT"),
                               ({"weight": 0}, "NO WEIGHT"), ({"level": 10}, "NO FULL")]:
            self.board.sensors(**change)
            self.assertEqual(self.answer("B95"), [reason])
            self.board.sensors(entry=8, level=50, weight=200)

    def test_busy_while_working(self):
        self.answer("B90")
        self.assertEqual(self.answer("B90"), ["NO BUSY"])

    def test_same_bottle_never_counts_twice(self):
        self.answer("B90")
        self.board.run(6000)
        self.board.read()
        self.assertEqual(self.answer("B90"), ["NO SAME"])
        self.board.sensors(entry=300)
        self.board.run(200)
        self.board.sensors(entry=8)
        self.assertEqual(self.answer("B90"), ["OK 90", "OPEN"])

    def test_bad_messages_never_open_the_door(self):
        for text in ["B", "B101", "B-5", "87", "BOTTLE", "B8x", "B99999999999999", "b90"]:
            self.assertEqual(self.answer(text), ["NO FORMAT"], text)


if __name__ == "__main__":
    unittest.main()
