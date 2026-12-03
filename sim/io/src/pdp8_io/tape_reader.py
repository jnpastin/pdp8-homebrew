"""A Teletype paper-tape reader on a KL8E's reader-run output: test equipment, not a device model.

The ASR33's low-speed reader sends tape characters down the same line as the keyboard, and the
KL8-E advances it one character at a time through reader run (KL8E §9.4). MAINDEC-8E-D2AB PRG2,
PRG3, and PRG10 read the binary count pattern test tape with it (write-up §4.4, §4.5, §4.10).

At each instruction boundary, while the KL8E's `reader_run` is set and the line is free, the
reader starts the next tape character and calls `reception_started()`, which clears reader run.
The character reaches the receive register `receive_bits` bit times after its start bit, at the
first boundary at or after that time, through `type_character()`; it is discarded if the keyboard
flag is still set (KL8E §9.3). The line is busy for the whole frame (11 bits at 110 baud), so the
reader runs at most at the line's character rate: 10 characters per second at 110 baud.

The start at the first boundary after reader run sets is inferred: the Teletype's delay from the
relay release to the start bit is not documented. D2AB accepts it: PRG2 routine 5 requires the
flag within 103 ms of KCC at 110 baud (§6.1, halt 3706). `receive_bits` defaults to the KL8E's
`flag_bits`, the receive point the loop-back jumper uses (loopback.py).

The tape is a loop when `loop` is set (§7.2: "a tape loop should be made, making sure that the
pattern is matched at the splice point"); otherwise the reader stops at its end. The reader must
follow its KL8E in the device list. It has no IOTs and no interrupt.
"""

from __future__ import annotations

from .bus import Response
from .kl8e import frame_bits

# The binary count pattern test tape (D2AB §7.2, MAINDEC-00-D2G3-PT, not in the archive): as D2AB
# PRG12 punches it, the characters 000 to 377 in order, repeating, with no leader. One cycle of
# 256 characters, spliced into a loop, matches at the splice point.
BINARY_COUNT_PATTERN = bytes(range(256))


class PaperTapeReader:
    def __init__(self, kl8e, tape: bytes = BINARY_COUNT_PATTERN, loop: bool = True,
                 receive_bits: float | None = None):
        if kl8e.baud is None:
            raise ValueError("a paper-tape reader needs a KL8E with a baud rate")
        if not tape:
            raise ValueError("an empty tape")
        self.kl8e = kl8e
        self.tape = bytes(tape)
        self.loop = loop
        self.receive_bits = kl8e.flag_bits if receive_bits is None else receive_bits
        self.position = 0                 # the next tape character
        self.line_free_at = 0             # simulated time the last frame ends
        self.in_flight = None             # (arrival time in ns, character)
        self.sent = 0                     # characters started

    def state(self) -> dict:
        return {"receive_bits": self.receive_bits, "position": self.position,
                "line_free_at": self.line_free_at, "in_flight": self.in_flight, "sent": self.sent}

    def at_end(self) -> bool:
        return not self.loop and self.position >= len(self.tape)

    def at_boundary(self, now_ns: int = 0):
        kl = self.kl8e
        if self.in_flight is not None and self.in_flight[0] <= now_ns:
            kl.type_character(self.in_flight[1])
            self.in_flight = None
        if kl.reader_run and self.in_flight is None and now_ns >= self.line_free_at and not self.at_end():
            char = self.tape[self.position]
            self.position += 1
            if self.loop and self.position == len(self.tape):
                self.position = 0
            bit = 1_000_000_000 / kl.baud
            self.in_flight = (now_ns + round(self.receive_bits * bit), char)
            self.line_free_at = now_ns + round(frame_bits(kl.baud) * bit)
            self.sent += 1
            kl.reception_started()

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


class PunchedTapeLoop(PaperTapeReader):
    """The ASR33's punched tape fed back into its own reader: test equipment, not a device model.

    MAINDEC-8E-D2AB PRG5 and PRG7 punch a data block and read it back with the tape running from the
    punch into the reader, after a section of blank leader "about 6 inches long", "leaving very
    little slack between punch and reader" (write-up §4.7, §4.9). The punch punches every character
    the teleprinter prints, and the reader reads the tape in order: first `leader` blank characters
    (60, six inches at ten characters an inch), then what has been punched. It cannot read a
    character not yet punched. The reader otherwise works as PaperTapeReader. The leader's length
    and "the punch punches all that prints" are inferred; with much more leader (200 characters)
    PRG5 does not find its sync character in time and halts at 1247.
    """

    def __init__(self, kl8e, leader: int = 60, receive_bits: float | None = None):
        super().__init__(kl8e, bytes(1), loop=False, receive_bits=receive_bits)
        self.tape = bytearray(leader)
        self.punched = 0                  # printed characters punched onto the tape

    def state(self) -> dict:
        return {**super().state(), "tape": self.tape, "punched": self.punched}

    def at_boundary(self, now_ns: int = 0):
        printed = self.kl8e.printed
        if len(printed) > self.punched:
            self.tape += bytes(printed[self.punched:])
            self.punched = len(printed)
        super().at_boundary(now_ns)
