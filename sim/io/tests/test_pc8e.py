"""The PC8E controller model on its own, driven at the external-IOT interface with no CPU.

Each test checks a rule of docs/07-io/10-controllers/02-pc8e-paper-tape.md (PC8E §n), or, for the
timed reader and punch, of the PDP-8/E Maintenance Manual, volume 3, chapter 2, as pdp8_io.pc8e
gives it. The CPU side is played by `iot()`: for TS1-TS4 it presents the bus, collects the
controller's response, and commits the TP. A read or write accepted at TP2 or TP3 transfers in the
following TS (MST §5.2), and for a write the harness drives AC on DB in that TS, as CPU control does.
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_io.bus import BusView
from pdp8_io.pc8e import PC8E, PUNCH, READER, PC8EPunchLoop

MS = 1_000_000


class Iot:
    """The controller's responses over one IOT, and its flags after each TP."""

    def __init__(self, responses, after):
        self.responses, self.after = responses, after

    read_ts = property(lambda self: next((ts for ts, r in enumerate(self.responses, 1) if r.io_read_req), None))
    write_ts = property(lambda self: next((ts for ts, r in enumerate(self.responses, 1) if r.io_write_req), None))
    skip = property(lambda self: self.responses[3].io_skip_req)             # TS4
    db = property(lambda self: [(ts, r.db) for ts, r in enumerate(self.responses, 1) if r.db is not None])

    def silent(self):
        return all((r.io_read_req, r.io_write_req, r.io_skip_req, r.io_clear_ac_req, r.db)
                   == (0, 0, 0, 0, None) for r in self.responses)


def iot(pc, device, op, ac=0, iot_active=1, console=False, initialize_at=None):
    """`initialize_at`: a TP at which /INITIALIZE is asserted. `after[tp]` holds the (reader flag,
    punch flag, punch buffer) after that TP's commit."""
    responses, after, write_ts = [], {}, None
    for ts in (1, 2, 3, 4):
        bus = BusView(iot_active, device, op, ts, console)
        r = pc.present(bus)
        responses.append(r)
        pc.commit(bus, ts, ac if ts == write_ts else None, ts == initialize_at)
        after[ts] = (pc.reader_flag, pc.punch_flag, pc.punch_buffer)
        if ts in (2, 3) and r.io_write_req:
            write_ts = ts + 1
    return Iot(responses, after)


def boundaries(pc, n, now_ns=0):
    for _ in range(n):
        pc.at_boundary(now_ns)


def read_one(pc):
    """RFC, then the boundaries until the character arrives."""
    iot(pc, READER, 4)
    boundaries(pc, pc.reader_delay)


class Initialization(unittest.TestCase):
    def test_initialized_state(self):
        # §8: buffers 000, both flags clear, shared interrupt enable set, no contribution.
        pc = PC8E()
        self.assertEqual((pc.reader_buffer, pc.reader_flag, pc.punch_buffer, pc.punch_flag,
                          pc.interrupt_enable), (0, 0, 0, 0, 1))
        self.assertFalse(pc.interrupt_request())

    def test_initialize_cancels_operations_and_overrides_the_iot(self):
        # §8: /INITIALIZE cancels an operation not yet complete; no other action commits at that TP.
        pc = PC8E(b"\101")
        iot(pc, READER, 4)                                       # RFC: a character requested
        iot(pc, PUNCH, 6, ac=0o102)                              # PLS: a character accepted
        iot(pc, READER, 0, initialize_at=2)                      # RPE, /INITIALIZE at its TP2
        iot(pc, PUNCH, 0, initialize_at=2)                       # PCE at TP2, overridden
        boundaries(pc, 10)
        self.assertEqual((pc.reader_flag, pc.punch_flag, pc.punched, pc.position), (0, 0, [], 0))
        self.assertEqual(pc.interrupt_enable, 1)


