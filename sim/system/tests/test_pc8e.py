"""The PC8E controller through the external-IOT microcode, compared in lock-step with the
reference model's instruction-level PC8E (docs/07-io/10-controllers/02-pc8e-paper-tape.md)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system.lockstep import Lockstep
from pdp8_system.machine import PC8E, Machine, PC8EPunchLoop, load_store

HLT = 0o7402
TAPE = b"\101\302\003\377"

# Copy the tape to the punch, one character at a time: RFC; RSF; JMP .-1; CLA; TAD (7400); RRB
# (ORs the character into AC[7:0]); DCA I 10; TAD I 11 (the same word back); PLS; PSF; JMP .-1;
# ISZ count; JMP 200; HLT. Location 10 and 11 index 0277; 250 holds 7400; 252 the count.
COPY = [0o6014, 0o6011, 0o5201, 0o7200, 0o1250, 0o6012, 0o3410, 0o1411, 0o6026, 0o6021, 0o5211,
        0o7200, 0o2252, 0o5200, HLT]
COPY_DATA = {0o10: [0o277, 0o277], 0o250: [0o7400], 0o252: [-len(TAPE) & 0o7777]}

# The same, in RRB RFC and PPC: RFC; RSF; JMP .-1; CLA; RRB RFC (the character, and the next
# requested); PCF (PPC leaves the flag); PPC; PSF; JMP .-1; DCA I 10; ISZ count; JMP 201; HLT.
COPY_RRB_RFC = [0o6014, 0o6011, 0o5201, 0o7200, 0o6016, 0o6022, 0o6024, 0o6021, 0o5207, 0o3410,
                0o2252, 0o5201, HLT]


def run(program, data, pc8e, steps):
    m = Machine(load_store(), devices=[pc8e])             # power-on initializes the controller
    m.deposit_block(0o200, program)
    for address, words in data.items():
        m.deposit_block(address, words)
    m.load_address(0o200)
    m.start()                                             # START initializes the controller
    Lockstep(m).run(steps)
    return m


class Copy(unittest.TestCase):
    def check(self, m, pc8e, halt_pc):
        self.assertEqual(pc8e.punched, list(TAPE))
        self.assertEqual([m.memory.read(0, 0o300 + k) & 0o377 for k in range(len(TAPE))], list(TAPE))
        self.assertEqual(m.state["PC"], halt_pc)

    def test_rfc_rrb_and_pls(self):
        pc8e = PC8E(TAPE)
        m = run(COPY, COPY_DATA, pc8e, 2000)
        self.check(m, pc8e, 0o217)
        self.assertEqual(m.memory.read(0, 0o300), 0o7501)    # RRB ORs: AC[11:8] kept

    def test_rrb_rfc_and_ppc(self):
        pc8e = PC8E(TAPE)
        m = run(COPY_RRB_RFC, {0o10: [0o277], 0o252: [-len(TAPE) & 0o7777]}, pc8e, 2000)
        self.check(m, pc8e, 0o215)

    def test_timed_reader_and_punch(self):
        # The PC04's own speeds (pdp8_io.pc8e): four punch cycles of 20 ms bound the run.
        pc8e = PC8E(TAPE, timed=True)
        m = run(COPY, COPY_DATA, pc8e, 200_000)
        self.check(m, pc8e, 0o217)
        self.assertGreater(m.cpu.elapsed_ns, 3 * 20_000_000)


class Replacement(unittest.TestCase):
    def test_a_second_pls_replaces_the_character(self):
        # PC8E §16.3: CLA CMA; PLS; CLA; PLS; PSF; JMP .-1; then TAD (252); PCF; PPC; PSF; JMP .-1;
        # HLT. The second PLS replaces 377 before output begins, so the first operation punches 000,
        # once.
        program = [0o7340, 0o6026, 0o7200, 0o6026, 0o6021, 0o5204, 0o1214, 0o6022, 0o6024, 0o6021,
                   0o5211, HLT, 0o0252]
        for pc8e, steps in ((PC8E(), 2000), (PC8E(timed=True), 200_000)):
            m = run(program, {}, pc8e, steps)
            self.assertEqual((pc8e.punched, m.state["PC"]), ([0o000, 0o252], 0o214))


class PunchToReader(unittest.TestCase):
    def test_punched_characters_are_read_back(self):
        # PC8EPunchLoop through the CPU: TAD (char); PLS; PSF; JMP .-1; RFC; RSF; JMP .-1; CLA;
        # RRB; DCA I 10; ISZ count; JMP 200 (through the leader, the first read is 000). Reads
        # trail the punch by one character: 000, then 101, 302.
        program = [0o1411, 0o6026, 0o6021, 0o5202, 0o6014, 0o6011, 0o5205, 0o7200, 0o6012, 0o3410,
                   0o2252, 0o5200, HLT]
        data = {0o10: [0o277], 0o11: [0o377], 0o252: [-3 & 0o7777], 0o400: [0o101, 0o302, 0o003]}
        for timed, steps in ((False, 2000), (True, 400_000)):
            pc8e = PC8E(bytes(1), timed=timed)
            m = Machine(load_store(), devices=[pc8e, PC8EPunchLoop(pc8e)])
            m.deposit_block(0o200, program)
            for address, words in data.items():
                m.deposit_block(address, words)
            m.load_address(0o200)
            m.start()
            Lockstep(m).run(steps)
            self.assertEqual(pc8e.punched, [0o101, 0o302, 0o003])
            self.assertEqual([m.memory.read(0, 0o300 + k) for k in range(3)], [0o000, 0o101, 0o302])
            self.assertEqual(m.state["PC"], 0o215)


class Interrupts(unittest.TestCase):
    def test_reader_interrupt_service(self):
        # Main: ION; RFC; JMP . Service at 0001: JMP I (300). Handler at 0300: RSF; HLT (not the
        # reader); RRB RFC; DCA I 10; ISZ count; JMP back; HLT. Back: ION; JMP I 0.
        program = [0o6001, 0o6014, 0o5202]
        handler = [0o6011, HLT, 0o6016, 0o3410, 0o2252, 0o5307, HLT, 0o6001, 0o5400]
        pc8e = PC8E(TAPE)
        m = Machine(load_store(), devices=[pc8e])
        m.deposit_block(0o200, program)
        m.deposit_block(0o0001, [0o5402])                     # JMP I 2
        m.deposit_block(0o0002, [0o0300])
        m.deposit_block(0o300, handler)
        m.deposit_block(0o10, [0o377])
        m.deposit_block(0o252, [-2 & 0o7777])
        m.load_address(0o200)
        m.start()
        Lockstep(m).run(2000)
        self.assertEqual([m.memory.read(0, 0o400 + k) for k in range(2)], [0o101, 0o302])
        self.assertEqual(m.state["PC"], 0o307)                # halted at 0306, the count done


class Initialization(unittest.TestCase):
    def test_caf_cancels_the_reader_and_punch(self):
        # RFC; TAD (char); PLS; CAF; then wait: ISZ 250; JMP .-1; HLT. Nothing completes.
        program = [0o6014, 0o1251, 0o6026, 0o6007, 0o2250, 0o5204, HLT]
        pc8e = PC8E(TAPE, reader_delay=10, punch_delay=10)       # due after the CAF
        run(program, {0o250: [0o7770], 0o251: [0o0101]}, pc8e, 2000)
        self.assertEqual((pc8e.reader_flag, pc8e.position, pc8e.punch_flag, pc8e.punched), (0, 0, 0, []))
        self.assertEqual(pc8e.interrupt_enable, 1)


if __name__ == "__main__":
    unittest.main()
