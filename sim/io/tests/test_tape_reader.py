"""The paper-tape reader on a KL8E's reader-run output, with no CPU.

The KL8E is driven at the external-IOT interface by `iot()` from test_kl8e.py. `boundary()` plays
an instruction boundary at a simulated time: the KL8E's `at_boundary`, then the reader's, in
device-list order. At 110 baud a bit is 9,090,909 ns and a frame 11 bits (100 ms); a character
reaches the receive register 9.25 bit times (84,090,909 ns) after its start bit.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdp8_io.kl8e import KEYBOARD, KL8E
from pdp8_io.tape_reader import BINARY_COUNT_PATTERN, PaperTapeReader, PunchedTapeLoop
from test_kl8e import iot

KCF, KCC, KRB = 0, 2, 6
ARRIVAL = round(9.25 * 1e9 / 110)
FRAME = round(11 * 1e9 / 110)


def loaded(tape=b"\x01\x02\x03", loop=True):
    kl = KL8E(baud=110)
    return kl, PaperTapeReader(kl, tape, loop)


def boundary(kl, reader, now):
    kl.at_boundary(now)
    reader.at_boundary(now)


class Reading(unittest.TestCase):
    def test_nothing_is_read_until_reader_run(self):
        kl, r = loaded()
        boundary(kl, r, 0)
        boundary(kl, r, 10 * FRAME)
        self.assertEqual((r.sent, kl.keyboard_flag), (0, 0))

    def test_kcc_reads_one_character(self):
        # KL8E §9.4: KCC sets reader run; the character's start clears it.
        kl, r = loaded()
        iot(kl, KEYBOARD, KCC)
        boundary(kl, r, 0)
        self.assertEqual((r.sent, kl.reader_run, kl.keyboard_flag), (1, 0, 0))
        boundary(kl, r, ARRIVAL - 1)
        self.assertEqual(kl.keyboard_flag, 0)
        boundary(kl, r, ARRIVAL)
        self.assertEqual((kl.keyboard_flag, kl.keyboard_buffer), (1, 0o001))
        boundary(kl, r, 5 * FRAME)
        self.assertEqual(r.sent, 1)                                # one character per KCC

    def test_kcf_reads_nothing(self):
        # D2AB PRG2 routine 7: no character after KCF.
        kl, r = loaded()
        iot(kl, KEYBOARD, KCF)
        boundary(kl, r, 0)
        self.assertEqual(r.sent, 0)

    def test_krb_reads_the_next_character_when_the_line_is_free(self):
        # The receive line is busy for the whole frame: at most 10 characters per second.
        kl, r = loaded()
        iot(kl, KEYBOARD, KCC)
        boundary(kl, r, 0)
        boundary(kl, r, ARRIVAL)
        self.assertEqual(iot(kl, KEYBOARD, KRB).db, 0o001)
        boundary(kl, r, ARRIVAL)
        boundary(kl, r, FRAME - 1)
        self.assertEqual(r.sent, 1)
        boundary(kl, r, FRAME)                                     # starts at the frame's end
        boundary(kl, r, FRAME + ARRIVAL)
        self.assertEqual((r.sent, kl.keyboard_buffer, kl.keyboard_flag), (2, 0o002, 1))

    def test_a_request_while_a_character_is_on_the_line_reads_the_next(self):
        # KL8E §9.4: a request made after the start stands for the next character.
        kl, r = loaded()
        iot(kl, KEYBOARD, KCC)
        boundary(kl, r, 0)
        iot(kl, KEYBOARD, KCC)                                     # again, while 001 is arriving
        boundary(kl, r, ARRIVAL)
        boundary(kl, r, FRAME)
        self.assertEqual((r.sent, kl.reader_run), (2, 0))

    def test_the_tape_loops(self):
        kl, r = loaded(b"\x05\x06")
        now = 0
        for expected in (0o005, 0o006, 0o005):
            iot(kl, KEYBOARD, KCC)
            boundary(kl, r, now)
            boundary(kl, r, now + ARRIVAL)
            self.assertEqual(kl.keyboard_buffer, expected)
            now += FRAME

    def test_an_unlooped_tape_stops_at_its_end(self):
        kl, r = loaded(b"\x05", loop=False)
        iot(kl, KEYBOARD, KCC)
        boundary(kl, r, 0)
        iot(kl, KEYBOARD, KCC)
        boundary(kl, r, FRAME)
        self.assertEqual((r.sent, r.at_end(), kl.reader_run), (1, True, 1))


class PunchToReader(unittest.TestCase):
    """PunchedTapeLoop: the reader reads its leader, then what the punch has punched."""

    def read_one(self, kl, loop, now):
        iot(kl, KEYBOARD, KCC)
        boundary(kl, loop, now)
        boundary(kl, loop, now + ARRIVAL)
        return kl.keyboard_buffer

    def test_the_leader_then_what_is_punched(self):
        kl = KL8E(baud=110)
        loop = PunchedTapeLoop(kl, leader=2)
        kl.printed += [0o301, 0o302]                               # printed, so punched
        self.assertEqual([self.read_one(kl, loop, i * FRAME) for i in range(4)], [0, 0, 0o301, 0o302])
        self.assertEqual(loop.punched, 2)

    def test_nothing_is_read_before_it_is_punched(self):
        kl = KL8E(baud=110)
        loop = PunchedTapeLoop(kl, leader=1)
        self.read_one(kl, loop, 0)
        iot(kl, KEYBOARD, KCC)
        boundary(kl, loop, 2 * FRAME)
        self.assertEqual((loop.sent, kl.reader_run), (1, 1))     # waiting at the punch
        kl.printed.append(0o303)
        boundary(kl, loop, 3 * FRAME)
        boundary(kl, loop, 3 * FRAME + ARRIVAL)
        self.assertEqual((loop.sent, kl.keyboard_buffer), (2, 0o303))


class Tape(unittest.TestCase):
    def test_binary_count_pattern(self):
        # As D2AB PRG12 punches it: 000 to 377 in order; the loop matches at the splice point.
        self.assertEqual(list(BINARY_COUNT_PATTERN), list(range(256)))


class Interface(unittest.TestCase):
    def test_needs_a_baud_rate_and_a_tape(self):
        with self.assertRaises(ValueError):
            PaperTapeReader(KL8E())
        with self.assertRaises(ValueError):
            PaperTapeReader(KL8E(baud=110), b"")

    def test_no_iots_and_no_interrupt(self):
        kl, r = loaded()
        self.assertFalse(r.interrupt_request())
        self.assertFalse(r.selects(KEYBOARD))


if __name__ == "__main__":
    unittest.main()
