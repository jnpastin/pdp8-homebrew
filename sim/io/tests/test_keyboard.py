"""The scripted Teletype keyboard on a KL8E, with no CPU.

The KL8E is driven at the external-IOT interface by `iot()` from test_kl8e.py. `boundary()` plays
an instruction boundary at a simulated time: the KL8E's `at_boundary`, then the keyboard's, in
device-list order. A prompt "prints" by appending to the KL8E's `printed`, as the KL8E does when a
character's teleprinter flag sets. At 110 baud a frame is 11 bits (100 ms), and a key reaches the
receive register 9.25 bit times (84,090,909 ns) after its start bit.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from pdp8_io.kl8e import KEYBOARD, KL8E
from pdp8_io.keyboard import Keyboard
from test_kl8e import iot

KCC, KRB = 2, 6
ARRIVAL = round(9.25 * 1e9 / 110)
FRAME = round(11 * 1e9 / 110)


def typist(script):
    kl = KL8E(baud=110)
    return kl, Keyboard(kl, script)


def boundary(kl, keyboard, now):
    kl.at_boundary(now)
    keyboard.at_boundary(now)


def prints(kl, text):
    kl.printed.extend(0o200 | ord(c) for c in text)


class Typing(unittest.TestCase):
    def test_nothing_is_typed_before_the_prompt(self):
        kl, k = typist((("READY", b"\xc1"),))
        prints(kl, "READ")
        boundary(kl, k, 0)
        boundary(kl, k, 10 * FRAME)
        self.assertEqual((k.typed, kl.keyboard_flag), (0, 0))

    def test_a_key_arrives_after_its_prompt(self):
        kl, k = typist((("READY", b"\xc1"),))
        prints(kl, "READY")
        boundary(kl, k, 0)
        self.assertEqual(k.typed, 1)
        boundary(kl, k, ARRIVAL - 1)
        self.assertEqual(kl.keyboard_flag, 0)
        boundary(kl, k, ARRIVAL)
        self.assertEqual((kl.keyboard_flag, kl.keyboard_buffer, k.done()), (1, 0o301, True))

    def test_a_key_clears_reader_run(self):
        # KL8E §9.4: reader run clears when a character starts to arrive, from either source.
        kl, k = typist(((">", b"\xc1"),))
        iot(kl, KEYBOARD, KCC)
        prints(kl, ">")
        boundary(kl, k, 0)
        self.assertEqual(kl.reader_run, 0)

    def test_the_next_key_waits_until_the_last_is_read(self):
        # A key arriving with the keyboard flag set would be lost (KL8E §9.3).
        kl, k = typist(((">", b"\xc1\xc2"),))
        prints(kl, ">")
        boundary(kl, k, 0)
        boundary(kl, k, ARRIVAL)
        boundary(kl, k, 5 * FRAME)
        self.assertEqual(k.typed, 1)                               # the flag is still set
        self.assertEqual(iot(kl, KEYBOARD, KRB).db, 0o301)
        boundary(kl, k, 5 * FRAME)
        boundary(kl, k, 5 * FRAME + ARRIVAL)
        self.assertEqual((k.typed, kl.keyboard_buffer), (2, 0o302))

    def test_the_next_key_waits_for_the_line(self):
        kl, k = typist(((">", b"\xc1\xc2"),))
        prints(kl, ">")
        boundary(kl, k, 0)
        boundary(kl, k, ARRIVAL)
        iot(kl, KEYBOARD, KRB)
        boundary(kl, k, FRAME - 1)
        self.assertEqual(k.typed, 1)
        boundary(kl, k, FRAME)
        self.assertEqual(k.typed, 2)

    def test_each_step_waits_for_its_own_prompt(self):
        # The second ">" must print after the first step's last key; the first one does not count.
        kl, k = typist(((">", b"\xc1"), (">", b"\xc2")))
        prints(kl, ">")
        boundary(kl, k, 0)
        boundary(kl, k, ARRIVAL)
        iot(kl, KEYBOARD, KRB)
        boundary(kl, k, 3 * FRAME)
        self.assertEqual(k.typed, 1)
        prints(kl, "A\r\n>")
        boundary(kl, k, 3 * FRAME)
        boundary(kl, k, 3 * FRAME + ARRIVAL)
        self.assertEqual((k.typed, kl.keyboard_buffer, k.done()), (2, 0o302, True))

    def test_a_prompt_printed_in_pieces(self):
        kl, k = typist((("TYPE IN DATA :", b"\xc1"),))
        prints(kl, "TYPE IN ")
        boundary(kl, k, 0)
        prints(kl, "DATA :")
        boundary(kl, k, FRAME)
        self.assertEqual(k.typed, 1)

    def test_an_empty_prompt_types_at_once(self):
        kl, k = typist((("", b"\xc1"),))
        boundary(kl, k, 0)
        self.assertEqual(k.typed, 1)


class Interface(unittest.TestCase):
    def test_needs_a_baud_rate(self):
        with self.assertRaises(ValueError):
            Keyboard(KL8E())

    def test_no_iots_and_no_interrupt(self):
        kl, k = typist(())
        self.assertFalse(k.interrupt_request())
        self.assertFalse(k.selects(KEYBOARD))
        self.assertTrue(k.done())


if __name__ == "__main__":
    unittest.main()
