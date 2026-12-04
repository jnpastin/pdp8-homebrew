"""The RK8E controller through the external-IOT and DMA microcode, compared in lock-step with the
reference model's instruction-level RK8E (docs/07-io/10-controllers/03-rk8e-storage.md)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system.lockstep import Lockstep
from pdp8_system.machine import RK05, RK8E, DmaArbiter, Machine, blank_rk05_image, load_store

HLT = 0o7402
DLDC, DLCA, DLAG, DSKP, DCLR, DRST = 0o6746, 0o6744, 0o6743, 0o6741, 0o6742, 0o6745
CLA_CLL = 0o7300


def pattern(n, seed):
    return [(i * 0o101 + seed) & 0o7777 for i in range(n)]


def block(cylinder, surface, sector):
    return ((cylinder * 2 + surface) * 16 + sector) * 256


def pack(sectors=()):
    """A blank image with the given {word offset: words} written in."""
    image = blank_rk05_image()
    for offset, words in dict(sectors).items():
        image[offset:offset + len(words)] = type(image)("H", words)
    return image


def run(drives, program, data=None, start=0o200, steps=20_000, memory=None, **rk8e):
    """Run `program` at `start` with an RK8E on DMA priority 0, in lock-step; return the machine
    and controller. `data` and `memory` ({(field, address): [words]}) are written beforehand."""
    rk = RK8E(drives, **rk8e)
    m = Machine(load_store(), devices=[rk], dma=DmaArbiter([rk]))
    for address, words in {start: program, **(data or {})}.items():
        for i, w in enumerate(words):
            m.memory.write(0, address + i, w)
    for (field, address), words in (memory or {}).items():
        for i, w in enumerate(words):
            m.memory.write(field, (address + i) & 0o7777, w)
    m.load_address(start)
    m.start()                                             # START initializes the controller
    Lockstep(m).run(steps)
    assert m.state["RUN"] == 0, "the program did not halt"
    return m, rk


def words(m, field, address, n):
    return [m.memory.read(field, (address + i) & 0o7777) for i in range(n)]


class Bootstrap(unittest.TestCase):
    def test_two_instruction_bootstrap_reads_sector_0_into_0000(self):
        # Vol. 3 §11.12.3: clear control, DLDC with AC = 0000, DLAG, JMP . The loader sits at
        # 0374-0377, so the sector's last word, a HLT, overwrites its JMP . (RK8E §30).
        sector = pattern(255, 0o17) + [HLT]
        m, rk = run([RK05(pack({0: sector}))], [0o6007, DLDC, DLAG, 0o5377], start=0o374)
        self.assertEqual(words(m, 0, 0, 256), sector)
        self.assertEqual(m.state["PC"], 0o400)
        self.assertEqual(rk.current_address, 0o400)
        self.assertEqual(rk.status_register(), 0o4000)


# Write a sector from field 1 at 1000, read it back into field 1 at 2000, keeping the status
# after each: the last sector of drive 1 (cylinder 202, surface 1, sector 15: DAR 4537 with
# COMMAND[0] set, RK8E §10).
WRITE_READ = [CLA_CLL, 0o1250, DLDC, 0o1251, DLCA, 0o1252, DLAG, DSKP, 0o5207, DRST, 0o3260,
              0o1253, DLDC, 0o1254, DLCA, 0o1252, DLAG, DSKP, 0o5221, DRST, 0o3261, HLT]


class DataTransfer(unittest.TestCase):
    def test_write_then_read_back_on_the_last_sector(self):
        data = {0o250: [0o4013, 0o1000, 0o4537, 0o0013, 0o2000]}
        sector = pattern(256, 0o5)
        m, rk = run([RK05(), RK05(blank_rk05_image())], WRITE_READ, data, memory={(1, 0o1000): sector})
        image = rk.drives[1].image
        offset = block(202, 1, 15)
        self.assertEqual(list(image[offset:offset + 256]), sector)
        self.assertEqual(words(m, 1, 0o2000, 256), sector)
        self.assertEqual(words(m, 0, 0o260, 2), [0o4000, 0o4000])
        self.assertEqual(rk.drives[1].state()[2], 202)
        self.assertEqual(rk.drives[1].sectors_written, 1)

    def test_half_block_write_fills_with_zeros_and_half_block_read_moves_128_words(self):
        # RK8E §25: COMMAND[6] set for both; the read lands over a field of 7777s.
        data = {0o250: [0o4113, 0o1000, 0o4537, 0o0113, 0o2000]}
        old = pattern(256, 0o3)
        new = pattern(256, 0o6)
        offset = block(202, 1, 15)
        m, rk = run([RK05(), RK05(pack({offset: old}))], WRITE_READ, data,
                    memory={(1, 0o1000): new, (1, 0o2000): [0o7777] * 256})
        self.assertEqual(list(rk.drives[1].image[offset:offset + 256]), new[:128] + [0] * 128)
        self.assertEqual(words(m, 1, 0o2000, 256), new[:128] + [0o7777] * 128)
        self.assertEqual(rk.current_address, 0o2200)

    def test_current_address_wraps_within_its_field(self):
        # RK8E §8.3, §26.6: a write from field 2 at 7700 takes 7700-7777, then 0000-0077.
        data = {0o250: [0o4020, 0o7700, 0o0000, 0o0020, 0o2000]}
        source = pattern(256, 0o11)
        m, rk = run([RK05(blank_rk05_image())], WRITE_READ, data, memory={(2, 0o7700): source})
        self.assertEqual(list(rk.drives[0].image[0:256]), source)
        self.assertEqual(words(m, 2, 0o2000, 256), source)
        self.assertEqual(words(m, 3, 0o7700, 4), [None] * 4)          # field 3 untouched

    def test_dclc_clears_the_current_address(self):
        # DLCA 1234; DCLR AC = 1 (DCLC clears the Current Address, MAINDEC-08-DHRKA-E TST83);
        # a half-block read then lands at 0000-0177.
        program = [CLA_CLL, 0o1250, DLCA, 0o7201, DCLR, 0o1251, DLDC, DLAG, DSKP, 0o5210, HLT]
        sector = pattern(256, 0o21)
        m, rk = run([RK05(pack({0: sector}))], program, {0o250: [0o1234, 0o0100]})
        self.assertEqual(words(m, 0, 0, 128), sector[:128])
        self.assertEqual(rk.current_address, 0o200)


class NotReady(unittest.TestCase):
    def test_dlag_to_an_absent_drive_sets_drive_status_error_without_done(self):
        # RK8E §5, §19: status 2200 with drive 3 absent; DLAG makes it 2202 and DSKP skips on Error.
        program = [CLA_CLL, 0o1250, DLDC, DRST, 0o3260, DLAG, DRST, 0o3261, DSKP, HLT, HLT]
        m, rk = run([RK05(blank_rk05_image())], program, {0o250: [0o0006]})
        self.assertEqual(words(m, 0, 0o260, 2), [0o2200, 0o2202])
        self.assertEqual(m.state["PC"], 0o213)

    def test_recalibrating_an_absent_drive_sets_drive_status_error_without_done(self):
        # RK8E §18.2.3; DHRKA TST55 reads 2202.
        program = [CLA_CLL, 0o1250, DLDC, 0o1251, DCLR, DRST, 0o3260, HLT]
        m, _ = run([], program, {0o250: [0o0000, 0o0002]})
        self.assertEqual(m.memory.read(0, 0o260), 0o2202)


class Seeks(unittest.TestCase):
    def test_seek_only_then_recalibrate_with_done_on_seek_done(self):
        # RK8E §15.1, §18.2.3: Done at the acknowledgement, STATUS[10] while seeking, and Done
        # again when the drive arrives, with COMMAND[7] set. Cylinder 100 is DAR 6200.
        program = [CLA_CLL, 0o1250, DLDC, 0o1251, DLAG, DRST, 0o3260, DCLR, DRST, 0o3261,
                   DSKP, 0o5212, DRST, 0o3262,
                   0o1252, DCLR, DRST, 0o3263, DCLR, DSKP, 0o5223, DRST, 0o3264, HLT]
        drive = RK05(blank_rk05_image())
        m, rk = run([drive], program, {0o250: [0o3200, 0o6200, 0o0002]}, seek_delay=20)
        self.assertEqual(words(m, 0, 0o260, 5), [0o6000, 0o2000, 0o4000, 0o6000, 0o4000])
        self.assertEqual(drive.cylinder, 0)


class SeekDone(unittest.TestCase):
    def test_every_dldc_with_command_7_sets_done(self):
        # RK8E §12, §22 (MAINDEC-08-DHRKB expects 4000 after DLDC 0200): DLDC 0200, DRST; DCLS;
        # DLDC 0200, DRST; DLDC 0202 (drive 1 absent), DRST.
        program = [CLA_CLL, 0o1250, DLDC, DRST, 0o3260, DCLR, 0o1250, DLDC, DRST, 0o3261,
                   0o1251, DLDC, DRST, 0o3262, HLT]
        m, _ = run([RK05(blank_rk05_image())], program, {0o250: [0o0200, 0o0202]})
        self.assertEqual(words(m, 0, 0o260, 3), [0o4000, 0o4000, 0o2200])

    def test_an_unused_function_ends_in_timeout_error(self):
        # RK8E §8.5 (DHRKB expects 4040): DLDC 7000; DLAG; DSKP; JMP .-1; DRST; HLT.
        program = [CLA_CLL, 0o1250, DLDC, DLAG, DSKP, 0o5204, DRST, HLT]
        m, rk = run([RK05(blank_rk05_image())], program, {0o250: [0o7000]}, steps=400_000)
        self.assertEqual(m.state["AC"], 0o4040)
        self.assertGreaterEqual(m.cpu.elapsed_ns, 280_000_000)


class BusyAndProtect(unittest.TestCase):
    def test_busy_errors_follow_decs_gate(self):
        # RK8E §15, §18.2.1: DLDC while busy is refused with Control Busy Error; DCLR AC = 3 only
        # clears status; DCLR AC = 0 clears it and sets Control Busy Error again. After another
        # DCLR AC = 3, Done follows when the read ends.
        program = [CLA_CLL, DLDC, 0o1250, DLCA, DLAG, 0o1251, DLDC, DRST, 0o3260,
                   0o1252, DCLR, DRST, 0o3261, DCLR, DRST, 0o3262, 0o1252, DCLR, DSKP, 0o5222,
                   DRST, 0o3263, HLT]
        m, rk = run([RK05(blank_rk05_image())], program, {0o250: [0o1000, 0o0400, 0o0003]},
                    access_delay=40)
        self.assertEqual(words(m, 0, 0o260, 4), [0o0100, 0o0000, 0o0100, 0o4000])
        self.assertEqual(rk.command, 0)

    def test_write_protect_then_write_lockout(self):
        # RK8E §8.5: Set Write Protect, then a write sets Write Lockout Error and Done, writing
        # nothing; the protection survives DCLC.
        program = [CLA_CLL, 0o1250, DLDC, DLAG, DRST, 0o3260, 0o1251, DLDC, 0o1252, DLCA, DLAG,
                   DRST, 0o3261, 0o7201, DCLR, HLT]
        m, rk = run([RK05(blank_rk05_image())], program, {0o250: [0o2000, 0o4000, 0o1000]},
                    memory={(0, 0o1000): [0o7777] * 256})
        self.assertEqual(words(m, 0, 0o260, 2), [0o4000, 0o4020])
        self.assertTrue(rk.drives[0].write_protect)
        self.assertEqual(rk.drives[0].sectors_written, 0)
        self.assertEqual(list(rk.drives[0].image[0:256]), [0] * 256)


class Interrupt(unittest.TestCase):
    def test_done_requests_an_interrupt_when_enabled(self):
        # RK8E §31: COMMAND[8] set; ION; JMP . until Done interrupts to 0001 (a HLT).
        program = [CLA_CLL, 0o1250, DLDC, 0o1251, DLCA, DLAG, 0o6001, 0o5207]
        m, _ = run([RK05(blank_rk05_image())], program, {0o250: [0o0400, 0o1000], 1: [HLT]})
        self.assertEqual(m.memory.read(0, 0), 0o207)
        self.assertEqual(m.state["PC"], 0o2)

    def test_an_error_dlag_commits_at_tp4_interrupts_one_instruction_later(self):
        # RK8E §19: DLAG commits at TP4, after the interrupt decision at its own boundary, so its
        # Drive Status Error (drive 3 absent, COMMAND[8] set) interrupts after the NOP that follows.
        program = [CLA_CLL, 0o1250, DLDC, 0o6001, DLAG, 0o7000, 0o5206]
        m, _ = run([], program, {0o250: [0o0406], 1: [HLT]})
        self.assertEqual(m.memory.read(0, 0), 0o206)


if __name__ == "__main__":
    unittest.main()
