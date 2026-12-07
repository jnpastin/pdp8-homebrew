"""RK8E-compatible disk controller and RK05 drives at the timing-state level.

Source: docs/07-io/10-controllers/03-rk8e-storage.md (RK8E): device address 74; each IOT's request
and commit points are those of RK8E §16-§23; DMA follows RK8E §26 and the DMA controller interface
of pdp8_io.dma.

How long a drive takes is outside the controller contract (RK8E §2). This model is untimed: a data
transfer offers its first word `access_delay` instruction boundaries after DLAG, a seek or a
recalibration reaches its cylinder `seek_delay` boundaries after it starts, and DMA words are
offered as fast as the arbiter takes them, so Data Request Late, CRC Error, and Cylinder Address
Error never occur (RK8E §13). DLAG with an unused function keeps the controller busy until Timeout
Error, 280 ms of simulated time (`now_ns`) later (RK8E §8.5).

A drive holds an RK05 pack image in SIMH's format: 12-bit words in cylinder, surface, sector order,
256 words a sector (`RK05_WORDS` in all; `read_rk05_image`, `write_rk05_image`). A drive with no
image is not ready (RK8E §5). `write_protect` is the drive's WT PROT state: set by the Set Write
Protect function or when the image is attached, and kept through DCLC and /INITIALIZE (RK8E §8.5).

`at_boundary()` is called after each TP4 that completes an instruction and after INTERRUPT TP4, so
the instruction-level reference model sees each delay end at the same instruction.
"""

from __future__ import annotations

import sys
import zlib
from array import array
from pathlib import Path

from .bus import BusView, Response

DEVICE = 0o74

CYLINDERS, SURFACES, SECTORS, SECTOR_WORDS = 203, 2, 16, 256
RK05_WORDS = CYLINDERS * SURFACES * SECTORS * SECTOR_WORDS

# Status Register bits (RK8E §11.1)
CYLINDER_ADDRESS_ERROR = 0o0001
DRIVE_STATUS_ERROR = 0o0002
DATA_REQUEST_LATE = 0o0004
CRC_ERROR = 0o0010
WRITE_LOCKOUT_ERROR = 0o0020
TIMEOUT_ERROR = 0o0040
CONTROL_BUSY_ERROR = 0o0100
FILE_NOT_READY = 0o0200
SEEK_FAIL = 0o0400
NOT_READY_SRW = 0o2000
CONTROL_DONE = 0o4000
ERRORS = 0o0177                  # RK8E §11.2: Error is STATUS[6:0]
TIMEOUT_NS = 280_000_000         # Timeout Error after 280 ms busy (vol. 3 §11.15.4.6)

# Command Register functions (RK8E §8.5)
READ_DATA, READ_ALL, SET_WRITE_PROTECT, SEEK_ONLY, WRITE_DATA, WRITE_ALL = range(6)


def blank_rk05_image() -> array:
    return array("H", bytes(2 * RK05_WORDS))


def read_rk05_image(path) -> array:
    """A pack image in SIMH's RK05 format: little-endian 16-bit words, one per 12-bit word. A short
    file is padded with zeros, as SIMH reads it; a longer one is refused."""
    data = Path(path).read_bytes()
    if len(data) > 2 * RK05_WORDS or len(data) % 2:
        raise ValueError(f"{path}: {len(data)} bytes is not an RK05 image ({2 * RK05_WORDS} bytes)")
    image = array("H")
    image.frombytes(data)
    if sys.byteorder != "little":
        image.byteswap()
    image.extend([0] * (RK05_WORDS - len(image)))
    return image


def write_rk05_image(image, path):
    out = array("H", image)
    if sys.byteorder != "little":
        out.byteswap()
    Path(path).write_bytes(out.tobytes())


