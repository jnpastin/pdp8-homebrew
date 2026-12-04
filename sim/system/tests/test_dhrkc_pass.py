"""MAINDEC-08-DHRKC accept mode, a whole pass on drive 0, on the reference model alone.

Accept mode writes and reads 3 x 10^9 bits on each drive it exercises (write-up §1), then types
"DISK 0 PASS COMPLETE!" and a table of hard, soft, and completed-pass counts. The run starts from
the state the simulator's console loading left, with the operator's answers typed through the
keyboard (pdp8_system.maindec, "dhrkc"); every line typed must be one of its prompts, answers, or
an error-free report, and the first report must count no hard or soft errors and one pass.

About 3.4 billion reference-model steps (7,637 s simulated, 495,653 sectors): run only when
PDP8_LONG_TESTS is set (PyPy; about 17 minutes).
"""

import os
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system import maindec  # noqa: E402
from pdp8_system.lockstep import reference_from  # noqa: E402

LONG = bool(os.environ.get("PDP8_LONG_TESTS"))
MAX_STEPS = 4_500_000_000
CHECK_EVERY = 1_000_000
REPORT = re.compile(r"DSK HARD SOFT COMP\r\n\x00? 0  (\d{4}) (\d{4}) (\d{4}) ")   # its CR LF comes later


@unittest.skipUnless(LONG, "set PDP8_LONG_TESTS=1 to run (about 3.4 billion reference steps)")
class DhrkcPass(unittest.TestCase):
    def test_first_accept_mode_pass_has_no_errors(self):
        m, _ = maindec.prepare("dhrkc")
        ref = reference_from(m)
        kl8e = next(d for d in ref.devices if type(d).__name__ == "KL8E")
        report, steps = None, 0
        while report is None and steps < MAX_STEPS:
            for _ in range(CHECK_EVERY):
                self.assertFalse(ref.step().halted, f"halted at {ref.pc:04o}")
            steps += CHECK_EVERY
            typed = "".join(chr(c & 0o177) for c in kl8e.printed)
            report = REPORT.search(typed)
        self.assertIsNotNone(report, f"no pass report in {steps:,} steps")
        lines = typed[:report.end()].replace("\r", "").split("\n")[:-1]
        unexpected = [line for line in lines if not any(re.fullmatch(p, line) for p in maindec.DHRKC_LINES)]
        self.assertEqual(unexpected, [])
        self.assertEqual(report.groups(), ("0000", "0000", "0001"), f"after {steps:,} steps")


if __name__ == "__main__":
    unittest.main()
