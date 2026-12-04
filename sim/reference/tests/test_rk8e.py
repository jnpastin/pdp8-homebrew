"""The reference model's RK8E, against docs/07-io/10-controllers/03-rk8e-storage.md (RK8E §n).

Small programs run on the reference model with the RK8E attached and served by its DMA; the
expected results are worked out by hand from the contract.
"""

import sys
import unittest
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_reference import RK8E, Reference
from pdp8_reference.rk8e import RK05, RK05_WORDS

HLT = 0o7402


def machine(words, rk, start=0o200, data=None):
    r = Reference()
    r.devices = [rk]
    r.dma_controllers = [rk]
    for k, w in enumerate(words):
        r.memory[0][start + k] = w
    for a, w in (data or {}).items():
        r.memory[0][a] = w
    r.pc = start
    return r


def run(r, max_steps=10_000):
    for _ in range(max_steps):
        if r.step().halted:
            return r
    raise AssertionError("did not halt")


def pack(first_sector=()):
    image = array("H", bytes(2 * RK05_WORDS))
    image[0:len(first_sector)] = array("H", first_sector)
    return image


class Transfers(unittest.TestCase):
    def test_bootstrap_reads_sector_0_into_0000(self):
        # RK8E §30: CAF; DLDC; DLAG; JMP . at 0374-0377, overwritten by the sector's HLT.
        sector = [(i * 5 + 1) & 0o7777 for i in range(255)] + [HLT]
        r = run(machine([0o6007, 0o6746, 0o6743, 0o5377], RK8E([RK05(pack(sector))]), start=0o374))
        self.assertEqual(r.memory[0][0:256], sector)
        self.assertEqual((r.pc, r.devices[0].current_address), (0o400, 0o400))

    def test_write_sets_done_and_counts_the_sector(self):
        # DLDC 4000; DLCA 1000; DLAG; DSKP; JMP .-1; DRST; HLT.
        program = [0o1250, 0o6746, 0o1251, 0o6744, 0o6743, 0o6741, 0o5205, 0o6745, HLT]
        drive = RK05(pack())
        r = machine(program, RK8E([drive]), data={0o250: 0o4000, 0o251: 0o1000})
        r.memory[0][0o1000:0o1400] = [0o7000 + i % 8 for i in range(256)]
        run(r)
        self.assertEqual(list(drive.image[0:256]), [0o7000 + i % 8 for i in range(256)])
        self.assertEqual((r.ac, drive.sectors_written), (0o4000, 1))


class SeekDone(unittest.TestCase):
    def test_dldc_0200_sets_done_each_time(self):
        # RK8E §12: DLDC 0200; DRST; DCA; DCLR; DLDC 0200; DRST; HLT.
        program = [0o1250, 0o6746, 0o6745, 0o3252, 0o6742, 0o1250, 0o6746, 0o6745, HLT]
        r = run(machine(program, RK8E([RK05(pack())]), data={0o250: 0o0200}))
        self.assertEqual((r.memory[0][0o252], r.ac), (0o4000, 0o4000))


class Status(unittest.TestCase):
    def test_absent_drive_reads_2200_and_dlag_adds_drive_status_error(self):
        # RK8E §5, §19: DLDC 0006 (drive 3); DRST; DCA; DLAG; DRST; HLT.
        program = [0o1250, 0o6746, 0o6745, 0o3251, 0o6743, 0o6745, HLT]
        r = run(machine(program, RK8E(), data={0o250: 0o0006}))
        self.assertEqual((r.memory[0][0o251], r.ac), (0o2200, 0o2202))

    def test_dcls_while_busy_sets_control_busy_error_and_dclr_3_does_not(self):
        # RK8E §18.2.1: a read in progress; DCLR AC = 0, DRST; DCLR AC = 3, DRST; HLT.
        program = [0o1250, 0o6744, 0o6743, 0o6742, 0o6745, 0o3252, 0o1251, 0o6742, 0o6745, HLT]
        r = run(machine(program, RK8E([RK05(pack())], access_delay=20), data={0o250: 0o1000, 0o251: 3}))
        self.assertEqual((r.memory[0][0o252], r.ac), (0o0100, 0o0000))


if __name__ == "__main__":
    unittest.main()
