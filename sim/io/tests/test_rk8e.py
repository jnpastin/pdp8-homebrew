"""The RK8E controller model on its own, driven at the external-IOT interface with no CPU.

Each test checks a rule of docs/07-io/10-controllers/03-rk8e-storage.md (RK8E §n). The CPU side is
played by `iot()`: for TS1-TS4 it presents the bus, collects the controller's response, and commits
the TP. A read or write accepted at TP2 or TP3 transfers in the following TS (MST §5.2), and for a
write the harness drives AC on DB in that TS, as CPU control does. DMA is played by `dma_word()`,
as the arbiter and CPU do it: the operation, the TP2 transfer, the TP3 advance.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_io.bus import BusView
from pdp8_io.rk8e import (DEVICE, RK05, RK05_WORDS, RK8E, blank_rk05_image, read_rk05_image,
                          write_rk05_image)


class Iot:
    def __init__(self, responses):
        self.responses = responses

    def ts_of(self, field):
        return [ts for ts, r in enumerate(self.responses, 1) if getattr(r, field)]

    db = property(lambda self: [(ts, r.db) for ts, r in enumerate(self.responses, 1) if r.db is not None])


def iot(rk, op, ac=0, initialize_at=None, device=DEVICE):
    responses, write_ts = [], None
    for ts in (1, 2, 3, 4):
        bus = BusView(1, device, op, ts)
        r = rk.present(bus)
        responses.append(r)
        rk.commit(bus, ts, ac if ts == write_ts else None, ts == initialize_at)
        if ts in (2, 3) and r.io_write_req:
            write_ts = ts + 1
    return Iot(responses)


def boundaries(rk, n):
    for _ in range(n):
        rk.at_boundary()


def dma_word(rk, memory):
    """One DMA cycle: `memory` is {(field, address): word}."""
    op = rk.dma_operation()
    if op[0] == "read":
        value = memory.get((op[1], op[2]), 0)
    else:
        memory[(op[1], op[2])] = value = op[3]
    rk.dma_transferred(value)
    rk.dma_advance()


def drained(rk, memory):
    while rk.dma_request():
        dma_word(rk, memory)


def ready():
    return RK05(blank_rk05_image())


class Images(unittest.TestCase):
    def test_simh_format_round_trip(self):
        image = blank_rk05_image()
        image[0], image[RK05_WORDS - 1] = 0o1234, 0o7777
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "pack.rk05"
            write_rk05_image(image, path)
            self.assertEqual(path.stat().st_size, 3_325_952)
            self.assertEqual(path.read_bytes()[:2], bytes([0o1234 & 0xFF, 0o1234 >> 8]))
            self.assertEqual(read_rk05_image(path), image)

    def test_a_short_file_is_padded_and_a_long_one_refused(self):
        with tempfile.TemporaryDirectory() as d:
            short, long = Path(d) / "short", Path(d) / "long"
            short.write_bytes(b"\x01\x00")
            long.write_bytes(bytes(2 * RK05_WORDS + 2))
            image = read_rk05_image(short)
            self.assertEqual((len(image), image[0], image[1]), (RK05_WORDS, 1, 0))
            with self.assertRaises(ValueError):
                read_rk05_image(long)

    def test_a_drive_refuses_an_image_of_the_wrong_size(self):
        with self.assertRaises(ValueError):
            RK05([0] * 100)


class IotTiming(unittest.TestCase):
    def test_requests_and_commit_points(self):
        # RK8E §17-§23: write in TS3 and AC clear at TP3 for DCLR and DLDC; write in TS4 and AC
        # clear at TP4 for DLCA and DLAG; AC clear and read in TS3 for DRST; skip in TS4 for DSKP;
        # AC clear at TP3 alone for DMAN.
        rk = RK8E([ready()])
        cases = {2: ([2], [3], []), 6: ([2], [3], []), 4: ([3], [4], []), 3: ([3], [4], []),
                 5: ([], [3], [3]), 7: ([], [3], [])}
        for op, (write, clear, read) in cases.items():
            r = iot(rk, op)
            with self.subTest(op=op):
                self.assertEqual((r.ts_of("io_write_req"), r.ts_of("io_clear_ac_req"),
                                  r.ts_of("io_read_req")), (write, clear, read))

    def test_unsupported_and_other_devices_are_silent(self):
        # RK8E §32: 6740 has no effect; device 73 is not this controller.
        rk = RK8E([ready()])
        for r in (iot(rk, 0), iot(rk, 5, device=0o73)):
            self.assertTrue(all((x.io_read_req, x.io_write_req, x.io_skip_req, x.io_clear_ac_req, x.db)
                                == (0, 0, 0, 0, None) for x in r.responses))

    def test_drst_drives_the_status_in_ts4(self):
        rk = RK8E([ready()])
        rk.status = 0o4002
        self.assertEqual(iot(rk, 5).db, [(4, 0o4002)])

    def test_registers_load_at_their_commit_points(self):
        rk = RK8E([ready()])
        iot(rk, 6, 0o0412)                                   # DLDC
        iot(rk, 4, 0o1234)                                   # DLCA
        self.assertEqual((rk.command, rk.current_address), (0o0412, 0o1234))


class Status(unittest.TestCase):
    def test_drive_bits_follow_the_selected_drive(self):
        # RK8E §5, §11: no drive reads 2200; a ready drive 0000; a seeking drive 2000. Clears
        # leave the drive's bits.
        rk = RK8E([ready()])
        self.assertEqual(rk.status_register(), 0)
        iot(rk, 6, 0o0002)                                   # select drive 1: absent
        self.assertEqual(rk.status_register(), 0o2200)
        iot(rk, 2, 0)                                        # DCLS
        self.assertEqual(rk.status_register(), 0o2200)
        self.assertFalse(rk.done_or_error())                 # §11.2: not part of Error

    def test_interrupt_needs_command_bit_8(self):
        rk = RK8E([ready()])
        iot(rk, 6, 0o3000)                                   # seek only, no interrupt enable
        iot(rk, 3, 0)
        self.assertTrue(rk.done_or_error())
        self.assertFalse(rk.interrupt_request())
        boundaries(rk, rk.seek_delay)                        # the seek ends (Done stays)
        iot(rk, 6, 0o3400)                                   # DLDC clears status
        self.assertFalse(rk.interrupt_request())
        iot(rk, 3, 0)
        self.assertTrue(rk.interrupt_request())


class SeekDone(unittest.TestCase):
    def test_dldc_with_command_7_sets_done_when_the_drive_is_ready(self):
        # RK8E §12, §22: no drive is selected while DLDC loads, so with COMMAND[7] set and the
        # selected drive ready, every DLDC sets Done, again after a DCLS; not for an absent drive.
        rk = RK8E([ready()])
        iot(rk, 6, 0o0200)
        self.assertEqual(rk.status_register(), 0o4000)
        iot(rk, 2, 0)                                        # DCLS
        iot(rk, 6, 0o0200)
        self.assertEqual(rk.status_register(), 0o4000)
        iot(rk, 6, 0o0202)                                   # drive 1: absent
        self.assertEqual(rk.status_register(), 0o2200)
        iot(rk, 6, 0o0000)
        self.assertEqual(rk.status_register(), 0)

    def test_a_seek_ending_on_the_selected_drive_sets_done_only_with_command_7(self):
        for command, expected in ((0o3000, 0), (0o3200, 0o4000)):
            rk = RK8E([ready()], seek_delay=2)
            iot(rk, 6, command)
            iot(rk, 3, 0o6200)                               # seek to cylinder 100: Done at once
            iot(rk, 2, 0)                                    # DCLS
            boundaries(rk, 2)
            with self.subTest(command=oct(command)):
                self.assertEqual(rk.status_register(), expected)


class Transfers(unittest.TestCase):
    def test_read_offers_words_after_the_access_delay(self):
        # RK8E §26: a read moves the sector to memory at the Current Address, then Done.
        drive = ready()
        drive.image[0:256] = type(drive.image)("H", range(256))
        rk = RK8E([drive], access_delay=2)
        iot(rk, 4, 0o7700)
        iot(rk, 6, 0o0010)                                   # read, field 1
        iot(rk, 3, 0)
        self.assertFalse(rk.dma_request())
        boundaries(rk, 2)
        memory = {}
        drained(rk, memory)
        self.assertEqual([memory[(1, (0o7700 + i) & 0o7777)] for i in range(256)], list(range(256)))
        self.assertEqual((rk.current_address, rk.status_register()), (0o0300, 0o4000))

    def test_busy_refusals(self):
        # RK8E §15: DLAG, DLCA, DLDC, and DCLD refused while busy; DCLS sets the error too.
        rk = RK8E([ready()], access_delay=5)
        iot(rk, 3, 0)                                        # a read starts
        for op, ac in ((6, 0o0400), (4, 0o1234), (3, 0o0017), (2, 2), (2, 0)):
            iot(rk, 2, 3)                                    # DCLR 11: status only
            iot(rk, op, ac)
            with self.subTest(op=op, ac=ac):
                self.assertEqual(rk.status_register(), 0o0100)
        self.assertEqual((rk.command, rk.current_address, rk.disk_address), (0, 0, 0))

    def test_an_unused_function_times_out_after_280_ms(self):
        # RK8E §8.5: DLAG with function 7 keeps the controller busy until Timeout Error and Done.
        rk = RK8E([ready()])
        iot(rk, 6, 0o7000)
        iot(rk, 3, 0)
        rk.at_boundary(1_000)                                # the deadline: 280 ms from here
        rk.at_boundary(280_000_999)
        self.assertTrue(rk.busy)
        self.assertFalse(rk.dma_request())
        iot(rk, 6, 0o0000)                                   # refused: busy
        self.assertEqual(rk.status_register(), 0o0100)
        rk.at_boundary(280_001_000)
        self.assertEqual((rk.busy, rk.status_register()), (False, 0o4140))

    def test_dclc_aborts_and_clears_command_and_current_address(self):
        # RK8E §18.2.2: not the Disk Address Register (MAINDEC-08-DHRKA-E, TST21, TST83).
        rk = RK8E([ready()], access_delay=1)
        iot(rk, 4, 0o1000)
        iot(rk, 6, 0o4010)
        iot(rk, 3, 0o0123)
        iot(rk, 2, 1)
        self.assertEqual((rk.busy, rk.command, rk.current_address, rk.disk_address, rk.status),
                         (False, 0, 0, 0o0123, 0))
        self.assertFalse(rk.dma_request())


class Initialization(unittest.TestCase):
    def test_initialize_keeps_packs_and_write_protection(self):
        # RK8E §28: registers and operations cleared; packs and WT PROT kept; seeks cancelled.
        drive = RK05(blank_rk05_image(), write_protect=True)
        rk = RK8E([drive])
        iot(rk, 6, 0o3000)
        iot(rk, 3, 0o6200)                                   # seek to cylinder 100
        iot(rk, 5, initialize_at=2)
        self.assertEqual((rk.command, rk.status_register(), drive.seek_to), (0, 0, None))
        self.assertTrue(drive.write_protect)
        self.assertIsNotNone(drive.image)


if __name__ == "__main__":
    unittest.main()
