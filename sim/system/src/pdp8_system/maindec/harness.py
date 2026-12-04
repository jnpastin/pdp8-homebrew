"""Running a MAINDEC diagnostic, and judging its result as the operator would.

A run loads the tape through the console, operates the switches as the catalog entry directs, and
runs, normally in lock-step with the reference model. Any halt is an error halt unless the entry
documents it, and any Teletype output other than its markers, start-up characters, and information
lines is an error printout.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from ..lockstep import Lockstep, disassemble, reference_from
from ..machine import (KL8E, PC8E, RK05, RK8E, DmaArbiter, Keyboard, LoopbackJumper, Machine, PaperTapeReader,
                       PC8EPunchLoop, PunchedTapeLoop, blank_rk05_image, load_store)
from ..papertape import load_tape, read_tape
from .catalog import DIAGNOSTICS, LF, NEWLINE, Diagnostic

PROGRAMS = Path(__file__).resolve().parents[4] / "test_programs"
JUMP_TO_SELF_LIMIT = 10_000           # consecutive self-jumps that count as an error loop
# Instructions with no new Teletype output after which an unfinished line of only markers and
# line breaks is judged. A program types a line's characters within a few hundred instructions,
# so a line still that short after this long is a marker (D1FB's and D1BC's "5" is followed by
# millions of silent instructions), never the start of an information line such as "5 STACKS".
QUIET_LINE_STEPS = 100_000

@dataclass
class Outcome:
    name: str
    steps: int = 0
    markers: int = 0
    printed: list = field(default_factory=list)
    halt: str | None = None            # description of an error halt or jump to self
    continued: int = 0                 # documented halts continued from
    completed: bool = False            # stopped at a documented end-of-program halt
    error_text: list = field(default_factory=list)
    missing: str | None = None         # the first expected text not printed
    tape_error: str | None = None      # what is wrong with the PC8E's punched tape
    sectors_written: int = 0           # sectors the RK8E's drives have written

    @property
    def passed(self) -> bool:
        return self.halt is None and not self.error_text and self.missing is None and self.tape_error is None

    def summary(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        detail = (f"halt {self.halt}" if self.halt else
                  f"error printout {text(self.error_text)!r}" if self.error_text else
                  f"not printed {self.missing!r}" if self.missing is not None else
                  f"punched tape: {self.tape_error}" if self.tape_error else "")
        return (f"{self.name}: {status} after {self.steps} instructions, {self.markers} pass markers"
                + (f"; {detail}" if detail else "") + f"; printed {text(self.printed)[:120]!r}")


def text(chars) -> str:
    out = []
    for c in chars:
        c &= 0o177
        out.append(chr(c) if 32 <= c < 127 else {10: "\\n", 13: "\\r", 7: "<BEL>", 0: "<NUL>"}.get(c, f"<{c:o}>"))
    return "".join(out)


def classify(d: Diagnostic, chars) -> tuple[int, list]:
    """Split printed characters into a count of pass markers and a list of error text."""
    markers, errors = 0, []
    for c in chars:
        if c in d.markers:
            markers += 1
        elif c not in d.ignored and not d.printout_halts:
            errors.append(c)
    return markers, errors


def prepare(name: str, seed: int = 1) -> tuple[Machine, KL8E]:
    """A machine with the program loaded and started as its write-up directs."""
    d = DIAGNOSTICS[name]
    kl = KL8E(baud=d.kl8e_baud)
    devices = [kl]
    if d.loopback:
        devices.append(LoopbackJumper(kl))
    if d.reader_tape is not None:
        devices.append(PaperTapeReader(kl, d.reader_tape))
    if d.keys:
        devices.append(Keyboard(kl, d.keys))
    if d.punch_loop is not None:
        devices.append(PunchedTapeLoop(kl, d.punch_loop))
    if d.pc8e_tape is not None:
        pc8e = PC8E(d.pc8e_tape(punched_by) if callable(d.pc8e_tape) else d.pc8e_tape, loop=d.pc8e_loop, timed=True)
        devices.append(pc8e)
        if d.pc8e_punch_loop:
            devices.append(PC8EPunchLoop(pc8e))
    dma = None
    if d.rk8e_drives:
        rk8e = RK8E([RK05(blank_rk05_image()) for _ in range(d.rk8e_drives)])
        devices.append(rk8e)
        dma = DmaArbiter([rk8e])
    m = Machine(load_store(), devices=devices, dma=dma)
    m.core_residue(seed)
    load_tape(m, read_tape(next((PROGRAMS / d.directory).glob("*-pb"))))
    for address, value in d.deposits:
        m.deposit_block(address, [value])
    m.panel.sr = 0o0200
    m.cpu.press("LOAD_ADDRESS")
    m.panel.sr = d.switches
    m.clear()
    m.cont()
    return m, kl


def run(name: str, max_steps: int, seed: int = 1, lockstep: bool = True, stop_after_markers: int | None = None,
        progress=None) -> Outcome:
    """Run until `max_steps` instructions, an error, or `stop_after_markers` pass markers."""
    d = DIAGNOSTICS[name]
    m, kl = prepare(name, seed)
    reader = next((x for x in m.devices if isinstance(x, PaperTapeReader)), None)
    pc8e = next((x for x in m.devices if isinstance(x, PC8E)), None)
    start_ns = m.cpu.elapsed_ns
    sr_at = list(d.sr_at)
    running = stopping = False                 # running_switches set; SR0 set for stop_reads
    expected = InOrder(d.expected)
    switching = InOrder(tuple(prompt for prompt, _ in d.sr_steps))
    outcome = Outcome(name)
    stepper = _LockstepStepper(m) if lockstep else _SimStepper(m)
    seen = 0
    pending = []                               # an incomplete line, for info_lines judging
    quiet = 0                                  # instructions since the last character printed
    self_jumps = 0
    while outcome.steps < max_steps:
        halted, pc, ir = stepper.step()
        outcome.steps += 1
        if d.jump_to_self_errors and ir is not None and ir >> 9 == 0o5 and m.state["PC"] == pc:
            self_jumps += 1
            if self_jumps >= JUMP_TO_SELF_LIMIT:
                outcome.halt = f"jump to self at {pc:04o} {disassemble(ir)}, AC = {m.state['AC']:04o}"
                break
        else:
            self_jumps = 0
        if not (d.preamble and outcome.continued == 0):
            new = kl.printed[seen:]
            if d.info_lines:                       # judge whole lines, so information lines pass
                pending += new
                while LF in pending:
                    i = pending.index(LF)
                    judge_line(d, pending[:i + 1], outcome)
                    pending = pending[i + 1:]
                quiet = 0 if new else quiet + 1
                if pending and quiet >= QUIET_LINE_STEPS and only_markers(d, pending):
                    judge_line(d, pending, outcome)   # a marker with no line break after it
                    pending = []
            else:
                markers, errors = classify(d, new)
                outcome.markers += markers
                outcome.error_text += errors
        seen = len(kl.printed)
        if reader is not None:
            if d.running_switches is not None and not running and reader.sent >= 1:
                m.panel.sr, running = d.running_switches, True
            if d.stop_reads is not None and not stopping and reader.sent >= d.stop_reads:
                m.panel.sr, stopping = m.panel.sr | 0o4000, True
        for i in switching.feed(kl.printed):
            m.panel.sr = d.sr_steps[i][1]
        while sr_at and m.cpu.elapsed_ns - start_ns >= sr_at[0][0] * 1_000_000_000:
            m.panel.sr = sr_at.pop(0)[1]
        expected.feed(kl.printed)
        if d.expected_ends and expected.done():
            outcome.completed = True
            break
        if halted:
            if m.state["PC"] in d.count_halts:
                if m.state["AC"] == 0:
                    outcome.completed = True
                else:
                    outcome.halt = f"error count {m.state['AC']:o} at the {pc:04o} count halt"
                break
            if m.state["PC"] in d.pass_halts:
                outcome.completed = True
                break
            if m.state["PC"] in d.continue_halts:
                outcome.continued += 1
                if d.continue_switches is not None:
                    m.panel.sr = d.continue_switches
                m.cont()
                continue
            outcome.halt = f"at {pc:04o} {disassemble(ir)}, AC = {m.state['AC']:04o}"
            break
        if d.pass_punched is not None and len(kl.printed) >= d.pass_punched:
            outcome.completed = True
            break
        if d.pass_seconds is not None and m.cpu.elapsed_ns - start_ns >= d.pass_seconds * 1_000_000_000:
            outcome.completed = True
            break
        if outcome.error_text or (stop_after_markers and outcome.markers >= stop_after_markers):
            break
        if progress and outcome.steps % 100_000 == 0:
            progress(outcome)
    if pending:
        judge_line(d, pending, outcome)
    expected.feed(kl.printed)
    outcome.missing = expected.missing()
    outcome.printed = list(kl.printed)
    if pc8e is not None and d.punched_check is not None:
        outcome.tape_error = d.punched_check(bytes(pc8e.punched), outcome.completed)
    rk8e = next((x for x in m.devices if isinstance(x, RK8E)), None)
    if rk8e is not None:
        outcome.sectors_written = sum(drive.sectors_written for drive in rk8e.drives)
    return outcome


def punched_by(name: str, seconds: float, seed: int = 1) -> bytes:
    """What a program punches on the PC8E in its first `seconds` of simulated time, run on the
    reference model alone: a tape for another program to read, as an operator would make it."""
    m, _ = prepare(name, seed)
    ref = reference_from(m)
    pc8e = next(x for x in ref.devices if type(x).__name__ == "PC8E")
    while ref.elapsed_ns - m.cpu.elapsed_ns < seconds * 1_000_000_000:
        if ref.step().halted:
            raise RuntimeError(f"{name} halted at {ref.pc:04o} while punching a tape")
    return bytes(pc8e.punched)


class InOrder:
    """Texts that must print in order, each after the previous one, compared in 7 bits."""

    def __init__(self, texts):
        self.texts = tuple(texts)
        self.found = 0                         # texts found
        self.position = 0                      # where the next text may start
        self.searched = 0                      # printed characters already searched

    def done(self) -> bool:
        return self.found == len(self.texts)

    def missing(self):
        return None if self.done() else self.texts[self.found]

    def feed(self, printed) -> list:
        """Search what has printed since the last call: the indexes of the texts found."""
        found = []
        while not self.done() and len(printed) > self.searched:
            wanted = self.texts[self.found]
            start = max(self.position, self.searched - len(wanted) + 1)
            at = "".join(chr(c & 0o177) for c in printed[start:]).find(wanted)
            if at < 0:
                self.searched = len(printed)
                break
            self.position = self.searched = start + at + len(wanted)
            found.append(self.found)
            self.found += 1
        return found


def only_markers(d: Diagnostic, chars) -> bool:
    """Whether an unfinished line holds a marker and nothing but markers and ignored characters."""
    return any(c in d.markers for c in chars) and all(c in d.markers or c in d.ignored for c in chars)


def judge_line(d: Diagnostic, line, outcome: Outcome):
    body = "".join(chr(c & 0o177) for c in line if c not in NEWLINE)
    if any(re.fullmatch(p, body) for p in d.info_lines):
        return
    markers, errors = classify(d, line)
    outcome.markers += markers
    outcome.error_text += errors


class _LockstepStepper:
    def __init__(self, m):
        self.ls = Lockstep(m)

    def step(self):
        expected, _ = self.ls.step()
        return expected.halted, expected.pc, expected.ir


class _SimStepper:
    """The simulator alone: faster, and the program's own checks still apply."""

    def __init__(self, m):
        self.m = m

    def step(self, max_ts: int = 64):
        cpu, st = self.m.cpu, self.m.state
        pc = st["PC"]                              # the next instruction's address
        for _ in range(max_ts):
            ms = st["MS"]
            ir = st["IR"]
            record = cpu.step_ts()
            if record is None:
                raise RuntimeError("the simulator is halted mid-instruction")
            kind = cpu.boundary_kind(record)
            if kind in ("instruction", "interrupt"):
                return st["RUN"] == 0, pc, (ir if kind == "instruction" else None)
        raise RuntimeError(f"no instruction boundary within {max_ts} timing states")
