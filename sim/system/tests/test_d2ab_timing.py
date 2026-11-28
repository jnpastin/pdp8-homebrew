"""MAINDEC-8E-D2AB PRG0 instruction timing, on the reference model alone.

D2AB PRG0 routines 4 and 5 time the Teletype printer flag with ISZ/JMP delay loops calibrated to
PDP-8/E instruction timing; the flag must set no earlier than 9 and no later than about 9.55 bit
times after TLS. The reference model, run alone with the simulated design's cycle counts and
state durations, shows whether the design meets that window (the ISZ + JMP loop must
take 3.75 to 3.85 us).

About 32 million reference-model instructions: run only when PDP8_LONG_TESTS is set (PyPy
recommended). Expected: the end-of-program halt. Under Timing Architecture §5.1 mode 0, FETCH
takes 1.2 us and EXECUTE 1.4 us, so the ISZ + JMP loop takes 3.8 us, as on the PDP-8/E.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system import maindec  # noqa: E402
from pdp8_system.lockstep import reference_from  # noqa: E402

LONG = bool(os.environ.get("PDP8_LONG_TESTS"))


def run_reference_alone(name: str, max_steps: int, seed: int = 1):
    """Run a diagnostic on the reference model alone, from the state the simulator's console
    loading left; returns (halt address or None for a documented end, steps)."""
    d = maindec.DIAGNOSTICS[name]
    m, _ = maindec.prepare(name, seed)
    ref = reference_from(m)
    for steps in range(1, max_steps + 1):
        r = ref.step()
        if r.halted:
            if ref.pc in d.continue_halts:
                ref.sr = d.continue_switches
                continue
            if ref.pc in d.pass_halts:
                return None, steps
            return r.pc, steps
    raise AssertionError(f"{name}: no halt in {max_steps} steps")


@unittest.skipUnless(LONG, "set PDP8_LONG_TESTS=1 to run (about 32 million reference instructions)")
class D2abTimingTests(unittest.TestCase):
    def test_prg0_timing_result_matches_design(self):
        halt, steps = run_reference_alone("d2ab-prg0", 60_000_000)
        where = "the end of the program" if halt is None else f"a halt at {halt:04o}"
        self.assertIsNone(halt, f"{where} after {steps} instructions, expected the end of the program")


if __name__ == "__main__":
    unittest.main()
