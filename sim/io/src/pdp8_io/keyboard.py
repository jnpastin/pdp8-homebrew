"""A Teletype keyboard typed to a script: test equipment, not a device model.

MAINDEC-8E-D2AB PRG6 and PRG11 ask the operator to type (write-up §4.8, §4.11), and the operator
answers what the program has typed ("follow typed instructions", §4.8 H). The script is a list of
steps, each a prompt and the keys typed after it: a step's keys start only once its prompt has been
printed after the previous step's last key. Printed characters are compared in 7 bits, so a prompt
is plain text. Keys are sent as given (an ASR33 sends its characters with bit 8 set: "A" is 301;
inferred: the D2AB write-up does not say, but its code tests for RUBOUT as 377).

A key goes down the same line as the reader's characters, timed the same way (tape_reader.py): it
reaches the receive register `receive_bits` bit times after its start bit, the line is busy for the
whole frame, and its start clears reader run (`reception_started()`, KL8E §9.4). The next key waits
until the line is free and the program has read the last one (the keyboard flag is clear), as a
careful typist would: a key arriving while the flag is set would be lost (KL8E §9.3). Typing at the
first boundary at which a key may start is inferred; a real typist is slower.

The keyboard must follow its KL8E in the device list. It has no IOTs and no interrupt.
"""

from __future__ import annotations

from .bus import Response
from .kl8e import frame_bits


class Keyboard:
    def __init__(self, kl8e, script=(), receive_bits: float | None = None):
        if kl8e.baud is None:
            raise ValueError("a keyboard needs a KL8E with a baud rate")
        self.kl8e = kl8e
        self.script = tuple((prompt, bytes(keys)) for prompt, keys in script)
        self.receive_bits = kl8e.flag_bits if receive_bits is None else receive_bits
        self.step = 0                     # the next script step
        self.watch = 0                    # printed characters from here on are searched for its prompt
        self.searched = 0                 # printed characters already searched
        self.pending = b""                # keys of the current step not yet started
        self.line_free_at = 0             # simulated time the last frame ends
        self.in_flight = None             # (arrival time in ns, character)
        self.typed = 0                    # keys started

    def state(self) -> dict:
        return {"receive_bits": self.receive_bits, "step": self.step, "watch": self.watch, "searched": self.searched,
                "pending": self.pending, "line_free_at": self.line_free_at,
                "in_flight": self.in_flight, "typed": self.typed}

    def done(self) -> bool:
        """Every step's keys have been typed and have arrived."""
        return self.step == len(self.script) and not self.pending and self.in_flight is None

    def _prompted(self) -> bool:
        prompt = self.script[self.step][0]
        printed = self.kl8e.printed
        if not prompt:
            return True
        if len(printed) == self.searched:
            return False
        start = max(self.watch, self.searched - len(prompt) + 1)   # only what is new
        self.searched = len(printed)
        return prompt in "".join(chr(c & 0o177) for c in printed[start:])

    def at_boundary(self, now_ns: int = 0):
        kl = self.kl8e
        if self.in_flight is not None and self.in_flight[0] <= now_ns:
            kl.type_character(self.in_flight[1])
            self.in_flight = None
        if not self.pending and self.step < len(self.script) and self._prompted():
            self.pending = self.script[self.step][1]
            self.step += 1
        if (self.pending and self.in_flight is None and now_ns >= self.line_free_at
                and not kl.keyboard_flag):
            char, self.pending = self.pending[0], self.pending[1:]
            bit = 1_000_000_000 / kl.baud
            self.in_flight = (now_ns + round(self.receive_bits * bit), char)
            self.line_free_at = now_ns + round(frame_bits(kl.baud) * bit)
            self.typed += 1
            if not self.pending:
                self.watch = self.searched = len(kl.printed)   # the next prompt comes after this step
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
