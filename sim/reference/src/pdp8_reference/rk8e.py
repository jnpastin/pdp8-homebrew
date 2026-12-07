"""RK8E-compatible disk controller and RK05 drives, at the instruction level, for the reference
model.

Source: docs/07-io/10-controllers/03-rk8e-storage.md (RK8E) §5-§31. DCLR and DLDC commit at TP3,
so they apply at once and are visible to the interrupt-recognition decision at that instruction's
completion; DLCA and DLAG commit at TP4, after it, so they are `late` actions. DMA words are served
by the reference model, one per step (model.py).

Drive delays follow the same rules as the timing-state model (sim/io), which gives their sources: a
transfer offers its first word `access_delay` instruction boundaries after DLAG, and a seek or a
recalibration reaches its cylinder `seek_delay` boundaries after it starts.
"""

from __future__ import annotations

import zlib

DEVICE = 0o74
CYLINDERS, SURFACES, SECTORS, SECTOR_WORDS = 203, 2, 16, 256
RK05_WORDS = CYLINDERS * SURFACES * SECTORS * SECTOR_WORDS

DONE, NOT_READY_SRW, SEEK_FAIL, FILE_NOT_READY = 0o4000, 0o2000, 0o0400, 0o0200
BUSY_ERROR, WRITE_LOCKOUT, DRIVE_STATUS = 0o0100, 0o0020, 0o0002
ERRORS = 0o0177


class RK05:
    def __init__(self, image=None, write_protect: bool = False):
        self.image = image
        self.write_protect = bool(write_protect)
        self.cylinder = 0
        self.seek_to = None
        self.seek_countdown = None
        self.sectors_written = 0

    def state(self) -> tuple:
        return (self.image is not None, self.write_protect, self.cylinder, self.seek_to,
                self.seek_countdown, self.sectors_written)


