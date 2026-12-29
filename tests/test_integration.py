"""Run:  python -m unittest discover -v     (the Arduino tests need g++)"""
import shutil
import unittest
from random import Random

from integration.boards import SimulatedBoard
from integration.gate import BottleGate
from simulation.choose_threshold import judge
from simulation.run_demo import BOTTLE_ARRIVES, frames, replay, spans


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
        gate.arduino_says("NO BUSY", wait=10)
        self.assertEqual([gate.update(0.9) for _ in range(15)], [None] * 14 + [90])

    def test_next_bottle_that_follows_at_once(self):
        """The camera never sees an empty entry, but the Arduino says that it is ready again."""
        gate = BottleGate(0.70, 5)
        for _ in range(100):
            gate.update(0.9)
        gate.arduino_says("CLOSE")
        self.assertIsNone(gate.update(0.9))
        gate.arduino_says("READY")
        self.assertIn(90, [gate.update(0.9) for _ in range(100)])

    def test_threshold_in_percent_is_an_error(self):
        with self.assertRaises(ValueError):
            BottleGate(70, 5)


class TestChooseThreshold(unittest.TestCase):
    """judge() says (bottle accepted, tape refused). The scores are real: the demo video."""

    def test_our_setting_is_right_on_the_demo_video(self):
        self.assertEqual(judge(frames(), 0.70, 5), (True, True))

    def test_first_picture_of_the_bottle_is_not_counted_as_tape(self):
        self.assertEqual(judge(frames(), 0.70, 1), (True, True))

    def test_low_threshold_accepts_the_tape(self):
        self.assertEqual(judge(frames(), 0.30, 5), (True, False))

    def test_high_threshold_refuses_the_bottle(self):
        self.assertEqual(judge(frames(), 0.95, 5), (False, True))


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

    def after(self, ms):
        self.board.run(ms)
        return self.board.read()

    def motor_on(self):
        return [v for _, k, v in self.board.events if k == "MOTOR"][-1:] == ["on"]

    def door_open(self):
        return [v for _, k, v in self.board.events if k == "DOOR"][-1] == "open"

    def lcd(self):
        return [v for _, k, v in self.board.events if k == "LCD"][-1]

    # --- normal use ---

    def test_good_bottle_opens_then_crushes_then_ready(self):
        self.assertEqual(self.answer("B87:13"), ["OK 87", "OPEN"])
        self.board.sensors(entry=300)                          # the bottle falls in
        self.assertEqual(self.after(8000), ["CLOSE", "CRUSH", "READY"])
        actions = [(k, v) for _, k, v in self.board.events if k in ("DOOR", "MOTOR")]
        self.assertEqual(actions, [("DOOR", "closed"), ("DOOR", "open"), ("DOOR", "closed"),
                                   ("MOTOR", "on"), ("MOTOR", "off")])

    def test_threshold_is_exact(self):
        self.assertEqual(self.answer("B69:31"), ["NO LOW"])
        self.assertEqual(self.answer("B70:30"), ["OK 70", "OPEN"])

    def test_each_sensor_can_say_no(self):
        for change, reason in [({"entry": 40}, "NO OBJECT"), ({"weight": 800}, "NO WEIGHT"),
                               ({"weight": 0}, "NO WEIGHT"), ({"level": 10}, "NO FULL"),
                               ({"level": 500}, "NO SENSOR")]:
            self.board.sensors(**change)
            self.assertEqual(self.answer("B95:5"), [reason])
            self.board.sensors(entry=8, level=50, weight=200)

    def test_busy_while_working(self):
        self.answer("B90:10")
        self.assertEqual(self.answer("B90:10"), ["NO BUSY"])

    # --- things that go wrong ---

    def test_wrong_wiring_is_noticed(self):
        """Each fault must stop the normal cycle: door open, then motor on."""
        for fault in [("SERVO_PIN  = 8", "SERVO_PIN  = 2"), ("door.attach(SERVO_PIN);", ""),
                      ("WEIGHT_PIN = A0", "WEIGHT_PIN = 3"), ("MOTOR_PIN  = 5", "MOTOR_PIN  = 4"),
                      ("ENTRY_TRIG = 7", "ENTRY_TRIG = 3"), ("LEVEL_ECHO = 10", "LEVEL_ECHO = 4"),
                      ("  digitalWrite(trig, HIGH);", ""), ("pinMode(MOTOR_PIN, OUTPUT);", "")]:
            board = SimulatedBoard(fault=fault)
            board.sensors(entry=8, level=50, weight=200)
            board.send(90)
            board.run(100)
            board.sensors(entry=300)
            board.run(8000)
            worked = ("DOOR", "open") in [e[1:] for e in board.events] and ("MOTOR", "on") in [e[1:] for e in board.events]
            board.close()
            self.assertFalse(worked, fault)

    def test_hand_while_crushing_stops_the_motor(self):
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.after(2000)
        self.assertTrue(self.motor_on())
        self.board.sensors(entry=5)                            # a hand
        self.assertEqual(self.after(50), ["STOP"])
        self.assertFalse(self.motor_on())
        self.assertTrue(self.door_open())
        self.after(5000)
        self.assertFalse(self.motor_on())                      # still there: still off
        self.board.sensors(entry=300)
        self.assertEqual(self.after(8000), ["CLOSE", "CRUSH", "READY"])

    def test_hand_while_the_door_closes_opens_it_again(self):
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.assertEqual(self.after(1200), ["CLOSE"])
        self.board.sensors(entry=5)
        self.assertEqual(self.after(50), ["OPEN"])
        self.assertTrue(self.door_open())

    def test_motor_never_runs_with_something_at_the_entry(self):
        """2000 random entries, about 3 simulated hours."""
        random = Random(1)
        for _ in range(2000):
            hand = random.random() < 0.5
            self.board.sensors(entry=random.uniform(3, 9) if hand else 300)
            self.board.send(90)
            self.board.run(50)                                 # time to react
            self.assertFalse(hand and self.motor_on())
            self.board.run(random.randint(0, 10000))
            self.assertFalse(hand and self.motor_on())
        self.assertGreater(sum(k == "MOTOR" and v == "on" for _, k, v in self.board.events), 100)

    def test_bottle_that_stays_is_not_crushed(self):
        self.answer("B90:10")
        self.assertEqual(self.after(60000), ["GIVE UP"])
        self.assertFalse(self.motor_on())
        self.assertTrue(self.door_open())                      # maybe a hand: the door waits
        self.board.sensors(entry=300)
        self.assertEqual(self.after(8000), ["CLOSE", "READY"])
        self.assertFalse(self.door_open())
        self.assertFalse(any(k == "MOTOR" and v == "on" for _, k, v in self.board.events))

    def test_hand_that_comes_back_after_giving_up(self):
        self.answer("B90:10")
        self.after(12000)
        self.board.sensors(entry=300)
        self.after(1200)                                       # the door is closing
        self.board.sensors(entry=5)
        self.after(50)
        self.assertTrue(self.door_open())
        self.board.sensors(entry=300)
        self.after(8000)
        self.assertFalse(any(k == "MOTOR" and v == "on" for _, k, v in self.board.events))

    def test_bottle_after_giving_up_is_crushed(self):
        self.answer("B90:10")
        self.after(12000)
        self.board.sensors(entry=300)
        self.after(8000)
        self.board.sensors(entry=8)
        self.after(1500)
        self.assertEqual(self.answer("B90:10"), ["OK 90", "OPEN"])
        self.board.sensors(entry=300)
        self.assertEqual(self.after(8000), ["CLOSE", "CRUSH", "READY"])

    def test_bottle_put_back_before_ready_is_refused(self):
        self.answer("B90:10")
        self.after(12000)                                      # the bottle stays: "Take it back"
        self.board.sensors(entry=300)
        self.after(2000)                                       # taken back, the door has closed
        self.assertIn("Try again", self.lcd())
        self.board.sensors(entry=8)                            # put back before "Ready"
        self.after(1500)
        self.assertEqual(self.answer("B90:10"), ["NO SAME"])
        self.assertIn("Clear the entry", self.lcd())
        self.assertFalse(self.door_open())

    def test_bottle_that_stays_is_not_accepted_twice(self):
        self.answer("B90:10")
        self.after(12000)                                      # the bottle never moved
        self.assertEqual(self.answer("B90:10"), ["NO BUSY"])
        self.board.sensors(entry=300)
        self.after(300)                                        # one short sensor mistake
        self.board.sensors(entry=8)
        self.assertEqual(self.answer("B90:10"), ["NO BUSY"])
        self.board.sensors(entry=300)
        self.after(4000)                                       # really gone, and the door has closed
        self.board.sensors(entry=8)
        self.assertEqual(self.answer("B90:10"), ["OK 90", "OPEN"])

    def test_cycle_is_the_same_when_millis_starts_again_from_0(self):
        """It happens every 49.7 days. Here: at 24 different moments of the cycle."""
        for before in range(0, 12000, 500):
            self.board.sensors(clock=(2 ** 32 - before - self.board.now) % 2 ** 32, entry=300)
            self.after(100)
            self.board.sensors(entry=8)
            self.after(100)
            answers = self.answer("B90:10") + self.after(1000)
            self.board.sensors(entry=300)
            answers += self.after(2000)
            self.board.sensors(entry=5)
            answers += self.after(1000)
            self.board.sensors(entry=300)
            answers += self.after(8000)
            self.assertEqual(answers, ["OK 90", "OPEN", "CLOSE", "CRUSH", "STOP", "CLOSE", "CRUSH", "READY"], before)

    def test_lcd_is_never_used_while_the_motor_is_on(self):
        """If the LCD cable fails, the I2C library can wait forever: the motor would stay on."""
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.after(8000)
        self.assertEqual([v for _, k, v in self.board.events if k == "RISK"], [])

    def test_hand_is_seen_during_serial_noise(self):
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.after(2000)
        self.assertTrue(self.motor_on())
        for _ in range(500):
            self.board.send_text("x")
        self.board.sensors(entry=5)
        start = self.board.now
        self.after(10000)
        motor_off = [t for t, k, v in self.board.events if (k, v) == ("MOTOR", "off")]
        self.assertLess(motor_off[-1] - start, 100)

    def test_one_wrong_echo_does_not_open_the_door(self):
        for position in range(4):
            self.board.sensors(entry=50)                       # the bottle is seen, but too far
            self.after(1500)
            for i in range(4):
                self.board.sensors(next=8 if i == position else 50)
            self.assertEqual(self.answer("B90:10")[0], "NO OBJECT", position)
            self.assertEqual(self.after(3000), [], position)

    def test_bottle_that_arrives_between_two_measurements(self):
        """The door must not open and close at once."""
        for readings in ([], [300], [300] * 2, [300] * 3, [300] * 4, [8, 8, 8, 300], [300, 8, 8, 8, 300]):
            board = SimulatedBoard()
            self.addCleanup(board.close)
            board.sensors(entry=300, level=50, weight=200)
            board.run(1500)
            for cm in readings:
                board.sensors(next=cm)
            board.sensors(entry=8)
            board.send(90)
            board.run(500)
            self.assertNotIn("CLOSE", board.read(), readings)

    def test_entry_sensor_breaks_after_the_door_opened(self):
        self.answer("B90:10")
        self.board.sensors(entry=-1)
        self.assertEqual(self.after(20000), ["GIVE UP"])
        self.assertFalse(self.motor_on())
        self.assertTrue(self.door_open())                      # blind: it cannot know if a hand is there

    def test_entry_sensor_breaks_while_crushing(self):
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.after(2000)
        self.assertTrue(self.motor_on())
        self.board.sensors(entry=-1)
        self.after(100)
        self.assertFalse(self.motor_on())

    def test_broken_sensor_never_opens_the_door(self):
        self.board.sensors(entry=-1)
        self.assertEqual(self.answer("B90:10"), ["NO SENSOR"])
        self.board.sensors(entry=8, level=-1)
        self.assertEqual(self.answer("B90:10"), ["NO SENSOR"])

    def test_empty_room_in_front_of_the_sensor(self):
        """Nothing in range is not the same as a broken cable: the normal cycle must work."""
        self.answer("B90:10")
        self.board.sensors(entry=500)
        self.assertEqual(self.after(8000), ["CLOSE", "CRUSH", "READY"])

    def test_next_bottle_can_arrive_during_thank_you(self):
        self.answer("B90:10")
        self.board.sensors(entry=300)
        self.after(4500)                                       # crushing is finished, not yet "Ready"
        self.assertFalse(self.motor_on())
        self.board.sensors(entry=8)
        self.assertEqual(self.after(1500), ["READY"])
        self.assertEqual(self.answer("B90:10"), ["OK 90", "OPEN"])

    def test_lcd_says_why_the_bin_is_blocked(self):
        self.answer("B90:10")
        self.after(12000)                                      # the bottle never moved
        self.answer("B90:10")
        self.assertIn("Take it back", self.lcd())
        self.board.sensors(entry=300)
        self.after(4000)
        self.assertIn("Ready", self.lcd())

    def test_camera_stops_door_stays_closed(self):
        self.assertEqual(self.after(60000), [])
        self.assertFalse(self.door_open())

    def test_bad_messages_never_open_the_door(self):
        for text in ["B", "B:", "B87", "B87:", "B87:12", "B101:0", "B-5:105", "87:13", "BOTTLE", "B8x:13",
                     "B87:13:0", "B99999999999999", "b87:13", "B0870:130"]:
            self.assertEqual(self.answer(text), ["NO FORMAT"], text)

    def test_any_wrong_or_missing_character_is_noticed(self):
        good = "B87:13"
        for i in range(len(good)):
            damaged = [good[:i] + chr(c) + good[i + 1:] for c in range(33, 127) if chr(c) != good[i]]
            for text in damaged + [good[:i] + good[i + 1:]]:
                self.assertEqual(self.answer(text), ["NO FORMAT"], text)

    def test_two_messages_glued_together(self):
        self.assertEqual(self.answer("B87:13B87:13"), ["NO FORMAT"])
        self.assertEqual(self.answer("B87:13"), ["OK 87", "OPEN"])


@unittest.skipUnless(shutil.which("g++"), "g++ is not installed")
class TestDemo(unittest.TestCase):
    """The table and the chart of the README."""

    def test_old_code_runs_the_motor_for_the_tape(self):
        events, _ = replay("SmartBin_Controller", use_camera=False)
        self.assertLess(spans(events, "MOTOR", "on")[0][0], BOTTLE_ARRIVES)

    def test_new_code_opens_then_crushes_for_the_bottle_only(self):
        events, _ = replay("SmartBin_Vision", use_camera=True)
        [(opened, closed)] = spans(events, "DOOR", "open")
        [(motor_on, _)] = spans(events, "MOTOR", "on")
        self.assertLess(BOTTLE_ARRIVES, opened)
        self.assertLess(closed, motor_on)


if __name__ == "__main__":
    unittest.main()