class Reader(unittest.TestCase):
    def setUp(self):
        self.pc = PC8E(b"\101\302\003")

    def test_rsf_skips_only_on_the_flag(self):
        # §12: skip in TS4 when the reader flag is set; no state change.
        self.assertEqual(iot(self.pc, READER, 1).skip, 0)
        read_one(self.pc)
        self.assertEqual(iot(self.pc, READER, 1).skip, 1)
        self.assertEqual(self.pc.reader_flag, 1)

    def test_rfc_requests_the_next_character(self):
        # §9.4, §14: RFC clears the flag at TP3; the character arrives later and sets the flag.
        read_one(self.pc)
        r = iot(self.pc, READER, 4)
        self.assertTrue(r.silent())
        self.assertEqual((r.after[2][0], r.after[3][0]), (1, 0))
        boundaries(self.pc, self.pc.reader_delay - 1)
        self.assertEqual(self.pc.reader_flag, 0)
        boundaries(self.pc, 1)
        self.assertEqual((self.pc.reader_flag, self.pc.reader_buffer), (1, 0o302))

    def test_rrb_reads_in_ts3_and_clears_the_flag_at_tp3(self):
        # §13: IO_READ_REQ in TS2, the buffer on DB in TS3, flag cleared at TP3, no AC clear.
        read_one(self.pc)
        r = iot(self.pc, READER, 2)
        self.assertEqual((r.read_ts, r.db), (2, [(3, 0o101)]))
        self.assertFalse(any(x.io_clear_ac_req for x in r.responses))
        self.assertEqual((r.after[2][0], r.after[3][0]), (1, 0))
        boundaries(self.pc, 10)
        self.assertEqual(self.pc.reader_flag, 0)                 # RRB requests nothing

    def test_rrb_rfc_reads_the_old_character_in_ts4(self):
        # §15: IO_READ_REQ in TS3, flag cleared and next character requested at TP3, and the
        # previous buffer on DB in TS4; the next character arrives later.
        read_one(self.pc)
        r = iot(self.pc, READER, 6)
        self.assertEqual((r.read_ts, r.db), (3, [(4, 0o101)]))
        self.assertEqual((r.after[2][0], r.after[3][0]), (1, 0))
        boundaries(self.pc, self.pc.reader_delay)
        self.assertEqual((self.pc.reader_flag, self.pc.reader_buffer), (1, 0o302))

    def test_flag_set_keeps_the_character(self):
        # §9.3: the visible character is not replaced while the flag is set.
        read_one(self.pc)
        boundaries(self.pc, 10)
        self.assertEqual((self.pc.reader_buffer, self.pc.position), (0o101, 1))

    def test_end_of_tape_leaves_the_flag_clear(self):
        # §3: no end-of-tape detection; a character requested past the end never arrives.
        for _ in range(3):
            read_one(self.pc)
        iot(self.pc, READER, 4)
        boundaries(self.pc, 10)
        self.assertEqual((self.pc.reader_flag, self.pc.reader_buffer), (0, 0o003))

    def test_a_tape_loop_wraps(self):
        pc = PC8E(b"\001\002", loop=True)
        got = []
        for _ in range(5):
            read_one(pc)
            got.append(pc.reader_buffer)
        self.assertEqual(got, [1, 2, 1, 2, 1])