class RK05:
    """One drive: its pack, its WT PROT state, and its heads."""

    def __init__(self, image=None, write_protect: bool = False):
        if image is not None and len(image) != RK05_WORDS:
            raise ValueError(f"an RK05 image holds {RK05_WORDS} words, not {len(image)}")
        self.image = image
        self.write_protect = bool(write_protect)
        self.cylinder = 0
        self.seek_to = None            # the cylinder a seek or recalibration is moving to
        self.seek_countdown = None     # boundaries until it gets there
        self.sectors_written = 0

    @property
    def ready(self) -> bool:
        return self.image is not None

    def state(self) -> tuple:
        return (self.ready, self.write_protect, self.cylinder, self.seek_to, self.seek_countdown,
                self.sectors_written)


class RK8E:
    def __init__(self, drives=(), dma_priority: int = 0, access_delay: int = 3, seek_delay: int = 3):
        """drives: up to four RK05 (or None for no drive), drive 0 first."""
        drives = list(drives) + [None] * (4 - len(drives))
        if len(drives) != 4:
            raise ValueError("an RK8E has four drives")
        self.drives = [d if d is not None else RK05() for d in drives]
        self.dma_priority = dma_priority
        self.access_delay = access_delay
        self.seek_delay = seek_delay
        self.written_digest = (0, 0)
        self.initialize()

    # -- state ---------------------------------------------------------------------------------

    def initialize(self):
        """RK8E §28: registers, status, and the active operation cleared; the drives' seeks are
        cancelled; their packs and write protection are kept."""
        self.command = 0
        self.current_address = 0
        self.disk_address = 0
        self.status = 0                # the latched bits: STATUS[6:0] and Control Done
        self.operation = None          # a data transfer: [function, drive, block, words, done, countdown, moved]
        self.ack_pending = None        # a recalibration's drive, acknowledging after its DCLR
        self.seek_done_ready = False   # idle, COMMAND[7], and the selected drive ready (RK8E §12)
        for d in self.drives:
            d.seek_to = d.seek_countdown = None
        self._transfer = None          # "read" or "write" accepted for the TS after TP2/TP3
        self._asserted = Response()

    @property
    def drive_state(self) -> tuple:
        return tuple(d.state() for d in self.drives)

    @property
    def operation_state(self):
        return None if self.operation is None else tuple(self.operation)

    def state(self) -> dict:
        return {k: getattr(self, k) for k in (
            "command", "current_address", "disk_address", "status", "operation_state", "ack_pending",
            "drive_state", "seek_done_ready", "written_digest", "access_delay", "seek_delay", "dma_priority")}

    def selected_drive(self) -> RK05:
        return self.drives[(self.command >> 1) & 0o3]

    def status_register(self) -> int:
        """RK8E §11.1: the latched bits and the selected drive's own."""
        d = self.selected_drive()
        live = 0
        if not d.ready:
            live |= FILE_NOT_READY | NOT_READY_SRW
        elif d.seek_to is not None:
            live |= NOT_READY_SRW
        return self.status | live

    def done_or_error(self) -> bool:
        return bool(self.status & (CONTROL_DONE | ERRORS))

    def interrupt_request(self) -> bool:
        """RK8E §11.5: COMMAND[8] AND (Control Done OR Error)."""
        return bool(self.command & 0o400) and self.done_or_error()

    @property
    def busy(self) -> bool:
        return self.operation is not None

    # -- operations ----------------------------------------------------------------------------

    def _cylinder(self) -> int:
        return ((self.command & 1) << 7) | (self.disk_address >> 5)

    def _go(self):
        """RK8E §19: start the operation the Command Register selects, after DLAG at TP4."""
        function = (self.command >> 9) & 0o7
        if function > WRITE_ALL:                             # unused: busy until Timeout Error
            self.operation = ["none", (self.command >> 1) & 0o3, 0, 0, 0, None, False]
            return
        d = self.selected_drive()
        if not d.ready:                                      # RK8E §19: not ready, no Done
            self.status |= DRIVE_STATUS_ERROR
            return
        if d.seek_to is not None:                            # RK8E §19: still seeking, nothing
            return
        cylinder = self._cylinder()
        if cylinder >= CYLINDERS:                            # RK8E §6
            self.status |= DRIVE_STATUS_ERROR | CONTROL_DONE
            return
        if function == SET_WRITE_PROTECT:                    # RK8E §8.5
            d.write_protect = True
            self.status |= CONTROL_DONE
            return
        if function == SEEK_ONLY:                            # RK8E §15.1: acknowledged at once
            d.seek_to, d.seek_countdown = cylinder, self.seek_delay
            self.status |= CONTROL_DONE
            return
        writing = function in (WRITE_DATA, WRITE_ALL)
        if writing and d.write_protect:                      # RK8E §11.1, row 4
            self.status |= WRITE_LOCKOUT_ERROR | CONTROL_DONE
            return
        block = (cylinder * SURFACES + ((self.disk_address >> 4) & 1)) * SECTORS + (self.disk_address & 0o17)
        words = 128 if self.command & 0o100 else 256         # RK8E §8.4
        d.cylinder = cylinder
        self.operation = ["write" if writing else "read", (self.command >> 1) & 0o3, block, words, 0,
                          self.access_delay, False]

    def _finish(self):
        """RK8E §12: the transfer's last word; the controller returns to idle and Done sets. A
        half-block write fills the rest of the sector with zeros (RK8E §25)."""
        kind, drive, block, words = self.operation[:4]
        d = self.drives[drive]
        if kind == "write":
            base = block * SECTOR_WORDS
            for i in range(words, SECTOR_WORDS):
                self._write_word(drive, base + i, 0)
            d.sectors_written += 1
        self.operation = None
        self.status |= CONTROL_DONE

    def at_boundary(self, now_ns: int = 0):
        if self.ack_pending is not None:                     # RK8E §18.2.3: after the DCLR
            self.ack_pending = None
            self.status |= CONTROL_DONE
        op = self.operation
        if op is not None and op[0] == "none":               # vol. 3 §11.15.4.6: 280 ms busy
            if op[5] is None:
                op[5] = now_ns + TIMEOUT_NS
            elif now_ns >= op[5]:
                self.operation = None
                self.status |= TIMEOUT_ERROR | CONTROL_DONE
        elif op is not None and op[5]:
            op[5] -= 1
        for d in self.drives:
            if d.seek_countdown is not None:
                d.seek_countdown -= 1
                if d.seek_countdown <= 0:                    # RK8E §15.1: at the cylinder
                    d.cylinder, d.seek_to, d.seek_countdown = d.seek_to, None, None
        self._seek_done_edge()

    def _seek_done_edge(self):
        """RK8E §12: Control Done sets when the controller is idle, COMMAND[7] is set, and the
        selected drive is ready to seek, read, or write, at the moment all three become true."""
        d = self.selected_drive()
        ready = not self.busy and bool(self.command & 0o200) and d.ready and d.seek_to is None
        if ready and not self.seek_done_ready:
            self.status |= CONTROL_DONE
        self.seek_done_ready = ready

    # -- DMA (RK8E §26) ------------------------------------------------------------------------

    def dma_request(self) -> bool:
        op = self.operation
        if op is None or op[0] == "none" or op[5]:
            return False
        return op[3] - op[4] - (1 if op[6] else 0) > 0

    def dma_operation(self):
        kind, drive, block, words, done = self.operation[:5]
        field = (self.command >> 3) & 0o7
        if kind == "write":                                  # memory to disk: a memory read
            return ("read", field, self.current_address)
        return ("write", field, self.current_address,
                self.drives[drive].image[block * SECTOR_WORDS + done] & 0o7777)

    def dma_transferred(self, value):
        op = self.operation
        if op[0] == "write":
            self._write_word(op[1], op[2] * SECTOR_WORDS + op[4], value & 0o7777)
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
        self.current_address = (self.current_address + 1) & 0o7777   # RK8E §26.6
        op[4] += 1
        op[6] = False
        if op[4] == op[3]:
            self._finish()
        self._seek_done_edge()

    # -- interface -------------------------------------------------------------------------------

    def selects(self, device: int) -> bool:
        return device == DEVICE

    def _selected(self, bus: BusView):
        if bus.console or not bus.iot_active or bus.ioa != DEVICE:
            return None
        return bus.iop

    def present(self, bus: BusView) -> Response:
        """The response inputs for this TS, from registered state."""
        r = Response(int_req=self.interrupt_request())
        op = self._selected(bus)
        if op is not None:
            ts = bus.ts
            if op == 1 and ts == 4:                          # DSKP
                r.io_skip_req = int(self.done_or_error())
            elif op in (2, 6) and ts == 2:                   # DCLR, DLDC: write in TS3
                r.io_write_req = 1
            elif op in (2, 6, 7) and ts == 3:                # ... and DMAN: AC clears at TP3
                r.io_clear_ac_req = 1
            elif op in (3, 4) and ts == 3:                   # DLAG, DLCA: write in TS4
                r.io_write_req = 1
            elif op in (3, 4) and ts == 4:
                r.io_clear_ac_req = 1
            elif op == 5 and ts == 3:                        # DRST: AC clears, read in TS4
                r.io_clear_ac_req = 1
                r.io_read_req = 1
            if self._transfer == ("read", ts):
                r.db = self.status_register()
        self._asserted = r
        return r

    def commit(self, bus: BusView, tp, db_write, initialize: bool):
        """Commit at TP1-TP4 (`tp` = 1..4) or the console TP (`tp` = "C")."""
        if initialize:                                       # RK8E §28: overrides everything else
            self.initialize()
            return
        op = self._selected(bus)
        if op is None:
            self._transfer = None
            return
        asserted = self._asserted
        done = self._transfer[0] if self._transfer is not None and self._transfer[1] == tp else None
        if done == "write":
            self._write(op, db_write)
            self._seek_done_edge()
        # A request accepted at TP2 or TP3 transfers in the following TS (MST §5.2).
        if tp in (2, 3) and (asserted.io_read_req or asserted.io_write_req):
            self._transfer = ("read" if asserted.io_read_req else "write", tp + 1)
        elif done is not None or tp == 4:
            self._transfer = None

    def _write(self, op, db_write):
        """The IOT's register write, at its commit TP."""
        if op == 2:                                      # DCLR, at TP3
            self._dclr(db_write)
        elif op == 6:                                    # DLDC, at TP3
            if self.busy:
                self.status |= CONTROL_BUSY_ERROR
            else:
                self.command = db_write
                self.status = 0
                self.seek_done_ready = False             # no drive selected while it loads
        elif op == 4:                                    # DLCA, at TP4
            if self.busy:
                self.status |= CONTROL_BUSY_ERROR
            else:
                self.current_address = db_write
        elif op == 3:                                    # DLAG, at TP4
            if self.busy:
                self.status |= CONTROL_BUSY_ERROR
            else:
                self.disk_address = db_write
                self._go()

    def _dclr(self, db):
        """RK8E §18.2: the Status Register clears, then the AC-selected function acts."""
        function = db & 0o3
        self.status = 0
        if function == 0:                                    # DCLS (§18.2.1)
            if self.busy:
                self.status |= CONTROL_BUSY_ERROR
        elif function == 1:                                  # DCLC (§18.2.2)
            self.operation = None
            self.ack_pending = None
            self.command = 0
            self.current_address = 0
        elif function == 2:                                  # DCLD (§18.2.3)
            d = self.selected_drive()
            if self.busy:
                self.status |= CONTROL_BUSY_ERROR
            elif not d.ready:
                self.status |= DRIVE_STATUS_ERROR
            else:
                d.seek_to, d.seek_countdown = 0, self.seek_delay
                self.ack_pending = (self.command >> 1) & 0o3
