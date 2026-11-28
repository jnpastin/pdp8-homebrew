"""The control design the simulator runs: where its images are, and its time base.

- `ts_ns`: the simulated duration of each timing state, per timing context, in ns: each major
  state, and `DEFER_AUTOINDEX`, a DEFER with AUTO_INDEX_REQUIRED = 1, which the timing ROM gives
  the slow lengths (docs/09-timing/02-timing-architecture.md §5.1; 01-terminology.md §3.5).
  `elapsed_ns` advances by the duration of each TS at its TP. The timing ROM image, when present,
  supplies the same table (images.py).
- `is_last_state`: which major state is an instruction's last, so that its TP4 is the instruction
  boundary (Sequencing and Internal Direct Control §3.1.1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

MAJOR_STATES = ("FETCH", "DEFER", "EXECUTE", "INTERRUPT", "DMA")
DEFER_AUTOINDEX = "DEFER_AUTOINDEX"     # timing context: a DEFER with AUTO_INDEX_REQUIRED = 1
TIMING_CONTEXTS = MAJOR_STATES + (DEFER_AUTOINDEX,)

# Timing Architecture §5.1, TIMING_MODE 0 (optimized), TSTEP = 50 ns: fast 5/8/6/5 TSTEPs
# (1.2 us) for FETCH and non-autoindex DEFER; slow 6/8/7/7 (1.4 us) for every other state.
FAST = (250, 400, 300, 250)
SLOW = (300, 400, 350, 350)
MODE_0 = {"FETCH": FAST, "DEFER": FAST, DEFER_AUTOINDEX: SLOW, "EXECUTE": SLOW,
          "INTERRUPT": SLOW, "DMA": SLOW}


@dataclass(frozen=True)
class Design:
    build: Path                       # the ROM-generation build directory
    schema: Path                      # the maintained control-word schema
    ts_ns: dict = field(default_factory=lambda: dict(MODE_0))

    @property
    def image_dir(self) -> Path:
        return self.build / "control-store-packer" / "images"

    @property
    def timing_image(self) -> Path:
        """The timing ROM image (Timing Terminology §3.5)."""
        return self.build / "timing-rom-generator" / "images" / "timing.hex"

    @property
    def packing(self) -> Path:
        return self.build / "control-store-packer" / "control-store-packing.json"

    def state_ns(self) -> dict:
        """The duration of each major state: the sum of its timing states."""
        return {ms: sum(t) for ms, t in self.ts_ns.items()}


DESIGN = Design(REPO_ROOT / "build" / "simulation_outputs" / "rom-generation",
                REPO_ROOT / "rom" / "microcode" / "control-word-schema.json")


def is_last_state(ms: str, ir) -> bool:
    """Whether major state `ms` (a name), running instruction `ir`, is that instruction's last,
    so that its TP4 is an instruction boundary: interrupt recognition, DMA entry and the DMA
    arbiter's re-enable, halts, and controllers' `at_boundary`. This is INSTR_END
    (docs/04-control/20-control-output-definitions/02-architectural-control-signals.md §4.10):
    EXECUTE, or FETCH when IR_NO_EXECUTE and not IR_INDIRECT (a direct JMP or an OPR), or DEFER
    when IR_NO_EXECUTE (a JMP I)."""
    if ms == "EXECUTE":
        return True
    if ms not in ("FETCH", "DEFER"):
        return False
    no_execute, indirect = _completion_decodes(ir)
    if no_execute is None:
        return False
    return bool(no_execute) and (ms == "DEFER" or not indirect)


def _completion_decodes(ir):
    """(IR_NO_EXECUTE, IR_INDIRECT) of `ir`, from the simulator's IR decodes."""
    from .inputs import ir_decodes        # inputs does not import design
    d = ir_decodes(ir)
    return d["IR_NO_EXECUTE"], d["IR_INDIRECT"]


def major_states(ir: int) -> tuple:
    """The major states instruction `ir` runs, in order: the instruction-level cycle count the
    reference model charges."""
    indirect = ir >> 9 <= 0o5 and (ir >> 8) & 1        # an indirect MRI, JMP and JMS included
    no_execute, _ = _completion_decodes(ir)
    if no_execute:                                      # JMP and OPR: complete in FETCH or DEFER
        return ("FETCH", "DEFER") if indirect else ("FETCH",)
    return ("FETCH", "DEFER", "EXECUTE") if indirect else ("FETCH", "EXECUTE")


def ts_table_from_states(state_ns: dict) -> dict:
    """A per-TS table from per-major-state durations (each state's time charged at its TP4),
    for callers that give only a duration per major state."""
    return {ms: (0, 0, 0, ns) for ms, ns in state_ns.items()}
