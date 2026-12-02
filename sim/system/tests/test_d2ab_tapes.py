"""The binary count pattern test tape, as MAINDEC-8E-D2AB PRG12 punches it, on the reference model alone.

D2AB's binary count pattern tape (write-up §7.2, MAINDEC-00-D2G3-PT) is not in the archive.
PRG2, PRG3, and PRG10 read BINARY_COUNT_PATTERN in its place, as a tape loop. This test checks
that pattern against the program's own tape generator: PRG12 (§4.12, §8.11) punches 000 to 377
in order, repeating, with no leader, so the first 260 characters punched cover one cycle and the
splice point.

About 13.7 million reference-model instructions (26 seconds of 110-baud output; a few seconds
under PyPy): run only when PDP8_LONG_TESTS is set.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system import maindec  # noqa: E402
from pdp8_system.lockstep import reference_from  # noqa: E402
from pdp8_system.machine import BINARY_COUNT_PATTERN  # noqa: E402

LONG = bool(os.environ.get("PDP8_LONG_TESTS"))
CHARACTERS = 260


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


if __name__ == "__main__":
    unittest.main()