class Punch(unittest.TestCase):
    def setUp(self):
        self.pc = PC8E()

    def test_psf_and_pcf(self):
        # §19, §20: PSF skips on the punch flag; PCF clears it at TP3.
        self.assertEqual(iot(self.pc, PUNCH, 1).skip, 0)
        iot(self.pc, PUNCH, 6, ac=0o001)
        boundaries(self.pc, self.pc.punch_delay)
        self.assertEqual(iot(self.pc, PUNCH, 1).skip, 1)
        r = iot(self.pc, PUNCH, 2)
        self.assertTrue(r.silent())
        self.assertEqual((r.after[2][1], r.after[3][1]), (1, 0))

    def test_pls_accepts_at_tp3_clears_the_flag_and_completes_later(self):
        # §22: IO_WRITE_REQ in TS2, DB written in TS3, buffer and flag clear at TP3; §16.4: the flag
        # sets only when the punch completes. AC[11:8] is ignored (§6.2).
        iot(self.pc, PUNCH, 6, ac=0o001)
        boundaries(self.pc, self.pc.punch_delay)
        r = iot(self.pc, PUNCH, 6, ac=0o7377)
        self.assertEqual(r.write_ts, 2)
        self.assertEqual((r.after[2][1:], r.after[3][1:]), ((1, 0o001), (0, 0o377)))
        boundaries(self.pc, self.pc.punch_delay - 1)
        self.assertEqual(self.pc.punch_flag, 0)
        boundaries(self.pc, 1)
        self.assertEqual((self.pc.punch_flag, self.pc.punched), (1, [0o001, 0o377]))

    def test_ppc_loads_at_tp3_and_leaves_the_flag(self):
        # §21: IO_WRITE_REQ in TS2, DB written in TS3, buffer at TP3; PPC does not clear the flag.
        iot(self.pc, PUNCH, 6, ac=0o001)
        boundaries(self.pc, self.pc.punch_delay)
        r = iot(self.pc, PUNCH, 4, ac=0o252)
        self.assertEqual(r.write_ts, 2)
        self.assertEqual((r.after[2][1:], r.after[3][1:]), ((1, 0o001), (1, 0o252)))
        boundaries(self.pc, self.pc.punch_delay)
        self.assertEqual(self.pc.punched, [0o001, 0o252])

    def test_a_replacement_before_output_begins_is_output_once(self):
        # §16.3: PLS 377 then PLS 000 before the first boundary: one operation, which outputs 000.
        for ac in (0o377, 0o000):
            self.assertEqual(iot(self.pc, PUNCH, 6, ac=ac).write_ts, 2)
        self.assertEqual(self.pc.punch_buffer, 0o000)
        boundaries(self.pc, self.pc.punch_delay + 5)
        self.assertEqual((self.pc.punch_flag, self.pc.punched), (1, [0o000]))

    def test_pls_during_an_operation_replaces_the_character_and_clears_the_flag(self):
        # §16.3, §22: PLS during an operation begins no other and clears the flag the previous
        # operation set. Untimed, output begins as the operation completes, so PLS's character is
        # the one output.
        iot(self.pc, PUNCH, 6, ac=0o001)
        boundaries(self.pc, self.pc.punch_delay)                 # 001 punched, the flag set
        iot(self.pc, PUNCH, 4, ac=0o003)                         # PPC: an operation begins
        boundaries(self.pc, 1)
        r = iot(self.pc, PUNCH, 6, ac=0o002)                     # PLS during the operation
        self.assertEqual((r.write_ts, r.after[3][1:]), (2, (0, 0o002)))
        boundaries(self.pc, self.pc.punch_delay + 5)
        self.assertEqual((self.pc.punch_flag, self.pc.punched), (1, [0o001, 0o002]))


class Interrupts(unittest.TestCase):
    def test_contribution_is_enable_and_either_flag(self):
        # §7, §24: INTERRUPT_ENABLE AND (READER_FLAG OR PUNCH_FLAG); RPE sets and PCE clears the
        # enable at TP2.
        pc = PC8E(b"\001")
        read_one(pc)
        self.assertTrue(pc.interrupt_request())
        r = iot(pc, PUNCH, 0)                                    # PCE
        self.assertTrue(r.silent())
        self.assertEqual((pc.interrupt_enable, pc.interrupt_request()), (0, False))
        iot(pc, READER, 0)                                       # RPE
        self.assertTrue(pc.interrupt_request())
        iot(pc, READER, 2)                                       # RRB clears the reader flag
        self.assertFalse(pc.interrupt_request())
        iot(pc, PUNCH, 6, ac=0o001)
        boundaries(pc, pc.punch_delay)
        self.assertTrue(pc.interrupt_request())
        self.assertTrue(pc.present(BusView(0, None, None, 1)).int_req)

    def test_enable_changes_at_tp2(self):
        pc = PC8E()
        pc.interrupt_enable = 0
        bus = BusView(1, READER, 0, 1)
        pc.present(bus)
        pc.commit(bus, 1, None, False)
        self.assertEqual(pc.interrupt_enable, 0)
        bus = BusView(1, READER, 0, 2)
        pc.present(bus)
        pc.commit(bus, 2, None, False)
        self.assertEqual(pc.interrupt_enable, 1)


