"""The reference model's PC8E, against docs/07-io/10-controllers/02-pc8e-paper-tape.md (PC8E §n).

Small programs run on the reference model with the PC8E attached; the expected results are
worked out by hand from the contract.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_reference import PC8E, Reference, disassemble

HLT = 0o7402


def machine(words, device, data=None):
    """A reference model with `device` attached, `words` from 0200 and `data` as {address: word}."""
    r = Reference()
    r.devices = [device]
    for k, w in enumerate(words):
        r.memory[0][0o200 + k] = w
    for a, w in (data or {}).items():
        r.memory[0][a] = w
    r.pc = 0o200
    return r


def run(r, max_steps=100_000):
    for _ in range(max_steps):
        if r.step().halted:
            return r
    raise AssertionError("did not halt")


class Reader(unittest.TestCase):
    def test_rfc_rsf_rrb_reads_the_tape_into_ac_by_or(self):
        # §9.4, §12-§14: RFC requests, RSF waits for the flag, RRB ORs the character into AC[7:0].
        program = [0o6014, 0o6011, 0o5201, 0o7200, 0o1250, 0o6012, 0o3410, 0o2252, 0o5200, HLT]
        r = run(machine(program, PC8E(b"\101\302\003"), {0o10: 0o277, 0o250: 0o7400, 0o252: 0o7775}))
        self.assertEqual(r.memory[0][0o300:0o303], [0o7501, 0o7702, 0o7403])
        self.assertEqual(r.devices[0].reader_flag, 0)

    def test_rrb_rfc_reads_the_old_character_and_requests_the_next(self):
        # §15: RRB RFC ORs the previous character into AC and requests the next one.
        program = [0o6014, 0o6011, 0o5201, 0o7200, 0o6016, 0o3250, 0o6011, 0o5206, 0o6012,
                   0o3251, HLT]
        r = run(machine(program, PC8E(b"\001\002")))
        self.assertEqual((r.memory[0][0o250], r.memory[0][0o251]), (1, 2))

    def test_timed_reading_takes_the_reader_time(self):
        # The second character loads two steps after the first, the first step from a stop being
        # 5 ms (sim/io pdp8_io.pc8e).
        program = [0o6014, 0o6011, 0o5201, 0o6016, 0o6011, 0o5204, HLT]
        r = run(machine(program, PC8E(b"\001\002", timed=True)), max_steps=1_000_000)
        second = 5_000_000 + 1_666_667                           # after the first, which loads
        self.assertTrue(second <= r.devices[0].motor_strobe < second + 20_000)   # in the first us
        self.assertGreaterEqual(r.elapsed_ns, r.devices[0].motor_strobe)


class Punch(unittest.TestCase):
    def test_pls_psf_punches_ac_7_0(self):
        # §16, §19, §22: PLS accepts AC[7:0] and clears the flag; PSF waits for completion.
        program = [0o1411, 0o6026, 0o6021, 0o5202, 0o7200, 0o2252, 0o5200, HLT]
        device = PC8E()
        run(machine(program, device, {0o11: 0o277, 0o300: 0o7101, 0o301: 0o0002, 0o302: 0o0377,
                                      0o252: 0o7775}))
        self.assertEqual(device.punched, [0o101, 0o002, 0o377])

    def test_ppc_and_pls_load_the_buffer_at_once(self):
        # §16.3, §21, §22: the buffer loads at TP3, so neither has a late action, and an operation
        # in progress takes the new character without beginning another.
        r, device = Reference(), PC8E()
        r.ac = 0o7252
        self.assertEqual(device.iot(r, 0o02, 4), (False, None))   # PPC: an operation begins
        self.assertEqual((device.punch_buffer, device.punch_flag, device.punch_countdown), (0o252, 0, 3))
        device.punch_flag = 1
        r.ac = 0o0125
        self.assertEqual(device.iot(r, 0o02, 6), (False, None))   # PLS: replaces, clears the flag
        self.assertEqual((device.punch_buffer, device.punch_flag, device.punch_countdown), (0o125, 0, 3))

    def test_pls_pls_psf_punches_the_second_character_once(self):
        # §16.3: CLA CMA; PLS; CLA; PLS; PSF; JMP .-1; HLT punches one 000 (DHPCA PRG1 does this).
        program = [0o7340, 0o6026, 0o7200, 0o6026, 0o6021, 0o5204, HLT]
        for device in (PC8E(), PC8E(timed=True)):
            run(machine(program, device), max_steps=1_000_000)
            self.assertEqual(device.punched, [0o000])


class Interrupts(unittest.TestCase):
    def test_reader_flag_interrupts_when_enabled(self):
        # §7: INTERRUPT_ENABLE (set by initialization) AND the reader flag requests an interrupt.
        program = [0o6001, 0o6014, 0o5202]                       # ION, RFC, JMP .
        r = machine(program, PC8E(b"\001"), {0o1: HLT})
        run(r)
        self.assertEqual((r.pc, r.memory[0][0]), (0o0002, 0o0202))

    def test_pce_disables_the_contribution(self):
        program = [0o6020, 0o6001, 0o6014, 0o6011, 0o5203, HLT]  # PCE, ION, RFC, RSF, JMP .-1
        r = machine(program, PC8E(b"\001"), {0o1: HLT})
        run(r)
        self.assertEqual(r.pc, 0o0206)


class Selection(unittest.TestCase):
    def test_unsupported_operations_are_ignored(self):
        # §25.
        r, device = Reference(), PC8E(b"\001")
        r.ac = 0o7777
        for dev in (0o01, 0o02):
            for op in (3, 5, 7):
                self.assertEqual(device.iot(r, dev, op), (False, None))
        self.assertEqual((r.ac, device.reader_countdown, device.punch_countdown), (0o7777, None, None))

    def test_disassembly(self):
        self.assertEqual([disassemble(0o6010 + k) for k in (0, 1, 2, 4, 6)],
                         ["RPE", "RSF", "RRB", "RFC", "RRB RFC"])
        self.assertEqual([disassemble(0o6020 + k) for k in (0, 1, 2, 4, 6)],
                         ["PCE", "PSF", "PCF", "PPC", "PLS"])


if __name__ == "__main__":
    unittest.main()
