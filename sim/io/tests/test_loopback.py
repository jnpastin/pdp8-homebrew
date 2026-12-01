"""The loop-back jumper on a KL8E, with no CPU.

The KL8E is driven at the external-IOT interface by `iot()` from test_kl8e.py. `boundary()` plays
an instruction boundary at a simulated time: the KL8E's `at_boundary`, then the jumper's, in
device-list order. At 1200 baud a bit is 833,333 ns, a frame 10 bits, and a character reaches the
receiver when the teleprinter flag sets, 9.25 bit times (7,708,333 ns) after its start bit.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdp8_io.kl8e import KEYBOARD, KL8E, TELEPRINTER
from pdp8_io.loopback import LoopbackJumper
from test_kl8e import iot

TLS, KRB = 6, 6
ARRIVAL = 7_708_333            # round(9.25 * 1e9 / 1200)
FRAME = 8_333_333              # round(10 * 1e9 / 1200)


def wired(baud=1200):
    kl = KL8E(baud=baud)
    return kl, LoopbackJumper(kl)


def boundary(kl, jumper, now):
    kl.at_boundary(now)
    jumper.at_boundary(now)


class Delivery(unittest.TestCase):
    def test_a_character_arrives_receive_bits_after_its_start(self):
        kl, j = wired()
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)                                    # the character starts at 0
        boundary(kl, j, ARRIVAL - 1)
        self.assertEqual(kl.keyboard_flag, 0)
        boundary(kl, j, ARRIVAL)
        self.assertEqual((kl.keyboard_flag, kl.keyboard_buffer, j.looped), (1, 0o301, [0o301]))

    def test_the_receiver_flag_sets_with_the_teleprinter_flag(self):
        # D2AB PRG1 routine 12 reads KRB after TSF with no KSF; routine 6 (§8.2): within one frame.
        kl, j = wired()
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)
        self.assertEqual(kl.output_due, j.in_flight[0][0])
        self.assertLessEqual(j.in_flight[0][0], FRAME)

    def test_a_character_waiting_for_the_line_arrives_after_its_own_start(self):
        # A TLS accepted while the line is still sending starts when the line is free (KL8E model).
        kl, j = wired()
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)
        boundary(kl, j, ARRIVAL)                              # teleprinter flag; the character arrives
        iot(kl, TELEPRINTER, TLS, ac=0o302)
        boundary(kl, j, 7_900_000)                            # starts at 8,333,333, the frame's end
        self.assertEqual(kl.keyboard_buffer, 0o301)
        iot(kl, KEYBOARD, KRB)
        boundary(kl, j, FRAME + ARRIVAL - 1)
        self.assertEqual(kl.keyboard_flag, 0)
        boundary(kl, j, FRAME + ARRIVAL)
        self.assertEqual((kl.keyboard_flag, kl.keyboard_buffer), (1, 0o302))

    def test_a_character_arriving_while_the_flag_is_set_is_discarded(self):
        # KL8E §9.3: the visible character is not replaced.
        kl, j = wired()
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)
        boundary(kl, j, ARRIVAL)
        iot(kl, TELEPRINTER, TLS, ac=0o302)
        boundary(kl, j, ARRIVAL)
        boundary(kl, j, 2 * FRAME + ARRIVAL)
        self.assertEqual((kl.keyboard_flag, kl.keyboard_buffer, j.looped), (1, 0o301, [0o301, 0o302]))

    def test_one_boundary_can_deliver_after_a_long_instruction(self):
        # Delivery waits for the first boundary at or after the arrival time.
        kl, j = wired()
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)
        boundary(kl, j, ARRIVAL + 5_000)
        self.assertEqual((kl.keyboard_flag, j.in_flight), (1, []))

    def test_frame_at_110_baud(self):
        # 110 baud: 9.25 bit times of 9,090,909 ns.
        kl, j = wired(110)
        iot(kl, TELEPRINTER, TLS, ac=0o301)
        boundary(kl, j, 0)
        self.assertEqual(j.in_flight, [(round(9.25 * 1e9 / 110), 0o301)])


class Interface(unittest.TestCase):
    def test_needs_a_baud_rate(self):
        with self.assertRaises(ValueError):
            LoopbackJumper(KL8E())

    def test_no_iots_and_no_interrupt(self):
        kl, j = wired()
        self.assertFalse(j.interrupt_request())
        self.assertFalse(any(j.selects(d) for d in (KEYBOARD, TELEPRINTER)))


if __name__ == "__main__":
    unittest.main()
