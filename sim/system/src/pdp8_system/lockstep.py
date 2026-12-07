"""Lock-step comparison of the control-store simulator with the instruction-level reference model.

The two run side by side. After every instruction, every interrupt entry, and every DMA major
state, they must agree on AC, L, MQ, PC, IF, DF, IE, the memory words written, whether the processor halted, and
whether an interrupt was recognized at that boundary. The first difference raises `Divergence`,
naming the instruction and, for each differing register, the major state and TS at which the
simulator committed it.

Attached controllers are compared too: each simulator controller has an instruction-level
counterpart in the reference model, and their programmer-visible state must agree at every
boundary. With a DMA arbiter, its selected priority and burst count must agree as well.

A boundary in the simulator is the TP4 of an EXECUTE, INTERRUPT, or DMA major state. Single Step
and Single Instruction are outside the comparison.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from pdp8_cpu import encodings as E
from pdp8_reference import KL8E as ReferenceKL8E
from pdp8_reference import PC8E as ReferencePC8E
from pdp8_reference import RK8E as ReferenceRK8E
from pdp8_reference import Reference, ReferenceError, disassemble

from .machine import Machine

__all__ = ["Divergence", "Lockstep", "Reference", "ReferenceError", "disassemble", "reference_from"]

COMPARED = ("AC", "L", "MQ", "PC", "IF", "DF", "IE")


class Divergence(Exception):
    pass


@dataclass
class Boundary:
    kind: str                       # "instruction", "interrupt", or "dma"
    records: list = field(default_factory=list)
    writes: list = field(default_factory=list)
    halted: bool = False
    interrupt_next: bool = False


def reference_from(machine: Machine, timing: dict | None = None) -> Reference:
    """A reference model holding the machine's current programmer-visible state and memory.

    The reference model times each major state from Timing Architecture §5.1 itself, so the
    elapsed-time comparison checks the simulator's timing ROM against the document. `timing`
    gives it another table, for a run that deliberately uses one."""
    st = machine.state
    ref = Reference()
    ref.ac, ref.l, ref.mq, ref.pc = st["AC"], st["L"], st["MQ"], st["PC"]
    ref.if_, ref.df, ref.ie = st["IF"], st["DF"], st["IE"]
    ref.ib = st["IB"]
    ref.staged_if = st["DIF"] if st["CIFP"] == 1 else None
    ref.sr = machine.panel.sr
    ref.memory = [list(words) for words in machine.memory.words]
    ref.interrupt_pending = st["MS"] == E.INTERRUPT
    if timing is not None:
        ref.timing = dict(timing)
    ref.elapsed_ns = machine.cpu.elapsed_ns
    by_identity = {}
    ref.devices = []
    for device in machine.devices:
        by_identity[id(device)] = _reference_device(device, by_identity)
        ref.devices.append(by_identity[id(device)])
    arbiter = machine.dma
    if arbiter is not None:
        ref.dma_controllers = [by_identity[id(c)] for c in arbiter.controllers]
        ref.burst_limits = dict(arbiter.burst_limits)
        ref.default_burst_limit = arbiter.default_burst_limit
        selected = arbiter.selected()
        ref.dma_selected = None if selected is None else by_identity[id(selected)]
        ref.dma_count = arbiter.burst_count
        ref.dma_pending = st["MS"] == E.DMA
    return ref


def _reference_device(device, by_identity):
    """The reference model's counterpart; `by_identity` maps the devices listed before it."""
    if type(device).__name__ == "KL8E":
        return ReferenceKL8E.from_state(device.state())
    if type(device).__name__ == "PC8E":
        return ReferencePC8E.from_state(device.state(), device.punched)
    if type(device).__name__ == "RK8E":              # its own copy of every pack
        return ReferenceRK8E.from_drives(device.state(), device.drives)
    if type(device).__name__ == "DmaTestMaster":       # test equipment: the same model in both
        return copy.deepcopy(device)
    if type(device).__name__ in ("Keyboard", "LoopbackJumper", "PaperTapeReader",  # test equipment,
                                 "PunchedTapeLoop"):
        if id(device.kl8e) not in by_identity:        # wired to the reference KL8E
            raise Divergence(f"a {type(device).__name__} must follow its KL8E in the device list")
        return copy.deepcopy(device, {id(device.kl8e): by_identity[id(device.kl8e)]})
    if type(device).__name__ == "PC8EPunchLoop":           # test equipment, wired to the reference PC8E
        if id(device.pc8e) not in by_identity:
            raise Divergence("a PC8EPunchLoop must follow its PC8E in the device list")
        return copy.deepcopy(device, {id(device.pc8e): by_identity[id(device.pc8e)]})
    raise Divergence(f"no reference model for controller {type(device).__name__}")


