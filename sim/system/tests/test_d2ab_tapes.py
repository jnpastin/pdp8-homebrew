"""Paper tape through MAINDEC-8E-D2AB PRG12, PRG10, and PRG5, on the reference model alone.

D2AB's binary count pattern tape (write-up §7.2, MAINDEC-00-D2G3-PT) is not in the archive.
PRG2, PRG3, and PRG10 read BINARY_COUNT_PATTERN in its place, as a tape loop. This test checks
that pattern against the program's own tape generator: PRG12 (§4.12, §8.11) punches 000 to 377
in order, repeating, with no leader, so the first 260 characters punched cover one cycle and the
splice point.

PRG10 (§4.10) reads the tape until stopped. These tests show that the harness's pass, the
error count halt with AC = 0, means the program checked the tape: one wrong character halts it
with SR5 = 1 (5707, the bad character in AC; §6.1), and is counted without it (5717, the error
count in AC). The wrong character is in the first loop, which PRG10 does not check, so it is
found when it comes round, once in each checked loop.

PRG5 (§4.7) punches data blocks and reads them back through the punch-to-reader loop. With one
bit wrong in a character of its second block, punched with stalls, it halts with SR5 = 1 (1452,
the bad character in AC) and, without SR5, at the block's end (1465, the error count in AC).
Neither halt is in §6.1; both are read from the code.

About 380 million reference-model instructions (about a minute under PyPy): run only when
PDP8_LONG_TESTS is set.
"""

import os
import sys
import unittest
import unittest.mock
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system import maindec  # noqa: E402
from pdp8_system.lockstep import reference_from  # noqa: E402
from pdp8_system.machine import BINARY_COUNT_PATTERN, PunchedTapeLoop  # noqa: E402

LONG = bool(os.environ.get("PDP8_LONG_TESTS"))
CHARACTERS = 260
WRONG = BINARY_COUNT_PATTERN[:44] + b"" + BINARY_COUNT_PATTERN[45:]   # 007 in place of 054


@unittest.skipUnless(LONG, "set PDP8_LONG_TESTS=1 to run (about 13.7 million reference instructions)")
class BinaryCountPattern(unittest.TestCase):
    def test_prg12_punches_the_pattern(self):
        m, _ = maindec.prepare("d2ab-prg12")
        ref = reference_from(m)
        punched = ref.devices[0].printed
        for steps in range(1, 30_000_000):
            r = ref.step()
            self.assertFalse(r.halted, f"PRG12 halted at {r.pc:04o} after {steps} instructions")
            if len(punched) >= CHARACTERS:
                break
        expected = list((BINARY_COUNT_PATTERN * 2)[:CHARACTERS])
        self.assertEqual(punched[:CHARACTERS], expected)


def operate(name, **changes):
    """A PRG10 entry, changed by `changes`, on the reference model, operated as maindec.run
    operates it: its options once the reader has started a character, and SR0 = 1 once it has
    started `stop_reads`. Returns the PC after the halt, the AC, and the characters read."""
    d = replace(maindec.DIAGNOSTICS[name], **changes)
    with unittest.mock.patch.dict(maindec.DIAGNOSTICS, {"operated": d}):
        m, _ = maindec.prepare("operated")
    ref = reference_from(m)
    reader = ref.devices[-1]
    running = stopping = False
    for _ in range(60_000_000):
        r = ref.step()
        if not running and reader.sent >= 1:
            ref.sr, running = d.running_switches, True
        if d.stop_reads is not None and not stopping and reader.sent >= d.stop_reads:
            ref.sr, stopping = ref.sr | 0o4000, True
        if r.halted:
            return ref.pc, ref.ac, reader.sent
    raise AssertionError(f"{name} did not halt")


@unittest.skipUnless(LONG, "set PDP8_LONG_TESTS=1 to run (about 75 million reference instructions)")
class ReaderExerciser(unittest.TestCase):
    def test_the_pattern_counts_no_errors(self):
        self.assertEqual(operate("d2ab-prg10-fast"), (0o5720, 0, 768))

    def test_a_wrong_character_halts_on_error(self):
        pc, ac, _ = operate("d2ab-prg10-fast", reader_tape=WRONG, stop_reads=None)
        self.assertEqual((pc, ac), (0o5710, 0o0007))

    def test_a_wrong_character_is_counted(self):
        self.assertEqual(operate("d2ab-prg10-fast", reader_tape=WRONG, running_switches=0o0400),
                         (0o5720, 2, 768))


class WrongPunch(PunchedTapeLoop):
    """The punch-to-reader loop with bit 5 of one punched character wrong."""

    def __init__(self, kl8e, wrong):
        super().__init__(kl8e)
        self.wrong = wrong                         # the punched character's index

    def at_boundary(self, now_ns=0):
        printed = self.kl8e.printed
        while self.punched < len(printed):
            c = printed[self.punched]
            self.tape.append(c ^ 0o020 if self.punched == self.wrong else c)
            self.punched += 1
        super().at_boundary(now_ns)


def punch_and_read(running_switches):
    """D2AB PRG5 with character 853 wrong (200 into the second block), operated as maindec.run
    operates it, to its first halt or its third block. Returns the PC after the halt and the AC."""
    m, _ = maindec.prepare("d2ab-prg5")
    ref = reference_from(m)
    loop = ref.devices[-1] = WrongPunch(ref.devices[0], 853)
    for _ in range(200_000_000):
        r = ref.step()
        if loop.sent >= 1:
            ref.sr = running_switches
        if r.halted:
            return ref.pc, ref.ac
        if loop.punched > 2 * 653:
            return None
    raise AssertionError("PRG5 did not halt")


@unittest.skipUnless(LONG, "set PDP8_LONG_TESTS=1 to run (about 290 million reference instructions)")
class PunchToReader(unittest.TestCase):
    def test_a_wrong_character_halts_on_error(self):
        self.assertEqual(punch_and_read(0o0100), (0o1453, 0o0121))

    def test_a_wrong_character_halts_at_the_block_end(self):
        self.assertEqual(punch_and_read(0o0000), (0o1466, 1))


if __name__ == "__main__":
    unittest.main()
