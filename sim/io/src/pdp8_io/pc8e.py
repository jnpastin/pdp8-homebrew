"""PC8E-compatible paper-tape reader and punch controller at the timing-state level.

Source: docs/07-io/10-controllers/02-pc8e-paper-tape.md (PC8E): device addresses 01 (reader) and
02 (punch); each IOT's request and commit points are those of PC8E §10-§22.

How the reader acquires a character and when the punch completes one are outside the controller
contract (PC8E §9.4, §16.4). This model gives them in one of two ways. Without `timed`, a requested
character arrives, and an accepted punch character completes, after `reader_delay` and
`punch_delay` instruction boundaries. With `timed`, they follow the PC8-E and its PC04 reader/punch
in simulated time (`now_ns`, from the major-state clock), as the PDP-8/E Maintenance Manual,
volume 3, chapter 2 describes them:

- The reader. "When the tape is stopped, a character is always directly over the PC04 photoarray",
  and an RFC loads it at once (§2.2, p. 2-5). The motor then steps the tape, two steps a character,
  "once every 1.67 ms" in continuous operation (§2.3, p. 2-9): 300 characters a second (Small
  Computer Handbook, 1973, p. 6-11). The reader keeps running only if the next RFC comes "between
  each RDR DATA STROBE and the next CLOCK PULSE", one step after the character loads (p. 2-16);
  otherwise it stops at that clock pulse with the next character over the photoarray, and "the RDR
  ENA flip-flop can be set again only after a 40-ms delay" (p. 2-5). From a stop "the first CLOCK
  PULSE period is 5 ms", ramping to 1.67 ms by an adjustable amount (p. 2-9); this model takes the
  first step after a stop as 5 ms and every later one as 1.67 ms, which is inferred. Reading one
  character at a time, each from a stop, then takes 45 ms a character, about 22 a second, where
  the Handbook gives "25 characters/second" for start-stop reading (p. 6-11).
- The punch. "The punch motor operates continuously"; a punch operation waits for the PUNCH SYNC
  at the start of the next mechanical cycle, punches during a 10-ms PUNCH DONE, and "at the end of
  the PUNCH DONE signal, the PUNCH FLAG flip-flop is set" (p. 2-2, p. 2-4). This model puts a sync
  every 20 ms from time zero, a cycle per character at the Handbook's 50 characters a second
  (p. 6-11); the cycle's length and phase are inferred.

PPC and PLS always load the punch buffer, and begin a punch operation if none is in progress
(PC8E §16.3). The operation outputs the buffer as it is when output begins: when timed, at the
operation's PUNCH SYNC (inferred), taken at the first boundary at or after it; otherwise as the
operation completes, `punch_delay` boundaries after it began.

The reader reads `tape` in order, looping if `loop` is set; at the end of a tape that does not
loop, a requested character never arrives (PC8E §3: no end-of-tape detection; the real reader
loads two or three characters of 377 first, vol. 3 p. 2-16). Every completed punch character is
appended to `punched`.

`at_boundary(now_ns)` is called after each TP4 that completes an instruction and after INTERRUPT
TP4, so the instruction-level reference model completes a character at the same instruction. A
request or a punch operation is scheduled at the first boundary after it, as the KL8E's
teleprinter output is.
"""

from __future__ import annotations

import zlib

from .bus import BusView, Response

READER, PUNCH = 0o01, 0o02

STEP_NS = 1_666_667          # reader motor step in continuous operation (1.67 ms; 300 characters/s)
FIRST_STEP_NS = 5_000_000    # the first step after a stop (inferred: the ramp is not modelled)
STOP_NS = 40_000_000         # the reader cannot restart for 40 ms after it stops
PUNCH_CYCLE_NS = 20_000_000  # a punch mechanical cycle (inferred from 50 characters/s)
PUNCH_DONE_NS = 10_000_000   # PUNCH DONE, from the cycle's PUNCH SYNC to the punch flag


