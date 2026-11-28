"""The control design (pdp8_cpu/design.py): its paths, the per-TS time base, and the
instruction-boundary rule."""

import unittest

import _paths  # noqa: F401
from pdp8_cpu import design as D
from pdp8_cpu.cpu import Cpu
from pdp8_cpu.images import ControlStore
from pdp8_memory import Memory


class PathTests(unittest.TestCase):
    def test_outputs(self):
        self.assertTrue(D.DESIGN.image_dir.as_posix().endswith(
            "rom-generation/control-store-packer/images"))
        self.assertTrue(D.DESIGN.schema.exists())


class TimeBaseTests(unittest.TestCase):
    def test_state_duration_is_sum_of_ts(self):
        d = D.DESIGN
        for ms, ts in d.ts_ns.items():
            self.assertEqual(len(ts), 4)
            self.assertEqual(d.state_ns()[ms], sum(ts))
        self.assertEqual(d.state_ns()["FETCH"], 1200)   # Timing Architecture §5.1: fast
        self.assertEqual(d.state_ns()["EXECUTE"], 1400)  # slow

    def test_elapsed_advances_per_ts_and_totals_per_state(self):
        store = ControlStore.load()
        table = {ms: (100, 200, 300, 600) for ms in D.MAJOR_STATES}
        cpu = Cpu(store, Memory(), ts_ns=table)
        cpu.power_on()
        self.assertEqual(cpu.timing["EXECUTE"], 1200)
        cpu.memory.write(0, 0o200, 0o7000)        # NOP
        cpu.memory.write(0, 0o201, 0o7402)        # HLT
        cpu.panel.sr = 0o200
        cpu.press("LOAD_ADDRESS")
        cpu.press("START")
        seen = []
        for _ in range(4):                        # FETCH TS1..TS4 of the NOP
            cpu.step_ts()
            seen.append(cpu.elapsed_ns)
        self.assertEqual(seen, [100, 300, 600, 1200])

    def test_per_state_timing_override_charges_at_tp4(self):
        store = ControlStore.load()
        cpu = Cpu(store, Memory(), timing={"FETCH": 1000})
        self.assertEqual(cpu.ts_ns["FETCH"], (0, 0, 0, 1000))
        self.assertEqual(cpu.timing["EXECUTE"], 1400)


class BoundaryRuleTests(unittest.TestCase):
    def test_major_states(self):
        self.assertEqual(D.major_states(0o1000), ("FETCH", "EXECUTE"))           # TAD
        self.assertEqual(D.major_states(0o1400), ("FETCH", "DEFER", "EXECUTE"))  # TAD I
        self.assertEqual(D.major_states(0o5000), ("FETCH",))                     # JMP
        self.assertEqual(D.major_states(0o5400), ("FETCH", "DEFER"))            # JMP I
        self.assertEqual(D.major_states(0o7400), ("FETCH",))                     # group 2 OPR
        self.assertEqual(D.major_states(0o6400), ("FETCH", "EXECUTE"))           # IOT, bit 3 set

    def test_boundary_kind(self):
        store = ControlStore.load()
        cpu = Cpu(store, Memory())
        cpu.power_on()
        cpu.memory.write(0, 0o200, 0o7000)        # NOP: completes in FETCH
        cpu.panel.sr = 0o200
        cpu.press("LOAD_ADDRESS")
        cpu.press("START")
        kinds = [cpu.boundary_kind(cpu.step_ts()) for _ in range(4)]
        self.assertEqual(kinds, [None] * 3 + ["instruction"])    # FETCH TS1-4


if __name__ == "__main__":
    unittest.main()
