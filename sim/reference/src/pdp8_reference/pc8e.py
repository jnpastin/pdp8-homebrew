"""PC8E-compatible paper-tape reader and punch controller, at the instruction level, for the
reference model.

Source: docs/07-io/10-controllers/02-pc8e-paper-tape.md (PC8E) §5-§25. Every effect the contract
commits does so at TP2 or TP3, so each is applied at once and is visible to the
interrupt-recognition decision at that instruction's completion; no IOT has a `late` action.

Reader and punch completion follow the same rules as the timing-state model (sim/io), which gives
their sources: after `reader_delay` and `punch_delay` instruction boundaries or, when `timed`, at
the simulated time the PC8-E and its PC04 reader/punch would complete them (the reference model
keeps the same major-state clock).
"""

from __future__ import annotations

import zlib

READER, PUNCH = 0o01, 0o02

STEP_NS = 1_666_667
FIRST_STEP_NS = 5_000_000
STOP_NS = 40_000_000
PUNCH_CYCLE_NS = 20_000_000
PUNCH_DONE_NS = 10_000_000


class PC8E:
    def __init__(self, tape: bytes = b"", loop: bool = False, timed: bool = False,
                 reader_delay: int = 3, punch_delay: int = 3):
        self.tape = bytes(tape)
        self.loop = loop
        self.timed = timed
        self.reader_delay = reader_delay
        self.punch_delay = punch_delay
        self.position = 0
        self.motor_strobe = None
        self.motor_from_stop = True
        self.punched: list[int] = []
        self.punched_digest = (0, 0)
        self.initialize()

    @classmethod
    def from_state(cls, state: dict, punched=()) -> PC8E:
        device = cls()
        for key, value in state.items():
            setattr(device, key, value)
        device.punched = list(punched)
        return device

    def initialize(self):
        """PC8E §8."""
        self.reader_buffer = 0
        self.reader_flag = 0
        self.punch_buffer = 0
        self.punch_flag = 0
        self.interrupt_enable = 1
        self.reader_countdown = None
        self.reader_due = None
        self.reader_due_from_stop = None
        self.punch_countdown = None
        self.punch_due = None
        self.punch_output = None

    def interrupt_request(self) -> bool:
        return bool(self.interrupt_enable and (self.reader_flag or self.punch_flag))

    def _reader_load_time(self, now_ns: int):
        if self.motor_strobe is None:
            return now_ns, True
        clock = self.motor_strobe + (FIRST_STEP_NS if self.motor_from_stop else STEP_NS)
        if now_ns < clock:
            return clock + STEP_NS, False
        return max(now_ns, clock + STOP_NS), True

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
                if done:
                    self.punch_output = self.punch_buffer
            else:
                if self.punch_due is None:
                    self.punch_due = -(-now_ns // PUNCH_CYCLE_NS) * PUNCH_CYCLE_NS + PUNCH_DONE_NS
                if self.punch_output is None and now_ns >= self.punch_due - PUNCH_DONE_NS:
                    self.punch_output = self.punch_buffer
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

    def selects(self, device: int) -> bool:
        return device in (READER, PUNCH)

    def _request_character(self):
        self.reader_flag = 0
        self.reader_countdown = self.reader_delay if not self.timed else 0
        self.reader_due = self.reader_due_from_stop = None

    def iot(self, ref, device: int, op: int):
        """Execute an IOT addressed to this controller. Returns (skip, late)."""
        skip, late = False, None
        if device == READER:
            if op == 0:                                    # RPE
                self.interrupt_enable = 1
            elif op == 1:                                  # RSF
                skip = bool(self.reader_flag)
            elif op == 2:                                  # RRB: AC OR buffer, flag cleared at TP3
                ref.ac |= self.reader_buffer
                self.reader_flag = 0
            elif op == 4:                                  # RFC, at TP3
                self._request_character()
            elif op == 6:                                  # RRB RFC: the old character, at TP4
                ref.ac |= self.reader_buffer
                self._request_character()
        else:
            if op == 0:                                    # PCE
                self.interrupt_enable = 0
            elif op == 1:                                  # PSF
                skip = bool(self.punch_flag)
            elif op == 2:                                  # PCF
                self.punch_flag = 0
            elif op in (4, 6):                             # PPC, PLS: the buffer at TP3
                self.punch_buffer = ref.ac & 0o377
                if self.punch_countdown is None:           # §16.3: begin an operation
                    self.punch_countdown = self.punch_delay if not self.timed else 0
                if op == 6:
                    self.punch_flag = 0
        return skip, late