class RK8E:
    def __init__(self, drives=(), dma_priority: int = 0, access_delay: int = 3, seek_delay: int = 3):
        drives = list(drives) + [None] * (4 - len(drives))
        self.drives = [d if d is not None else RK05() for d in drives]
        self.dma_priority = dma_priority
        self.access_delay = access_delay
        self.seek_delay = seek_delay
        self.written_digest = (0, 0)
        self.initialize()

    @classmethod
    def from_drives(cls, state: dict, drives) -> RK8E:
        """A copy of a timing-state RK8E: its registers from `state`, and drives built from its
        drives' packs (each copied) and heads."""
        device = cls(dma_priority=state["dma_priority"], access_delay=state["access_delay"],
                     seek_delay=state["seek_delay"])
        for mine, theirs in zip(device.drives, drives):
            mine.image = None if theirs.image is None else theirs.image[:]
            mine.write_protect, mine.cylinder = theirs.write_protect, theirs.cylinder
            mine.seek_to, mine.seek_countdown = theirs.seek_to, theirs.seek_countdown
            mine.sectors_written = theirs.sectors_written
        device.command, device.current_address = state["command"], state["current_address"]
        device.disk_address, device.status = state["disk_address"], state["status"]
        device.operation = None if state["operation_state"] is None else list(state["operation_state"])
        device.ack_pending = state["ack_pending"]
        device.seek_done_ready = state["seek_done_ready"]
        device.written_digest = state["written_digest"]
        return device

    def initialize(self):
        """RK8E §28."""
        self.command = self.current_address = self.disk_address = self.status = 0
        self.operation = None          # [kind, drive, block, words, moved, countdown, transferred]
        self.ack_pending = None
        self.seek_done_ready = False
        for d in self.drives:
            d.seek_to = d.seek_countdown = None

    @property
    def drive_state(self) -> tuple:
        return tuple(d.state() for d in self.drives)

    @property
    def operation_state(self):
        return None if self.operation is None else tuple(self.operation)

    def _drive(self) -> RK05:
        return self.drives[(self.command >> 1) & 3]

    def _status(self) -> int:
        d = self._drive()
        if d.image is None:
            return self.status | FILE_NOT_READY | NOT_READY_SRW
        return self.status | (NOT_READY_SRW if d.seek_to is not None else 0)

    def _flagged(self) -> bool:
        return bool(self.status & (DONE | ERRORS))

    def interrupt_request(self) -> bool:
        return bool(self.command & 0o400) and self._flagged()

    def selects(self, device: int) -> bool:
        return device == DEVICE

    # -- IOTs ------------------------------------------------------------------------------------

    def iot(self, ref, device: int, op: int):
        """Execute an IOT addressed to this controller. Returns (skip, late)."""
        ac = ref.ac
        skip, late = False, None
        if op == 1:                                        # DSKP
            skip = self._flagged()
        elif op == 2:                                      # DCLR, at TP3
            self._clear(ac & 3)
            ref.ac = 0
        elif op == 3:                                      # DLAG, at TP4
            late = lambda: self._load_and_go(ac)
            ref.ac = 0
        elif op == 4:                                      # DLCA, at TP4
            late = lambda: self._load_current_address(ac)
            ref.ac = 0
        elif op == 5:                                      # DRST
            ref.ac = self._status()
        elif op == 6:                                      # DLDC, at TP3
            if self.operation is not None:
                self.status |= BUSY_ERROR
            else:
                self.command, self.status = ac, 0
                self.seek_done_ready = False               # no drive selected while it loads
            ref.ac = 0
        elif op == 7:                                      # DMAN: clears AC (RK8E §23)
            ref.ac = 0
        self._edge()
        if late is not None:
            action = late
            late = lambda: (action(), self._edge())
        return skip, late

    def _edge(self):
        """RK8E §12: Done when idle, COMMAND[7], and the selected drive ready all become true."""
        d = self._drive()
        ready = (self.operation is None and bool(self.command & 0o200) and d.image is not None
                 and d.seek_to is None)
        if ready and not self.seek_done_ready:
            self.status |= DONE
        self.seek_done_ready = ready

    def _clear(self, function):
        self.status = 0                                    # every DCLR (§18.2)
        busy = self.operation is not None
        if function == 0 and busy:                         # DCLS
            self.status |= BUSY_ERROR
        elif function == 1:                                # DCLC
            self.operation = self.ack_pending = None
            self.command = self.current_address = 0
        elif function == 2:                                # DCLD
            d = self._drive()
            if busy:
                self.status |= BUSY_ERROR
            elif d.image is None:
                self.status |= DRIVE_STATUS
            else:
                d.seek_to, d.seek_countdown = 0, self.seek_delay
                self.ack_pending = (self.command >> 1) & 3

    def _load_current_address(self, ac):
        if self.operation is not None:
            self.status |= BUSY_ERROR
        else:
            self.current_address = ac

    def _load_and_go(self, ac):
        if self.operation is not None:
            self.status |= BUSY_ERROR
            return
        self.disk_address = ac
        function = self.command >> 9
        d = self._drive()
        if function > 5:                                   # unused: busy until Timeout Error
            self.operation = ["none", (self.command >> 1) & 3, 0, 0, 0, None, False]
            return
        if d.image is None:                                # §19: not ready
            self.status |= DRIVE_STATUS
            return
        if d.seek_to is not None:                          # §19: still seeking
            return
        cylinder = ((self.command & 1) << 7) | (ac >> 5)
        if cylinder >= CYLINDERS:                          # §6
            self.status |= DRIVE_STATUS | DONE
        elif function == 2:                                # Set Write Protect (§8.5)
            d.write_protect = True
            self.status |= DONE
        elif function == 3:                                # Seek Only (§15.1)
            d.seek_to, d.seek_countdown = cylinder, self.seek_delay
            self.status |= DONE
        elif function >= 4 and d.write_protect:            # Write Lockout
            self.status |= WRITE_LOCKOUT | DONE
        else:
            d.cylinder = cylinder
            block = ((cylinder * 2 + ((ac >> 4) & 1)) * 16) + (ac & 0o17)
            self.operation = ["write" if function >= 4 else "read", (self.command >> 1) & 3, block,
                              128 if self.command & 0o100 else 256, 0, self.access_delay, False]

    # -- boundaries and DMA ------------------------------------------------------------------

    def at_boundary(self, now_ns: int = 0):
        if self.ack_pending is not None:
            self.ack_pending = None
            self.status |= DONE
        op = self.operation
        if op is not None and op[0] == "none":
            if op[5] is None:
                op[5] = now_ns + 280_000_000
            elif now_ns >= op[5]:
                self.operation = None
                self.status |= 0o0040 | DONE
        elif op is not None and op[5]:
            op[5] -= 1
        for d in self.drives:
            if d.seek_countdown is not None:
                d.seek_countdown -= 1
                if d.seek_countdown <= 0:
                    d.cylinder, d.seek_to, d.seek_countdown = d.seek_to, None, None
        self._edge()

    def dma_request(self) -> bool:
        op = self.operation
        return (op is not None and op[0] != "none" and not op[5]
                and op[3] - op[4] - (1 if op[6] else 0) > 0)

    def dma_operation(self):
        kind, drive, block, words, moved = self.operation[:5]
        field = (self.command >> 3) & 7
        if kind == "write":
            return ("read", field, self.current_address)
        return ("write", field, self.current_address, self.drives[drive].image[block * 256 + moved] & 0o7777)

    def dma_transferred(self, value):
        op = self.operation
        if op[0] == "write":
            self._write_word(op[1], op[2] * 256 + op[4], value & 0o7777)
        op[6] = True

    def _write_word(self, drive: int, address: int, value: int):
        """Write a word to a pack. `written_digest` (count, CRC-32 of drive, address, and value)
        lets lock-step compare everything written without comparing the packs."""
        self.drives[drive].image[address] = value
        count, crc = self.written_digest
        data = ((drive << 24) | address).to_bytes(4, "little") + value.to_bytes(2, "little")
        self.written_digest = (count + 1, zlib.crc32(data, crc))

    def dma_advance(self):
        op = self.operation
        if op is None or not op[6]:
            return
        self.current_address = (self.current_address + 1) & 0o7777
        op[4] += 1
        op[6] = False
        if op[4] == op[3]:
            d = self.drives[op[1]]
            if op[0] == "write":
                for i in range(op[3], 256):                # §25: a half block's zeros
                    self._write_word(op[1], op[2] * 256 + i, 0)
                d.sectors_written += 1
            self.operation = None
            self.status |= DONE
        self._edge()