class Selection(unittest.TestCase):
    def test_unsupported_operations_are_ignored(self):
        # §25: 6013, 6015, 6017, 6023, 6025, 6027 have no effect.
        pc = PC8E(b"\001")
        read_one(pc)
        iot(pc, PUNCH, 6, ac=0o002)
        boundaries(pc, pc.punch_delay)
        before = pc.state()
        for device in (READER, PUNCH):
            for op in (3, 5, 7):
                self.assertTrue(iot(pc, device, op, ac=0o7777).silent())
        self.assertEqual(pc.state(), before)

    def test_responds_only_to_its_addresses_during_an_iot(self):
        pc = PC8E(b"\001")
        read_one(pc)
        self.assertTrue(iot(pc, 0o03, 1).silent())               # another device
        self.assertTrue(iot(pc, READER, 1, iot_active=0).silent())
        self.assertTrue(iot(pc, READER, 1, console=True).silent())


class TimedReader(unittest.TestCase):
    """Vol. 3 §2.2-§2.7: from a stop the character over the photoarray loads at once; the next
    loads two steps later if requested within one step; otherwise the reader stops and restarts
    no sooner than 40 ms after."""

    def rfc_at(self, pc, now_ns):
        iot(pc, READER, 4)
        pc.at_boundary(now_ns)
        return pc.reader_due if pc.reader_flag == 0 else pc.motor_strobe

    def test_first_character_loads_at_once(self):
        pc = PC8E(b"\001\002", timed=True)
        iot(pc, READER, 4)
        pc.at_boundary(7 * MS)
        self.assertEqual((pc.reader_flag, pc.reader_buffer, pc.motor_strobe), (1, 1, 7 * MS))

    def test_continuous_reading(self):
        pc = PC8E(bytes(10), timed=True)
        self.rfc_at(pc, 0)                                       # from a stop: at 0
        due = self.rfc_at(pc, 1 * MS)                            # within the first step (5 ms)
        self.assertEqual(due, 5 * MS + 1_666_667)
        pc.at_boundary(due)
        due2 = self.rfc_at(pc, due + 1 * MS)                     # within a 1.67-ms step
        self.assertEqual(due2, due + 2 * 1_666_667)
        pc.at_boundary(due2 - 1)
        self.assertEqual(pc.reader_flag, 0)
        pc.at_boundary(due2)
        self.assertEqual(pc.reader_flag, 1)

    def test_a_late_request_stops_the_reader_for_40_ms(self):
        pc = PC8E(bytes(10), timed=True)
        self.rfc_at(pc, 0)
        due = self.rfc_at(pc, 1 * MS)
        pc.at_boundary(due)
        late = self.rfc_at(pc, due + 2 * MS)                     # after the next clock pulse
        self.assertEqual(late, due + 1_666_667 + 40 * MS)
        pc.at_boundary(late)
        self.assertEqual(pc.motor_from_stop, True)
        much_later = 500 * MS                                    # long stopped: at once
        self.assertEqual(self.rfc_at(pc, much_later), much_later)

    def test_start_stop_reading_takes_45_ms_a_character(self):
        # Each character requested after the reader has stopped: 5-ms first step, then 40 ms.
        pc = PC8E(bytes(30), timed=True)
        now = 0
        for _ in range(25):
            iot(pc, READER, 4)
            pc.at_boundary(now)
            while not pc.reader_flag:
                now += 10_000
                pc.at_boundary(now)
            now += 6 * MS                                        # the program is slow to ask again
        self.assertEqual(pc.motor_strobe, 24 * 45 * MS)

    def test_initialize_cancels_a_scheduled_character(self):
        pc = PC8E(bytes(10), timed=True)
        self.rfc_at(pc, 0)
        due = self.rfc_at(pc, 1 * MS)
        iot(pc, READER, 1, initialize_at=1)
        pc.at_boundary(due)
        self.assertEqual((pc.reader_flag, pc.position, pc.motor_strobe, pc.motor_from_stop), (0, 1, 0, True))