class PC8E:
    def __init__(self, tape: bytes = b"", loop: bool = False, timed: bool = False,
                 reader_delay: int = 3, punch_delay: int = 3):
        self.tape = bytes(tape)
        self.loop = loop
        self.timed = timed
        self.reader_delay = reader_delay
        self.punch_delay = punch_delay
        self.position = 0                 # the next tape character
        self.motor_strobe = None          # timed: when the reader last loaded a character
        self.motor_from_stop = True       # ... and whether that was from a stop
        self.punched: list[int] = []
        self.punched_digest = (0, 0)
        self.initialize()

    # -- state ---------------------------------------------------------------------------------

    def initialize(self):
        """PC8E §8: buffers 000, flags clear, shared interrupt enable set, operations cancelled.
        The reader motor and the punch cycle are mechanical and carry on."""
        self.reader_buffer = 0
        self.reader_flag = 0
        self.punch_buffer = 0
        self.punch_flag = 0
        self.interrupt_enable = 1
        self.reader_countdown = None      # a requested character: boundaries until it arrives
                                          # (0 while pending, when timed)
        self.reader_due = None            # timed: when it loads
        self.reader_due_from_stop = None  # ... and whether the motor starts from a stop for it
        self.punch_countdown = None       # a punch operation in progress, as reader_countdown
        self.punch_due = None
        self.punch_output = None          # the character it outputs, once output begins
        self._transfer = None             # "read" or "write" accepted for the TS after TP2/TP3
        self._asserted = Response()

    def state(self) -> dict:
        return {k: getattr(self, k) for k in (
            "reader_buffer", "reader_flag", "punch_buffer", "punch_flag", "interrupt_enable",
            "reader_countdown", "reader_due", "reader_due_from_stop", "punch_countdown", "punch_due",
            "punch_output",
            "position", "motor_strobe", "motor_from_stop", "tape", "loop", "timed", "reader_delay",
            "punch_delay", "punched_digest")}

    def interrupt_request(self) -> bool:
        """PC8E §7: INTERRUPT_ENABLE AND (READER_FLAG OR PUNCH_FLAG)."""
        return bool(self.interrupt_enable and (self.reader_flag or self.punch_flag))

    def _reader_load_time(self, now_ns: int):
        """When a character requested at `now_ns` loads, and whether the motor starts from a stop."""
        if self.motor_strobe is None:
            return now_ns, True
        clock = self.motor_strobe + (FIRST_STEP_NS if self.motor_from_stop else STEP_NS)
        if now_ns < clock:                                   # requested in time: continuous
            return clock + STEP_NS, False
        return max(now_ns, clock + STOP_NS), True            # stopped at that clock pulse

    def at_boundary(self, now_ns: int = 0):
        if self.reader_countdown is not None and (self.loop or self.position < len(self.tape)):
            if not self.timed:
                self.reader_countdown -= 1
                done = self.reader_countdown <= 0
            else:
                if self.reader_due is None:
                    self.reader_due, self.reader_due_from_stop = self._reader_load_time(now_ns)
                done = now_ns >= self.reader_due
            if done:
                self.reader_buffer = self.tape[self.position]
                self.position = (self.position + 1) % len(self.tape) if self.loop else self.position + 1
                self.reader_flag = 1
                if self.timed:
                    self.motor_strobe, self.motor_from_stop = self.reader_due, self.reader_due_from_stop
                self.reader_countdown = self.reader_due = self.reader_due_from_stop = None
        if self.punch_countdown is not None:
            if not self.timed:
                self.punch_countdown -= 1
                done = self.punch_countdown <= 0
                if done:                                         # output begins as it completes
                    self.punch_output = self.punch_buffer
            else:
                if self.punch_due is None:
                    sync = -(-now_ns // PUNCH_CYCLE_NS) * PUNCH_CYCLE_NS
                    self.punch_due = sync + PUNCH_DONE_NS
                if self.punch_output is None and now_ns >= self.punch_due - PUNCH_DONE_NS:
                    self.punch_output = self.punch_buffer        # the PUNCH SYNC: output begins
                done = now_ns >= self.punch_due
            if done:
                self.punch_flag = 1
                self._punch(self.punch_output)
                self.punch_countdown = self.punch_due = self.punch_output = None

    def _punch(self, character: int):
        """A character is punched. `punched_digest` (count, CRC-32) lets lock-step compare the
        whole tape at every step."""
        self.punched.append(character)
        count, crc = self.punched_digest
        self.punched_digest = (count + 1, zlib.crc32(bytes((character,)), crc))

    # -- interface -------------------------------------------------------------------------------

    def _selected(self, bus: BusView):
        if bus.console or not bus.iot_active or bus.ioa not in (READER, PUNCH):
            return None
        return bus.ioa, bus.iop

    def present(self, bus: BusView) -> Response:
        """The response inputs for this TS, from registered state."""
        r = Response(int_req=self.interrupt_request())
        sel = self._selected(bus)
        if sel is not None:
            device, op = sel
            ts = bus.ts
            if device == READER:
                if op == 1 and ts == 4:                          # RSF
                    r.io_skip_req = self.reader_flag
                elif (op == 2 and ts == 2) or (op == 6 and ts == 3):
                    r.io_read_req = 1                            # RRB: read in TS3; RRB RFC: in TS4
            else:
                if op == 1 and ts == 4:                          # PSF
                    r.io_skip_req = self.punch_flag
                elif op in (4, 6) and ts == 2:                   # PPC, PLS: write in TS3
                    r.io_write_req = 1
            if self._transfer == ("read", ts):
                r.db = self.reader_buffer
        self._asserted = r
        return r

    def commit(self, bus: BusView, tp, db_write, initialize: bool):
        """Commit at TP1-TP4 (`tp` = 1..4) or the console TP (`tp` = "C")."""
        if initialize:                                           # PC8E §8: overrides everything else
            self.initialize()
            return
        sel = self._selected(bus)
        if sel is None:
            self._transfer = None
            return
        device, op = sel
        asserted = self._asserted
        done = self._transfer[0] if self._transfer is not None and self._transfer[1] == tp else None
        if device == READER:
            if op == 0 and tp == 2:                              # RPE
                self.interrupt_enable = 1
            elif op == 2 and done == "read":                     # RRB, at TP3
                self.reader_flag = 0
            elif op in (4, 6) and tp == 3:                       # RFC, RRB RFC: request the next
                self.reader_flag = 0
                self.reader_countdown = self.reader_delay if not self.timed else 0
                self.reader_due = self.reader_due_from_stop = None
        else:
            if op == 0 and tp == 2:                              # PCE
                self.interrupt_enable = 0
            elif op == 2 and tp == 3:                            # PCF
                self.punch_flag = 0
            elif op in (4, 6) and done == "write":               # PPC, PLS, at TP3
                self.punch_buffer = db_write & 0o377
                if self.punch_countdown is None:                 # §16.3: begin an operation
                    self.punch_countdown = self.punch_delay if not self.timed else 0
                if op == 6:
                    self.punch_flag = 0
        # A request accepted at TP2 or TP3 transfers in the following TS (MST §5.2).
        if tp in (2, 3) and (asserted.io_read_req or asserted.io_write_req):
            self._transfer = ("read" if asserted.io_read_req else "write", tp + 1)
        elif done is not None or tp == 4:
            self._transfer = None


class PC8EPunchLoop:
    """The PC8E's punched tape fed into its own reader: test equipment, not a device model.

    MAINDEC-08-DHPCA PRG7 punches the special binary count pattern and reads it back with the tape
    running from the punch into the reader: "punch about 20 inches (maximum) of blank leader, and
    load reader with the blank leader. The punch to reader slack should not be excessive" (§4.8).
    The PC8E's reader tape is that leader (`PC8E(bytes(leader))`, not looped); at each instruction
    boundary every character punched since the last is added to its end, so the reader reads what
    has been punched, in order, and cannot read a character not yet punched. It must follow its
    PC8E in the device list. It has no IOTs and no interrupt.
    """

    def __init__(self, pc8e):
        if pc8e.loop:
            raise ValueError("the punch-to-reader loop needs a reader tape that does not loop")
        self.pc8e = pc8e
        self.fed = 0                      # punched characters added to the reader's tape

    def state(self) -> dict:
        return {"fed": self.fed}

    def at_boundary(self, now_ns: int = 0):
        punched = self.pc8e.punched
        if len(punched) > self.fed:
            self.pc8e.tape += bytes(punched[self.fed:])
            self.fed = len(punched)

    # -- the rest of the controller interface (no IOTs, no interrupt) ---------------------------

    def initialize(self):
        pass

    def present(self, bus):
        return Response()

    def commit(self, bus, tp, db_write, initialize: bool):
        pass

    def interrupt_request(self) -> bool:
        return False

    def selects(self, device: int) -> bool:
        return False