class Lockstep:
    def __init__(self, machine: Machine, reference: Reference | None = None, int_req=None):
        """int_req: optional callable(step_number) -> bool giving the interrupt request for each step."""
        self.m = machine
        self.ref = reference or reference_from(machine)
        self.int_req = int_req or (lambda n: False)
        self.steps = 0
        self._records: list = []
        machine.cpu.trace = self._records.append

    def _sim_boundary(self, max_ts: int) -> Boundary:
        self._records.clear()
        cpu = self.m.cpu
        for _ in range(max_ts):
            record = cpu.step_ts()
            if record is None:
                raise Divergence("the simulator is halted mid-instruction")
            kind = cpu.boundary_kind(record)
            if kind is not None:
                b = Boundary(kind, list(self._records))
                b.writes = [r.mem_write for r in b.records if r.mem_write]
                b.halted = self.m.state["RUN"] == 0
                b.interrupt_next = self.m.state["MS"] == E.INTERRUPT
                return b
        raise Divergence(f"no instruction boundary within {max_ts} timing states")

    def step(self, max_ts: int = 64):
        """Run one instruction (or interrupt entry) on both models and compare them."""
        request = bool(self.int_req(self.steps))
        self.m.cpu.ext.int_req_n = 0 if request else 1
        self.ref.int_req = request
        self.ref.sr = self.m.panel.sr
        expected = self.ref.step()
        got = self._sim_boundary(max_ts)
        self.steps += 1
        self._compare(expected, got)
        return expected, got

    def run(self, max_steps: int, stop_at_halt: bool = True) -> int:
        for _ in range(max_steps):
            expected, _ = self.step()
            if expected.halted and stop_at_halt:
                break
            if expected.halted:
                self.m.cont()
        return self.steps

    # -- comparison --------------------------------------------------------------------------

    def _compare(self, expected, got: Boundary):
        st, ref = self.m.state, self.ref
        problems = []
        if expected.kind != got.kind:
            problems.append(f"step kind: simulator {got.kind}, reference {expected.kind}")
        for name in COMPARED:
            mine = st[name]
            theirs = getattr(ref, "if_" if name == "IF" else name.lower())
            if mine != theirs:
                problems.append(f"{name}: simulator {_o(mine)}, reference {_o(theirs)}"
                                f" ({self._last_commit(got, name)})")
        if self.m.cpu.elapsed_ns != ref.elapsed_ns:
            problems.append(f"elapsed time: simulator {self.m.cpu.elapsed_ns} ns, reference {ref.elapsed_ns} ns")
        if got.writes != expected.writes:
            problems.append(f"memory writes: simulator {_writes(got.writes)}, reference {_writes(expected.writes)}")
        for sim_dev, ref_dev in zip(self.m.devices, ref.devices):
            mine, theirs = sim_dev.state(), {k: getattr(ref_dev, k) for k in sim_dev.state()}
            if mine != theirs:
                diff = {k: (mine[k], theirs[k]) for k in mine if mine[k] != theirs[k]}
                problems.append(f"{type(sim_dev).__name__}: simulator/reference {diff}")
        arbiter = self.m.dma
        if arbiter is not None:
            theirs = (15 if ref.dma_selected is None else ref.dma_selected.dma_priority, ref.dma_count)
            mine = (arbiter.grant_id, arbiter.burst_count)
            if mine != theirs:
                problems.append(f"DMA selection and burst count: simulator {mine}, reference {theirs}")
        if got.halted != expected.halted:
            problems.append(f"halted: simulator {got.halted}, reference {expected.halted}")
        if got.interrupt_next != expected.interrupt_next:
            problems.append(f"interrupt recognized: simulator {got.interrupt_next}, reference {expected.interrupt_next}")
        if problems:
            what = ("interrupt entry" if expected.kind == "interrupt" else
                    "DMA cycle" if expected.kind == "dma" else
                    f"{expected.field:o}:{expected.pc:04o} {expected.ir:04o} {disassemble(expected.ir)}")
            raise Divergence(f"step {self.steps}, {what}: " + "; ".join(problems))

    @staticmethod
    def _last_commit(got: Boundary, name):
        for r in reversed(got.records):
            if name in r.loads:
                return f"last committed at {E.MS_NAMES.get(r.ms, r.ms)} TP{r.ts}"
        return "not loaded during this step"


def _o(v):
    return "UNDEFINED" if v is None else f"{v:o}"


def _writes(ws):
    return "[" + ", ".join(f"{f:o}:{a:04o}=" + ("UNDEFINED" if v is None else f"{v:04o}") for f, a, v in ws) + "]"
