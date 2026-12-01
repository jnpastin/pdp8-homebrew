"""A loop-back jumper on a KL8E's serial line: test equipment, not a device model.

MAINDEC-8E-D2AB PRG1 tests the KL8-E's EIA input and output logic with the transmit line jumpered
to the receive line (pins E to M and F to J of the 40-pin side connector; write-up §4.3, §7.3).
Every character the teleprinter side sends comes back to the keyboard side.

The jumper watches the KL8E it is wired to. At each instruction boundary it notices a character
that has started on the line (the KL8E's `line_free_at` moves on), and delivers it with
`type_character()` at the first boundary at or after `receive_bits` bit times from its start bit.
A character that arrives while the keyboard flag is still set is discarded, as KL8E §9.3 allows.
A character on the line still arrives after /INITIALIZE: the jumper is a wire.

`receive_bits` defaults to the KL8E's `flag_bits`: the character reaches the receive register at
the boundary where the teleprinter flag sets. D2AB requires no later: PRG1 routine 12 (from 3443)
sends a character, waits on TSF, and reads it with KRB without a KSF. The write-up's own limit
is later, one frame from the start bit (PRG1 routine 6, §8.2: 100 ms at 110 baud, 8.33 ms at
1200). The KL8-E's receive timing is not documented in the write-up; this point is inferred.

The jumper must follow its KL8E in the device list, so it sees the character the KL8E started at
the same boundary. It has no IOTs and no interrupt. Delivery happens at instruction boundaries
only, so the reference model's KL8E receives each character at the same instruction.
"""

from __future__ import annotations

from .bus import Response
from .kl8e import frame_bits


class LoopbackJumper:
    def __init__(self, kl8e, receive_bits: float | None = None):
        if kl8e.baud is None:
            raise ValueError("a loop-back jumper needs a KL8E with a baud rate")
        self.kl8e = kl8e
        self.receive_bits = kl8e.flag_bits if receive_bits is None else receive_bits
        self.seen_line_free_at = kl8e.line_free_at   # the last character start noticed
        self.in_flight: list = []                    # (arrival time in ns, character)
        self.looped: list[int] = []                  # characters delivered to the receiver

    def state(self) -> dict:
        return {"receive_bits": self.receive_bits, "seen_line_free_at": self.seen_line_free_at,
                "in_flight": list(self.in_flight), "looped": list(self.looped)}

    def at_boundary(self, now_ns: int = 0):
        kl = self.kl8e
        if kl.line_free_at != self.seen_line_free_at:           # a character started on the line
            self.seen_line_free_at = kl.line_free_at
            bit = 1_000_000_000 / kl.baud
            start = kl.line_free_at - round(frame_bits(kl.baud) * bit)
            self.in_flight.append((start + round(self.receive_bits * bit), kl.transmit_buffer))
        while self.in_flight and self.in_flight[0][0] <= now_ns:
            _, char = self.in_flight.pop(0)
            self.looped.append(char)
            kl.type_character(char)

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
