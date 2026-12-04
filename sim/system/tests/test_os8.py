"""OS/8 booted from an RK05 pack through the RK8E, in lock-step with the reference model.

The pack is the RK05 image in sim/test_programs/os8 (SIMH's format). The machine boots it with
DEC's bootstrap, the monitor prints its prompt, and DIR SYS: is typed at the console, which runs at
9600 baud. The run ends when the prompt returns after the listing: 2.65 million steps, about 3
minutes under PyPy. It runs with the lock-step full passes (PDP8_FULL_PASSES set), once a pack is
present.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system.lockstep import Lockstep
from pdp8_system.machine import KL8E, RK05, RK8E, DmaArbiter, Keyboard, Machine, load_store, read_rk05_image
from pdp8_system.maindec import teletype

PACKS = sorted((Path(__file__).resolve().parents[2] / "test_programs" / "os8").glob("*.rk05"))
MAX_STEPS = 3_500_000
FULL_PASSES = os.environ.get("PDP8_FULL_PASSES", "").strip().lower() in ("short", "long", "all")
CHECK_EVERY = 10_000
LF, PROMPT = 0o012, 0o056                     # the monitor prompts with "." at the start of a line


def at_prompt(printed, after: int) -> bool:
    return len(printed) > after + 1 and printed[-1] & 0o177 == PROMPT and printed[-2] & 0o177 == LF


@unittest.skipUnless(PACKS, "no OS/8 pack in sim/test_programs/os8")
@unittest.skipUnless(FULL_PASSES, "set PDP8_FULL_PASSES=short, long, or all to run (PyPy recommended)")
class Os8(unittest.TestCase):
    def test_boot_and_dir_sys(self):
        kl8e = KL8E(baud=9600)
        keyboard = Keyboard(kl8e, (("\n.", teletype("DIR SYS:\r")),))
        drive = RK05(read_rk05_image(PACKS[0]))
        rk8e = RK8E([drive])
        m = Machine(load_store(), devices=[kl8e, keyboard, rk8e], dma=DmaArbiter([rk8e]))
        m.core_residue(1)
        m.boot_rk8e()
        lockstep, steps, typed_at = Lockstep(m), 0, None
        while steps < MAX_STEPS:
            expected, _ = lockstep.step()
            self.assertFalse(expected.halted, f"halted at {m.state['PC']:04o}")
            steps += 1
            if steps % CHECK_EVERY == 0:
                if typed_at is None and keyboard.done():
                    typed_at = len(kl8e.printed)
                elif typed_at is not None and at_prompt(kl8e.printed, typed_at):
                    break
        else:
            self.fail(f"no prompt after DIR SYS: in {steps:,} steps")
        listing = "".join(chr(c & 0o177) for c in kl8e.printed[typed_at:]).replace("\r", "")
        self.assertRegex(listing, r"\n\d+ FREE BLOCKS\n")
        for name in ("PIP   .SV", "PAL8  .SV", "FOTP  .SV", "DIRECT.SV"):
            self.assertIn(name, listing)
        self.assertEqual(drive.sectors_written, 0)


if __name__ == "__main__":
    unittest.main()