class TimedPunch(unittest.TestCase):
    """Vol. 3 p. 2-4: an operation waits for the next PUNCH SYNC (every 20 ms, inferred), punches
    the buffer as it is then, and the flag sets 10 ms after it."""

    def test_flag_10_ms_after_the_next_sync(self):
        pc = PC8E(timed=True)
        iot(pc, PUNCH, 6, ac=0o001)
        pc.at_boundary(3 * MS)
        self.assertEqual(pc.punch_due, 30 * MS)
        pc.at_boundary(30 * MS - 1)
        self.assertEqual(pc.punch_flag, 0)
        pc.at_boundary(30 * MS)
        self.assertEqual((pc.punch_flag, pc.punched), (1, [0o001]))

    def test_the_buffer_at_the_sync_is_punched(self):
        # §16.3: a PLS before the sync replaces the character; one after it is not punched.
        pc = PC8E(timed=True)
        iot(pc, PUNCH, 6, ac=0o377)
        pc.at_boundary(3 * MS)                                   # sync at 20 ms
        iot(pc, PUNCH, 6, ac=0o000)
        pc.at_boundary(19 * MS)
        pc.at_boundary(20 * MS)                                  # output begins: 000
        iot(pc, PUNCH, 6, ac=0o125)
        pc.at_boundary(25 * MS)
        pc.at_boundary(30 * MS)
        pc.at_boundary(60 * MS)
        self.assertEqual((pc.punch_flag, pc.punched, pc.punch_buffer), (1, [0o000], 0o125))

    def test_back_to_back_characters_punch_at_50_a_second(self):
        pc = PC8E(timed=True)
        now = 0
        for char in range(50):
            iot(pc, PUNCH, 6, ac=char)
            pc.at_boundary(now)
            now = pc.punch_due
            pc.at_boundary(now)
        self.assertEqual((len(pc.punched), now), (50, 50 * 20 * MS - 10 * MS))


class PunchLoop(unittest.TestCase):
    """PC8EPunchLoop: the punched tape fed into the reader after its leader (test equipment)."""

    def test_the_reader_reads_the_leader_then_what_is_punched(self):
        pc = PC8E(bytes(1))
        loop = PC8EPunchLoop(pc)
        read_one(pc)
        self.assertEqual((pc.reader_buffer, pc.reader_flag), (0, 1))
        iot(pc, READER, 4)                                       # RFC: past the leader, waits
        boundaries(pc, 10)
        self.assertEqual(pc.reader_flag, 0)
        iot(pc, PUNCH, 6, ac=0o123)                              # PLS 123
        for _ in range(pc.punch_delay + 1):
            pc.at_boundary()
            loop.at_boundary()
        self.assertEqual((pc.tape, loop.state()), (bytes([0, 0o123]), {"fed": 1}))
        boundaries(pc, pc.reader_delay)
        self.assertEqual((pc.reader_buffer, pc.reader_flag), (0o123, 1))

    def test_a_looped_tape_is_refused(self):
        with self.assertRaises(ValueError):
            PC8EPunchLoop(PC8E(bytes(1), loop=True))


if __name__ == "__main__":
    unittest.main()
