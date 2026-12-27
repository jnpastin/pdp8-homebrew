#!/usr/bin/env python3
"""Worst-case timing budget for every timing state, under the two-rank TP model.

The path list is derived, not chosen:

- every micro-operation of every execution case, in its TS
- every encoded control field, at its consumer, in every TS
- every overlay and sequencer address input of the packed control store
- what changes at the start of each TS: exactly what the previous TP can commit

An unknown micro-operation, control field, or address input is an error, so a new one cannot be
left out of the budget silently.

Run after a pipeline run (it reads rom/microcode and the packer and extractor outputs under
build/), from any directory:

    python -I -X utf8 tools/timing-budget/src/timing_budget.py [--weak-pullup] [--strobes-from-store]
        [--oc-load PF] [--crossing NS] [--driver-slack NS] [--global-fraction G] [--all]

`--weak-pullup` and `--strobes-from-store` each remove one of the corrections the budget shows to be
needed (a strong /INT_REQ pull-up; /INITIALIZE decoded and /RD and the MDB drive qualified outside
the control store). `--oc-load`, `--crossing`, and `--driver-slack` make an assumption worse, for
sensitivity: the capacitance on an open-collector line (default 200 pF), the delay of each backplane
or ribbon crossing (default 5 ns), and a delay added to every line driver's maximum (default 0). Times are ns from the TS boundary (the TCLK edge that ends the previous TP).
All figures are datasheet maxima over temperature at CL = 50 pF, and minima where a race needs one.

Each path is computed twice. The stacked maximum adds every part at its maximum: it is the target.
The statistical figure takes each part's datasheet spread above nominal (maximum minus typical, or
minus the midpoint of minimum and maximum where no typical is given) as a global share G
(temperature and supply, the same for every part; default 0.7), which adds linearly, and a random
share 1 - G, which adds as the root sum of squares over packages. Parts of the same type count as
one package. A setup path that misses its stacked maximum passes if its statistical figure fits;
hold, pulse-width, and turnaround checks use the stacked figures only.

Exit status 0 when every path passes, 1 when any path fails.
"""

from __future__ import annotations

import builtins
import glob
import json
import math
import re
import argparse
import sys
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass

REPO = Path(__file__).resolve().parents[3]
ROM = f"{REPO.as_posix()}/rom/microcode/"
BUILD = f"{REPO.as_posix()}/build/simulation_outputs/rom-generation/"
STEP = 50.0
EPS = 1e-6                          # a margin above -EPS meets its limit (rounding)
G = 0.7                             # global share of a part's spread; --global-fraction


class Delay:
    """A delay computed two ways: `wc`, every part at its maximum, and a statistical figure from
    `nom` (the sum of nominal delays) and `d` (each package's spread above nominal). `drawn` is how
    much of `wc` comes from parts drawn in the schematic, along the path latest at the stacked
    maximum. Plain floats are fixed delays: wires, RC rises, setup times, and allowances."""

    __slots__ = ("wc", "nom", "d", "drawn")

    def __init__(self, wc, nom, d, drawn=0.0):
        self.wc, self.nom, self.d, self.drawn = wc, nom, d, drawn

    @property
    def stat(self):
        """The statistical figure: the global share of the spread adds linearly, the rest as the
        root sum of squares over packages."""
        spread = list(self.d.values())
        return self.nom + G * sum(spread) + (1 - G) * math.sqrt(sum(x * x for x in spread))

    def __add__(self, o):
        if isinstance(o, Delay):
            d = dict(self.d)
            for k, v in o.d.items():
                d[k] = d.get(k, 0.0) + v             # the same package again: fully correlated
            return Delay(self.wc + o.wc, self.nom + o.nom, d, self.drawn + o.drawn)
        return Delay(self.wc + o, self.nom + o, self.d, self.drawn)

    __radd__ = __add__

    def __mul__(self, k):
        return Delay(self.wc * k, self.nom * k, {n: v * k for n, v in self.d.items()}, self.drawn * k)

    __rmul__ = __mul__

    def __sub__(self, o):
        if isinstance(o, Delay):
            return self.wc - o.wc                    # a difference of delays: stacked figures only
        return Delay(self.wc - o, self.nom - o, self.d, self.drawn)

    def __rsub__(self, o):
        return o - self.wc

    def __bool__(self):
        return self.wc != 0.0

    def __float__(self):
        return self.wc

    def __format__(self, spec):
        return format(self.wc, spec)

    def __lt__(self, o):
        return self.wc < wc(o)

    def __le__(self, o):
        return self.wc <= wc(o)

    def __gt__(self, o):
        return self.wc > wc(o)

    def __ge__(self, o):
        return self.wc >= wc(o)


def wc(x):
    """The stacked-maximum figure of a delay or a float."""
    return x.wc if isinstance(x, Delay) else x


def stat(x):
    """The statistical figure of a delay or a float."""
    return x.stat if isinstance(x, Delay) else x


def drawn(x):
    """How much of a delay's stacked maximum comes from parts as drawn."""
    return x.drawn if isinstance(x, Delay) else 0.0


def max(*args, **kwargs):
    """The later of several arrivals: the stacked maximum of the latest, and the statistical
    figure of the path that is latest statistically (each from its own path)."""
    items = list(args[0]) if len(args) == 1 and not isinstance(args[0], (Delay, int, float)) else list(args)
    if kwargs or not any(isinstance(x, Delay) for x in items):
        return builtins.max(*args, **kwargs)
    late = builtins.max(items, key=stat)
    top = builtins.max(items, key=wc)
    shown = drawn(top)
    if isinstance(late, Delay):
        return Delay(wc(top), late.nom, late.d, shown)
    return Delay(wc(top), late, {}, shown)


def part(key, worst, spread, as_drawn=False):
    """A part's maximum delay `worst` and its datasheet spread above nominal. `key` names the
    package type: the same type twice in a path counts as one package. A list of spreads is a
    part made of several packages in series. `as_drawn` marks a part drawn in the timing and
    control schematic; any other part is anticipated: on a board not yet drawn."""
    spreads = spread if isinstance(spread, list) else [spread]
    keys = [key] if len(spreads) == 1 else [f"{key}#{i}" for i in range(len(spreads))]
    return Delay(worst, worst - sum(spreads), dict(zip(keys, spreads)), worst if as_drawn else 0.0)


def as_drawn(key, worst, spread):
    """A part drawn in the timing and control schematic."""
    return part(key, worst, spread, True)


# ---------------------------------------------------------------------------
# Parts (max unless named MIN). TI unless noted; sources in README.md, section 7. The last argument
# of part() is the datasheet's spread: its maximum minus its typical, or minus the midpoint of its
# minimum and maximum where it gives no typical.
#
# AS DRAWN: as_drawn(), a part in the timing and control schematic, with its reference.
# ANTICIPATED: part() or a float, a part on a board not yet drawn, a part not yet chosen, or an
# allowance; its figure is the linked or named datasheet of the part the design expects.
# ---------------------------------------------------------------------------

# as drawn: the TS & TP generator and the control store
Q_MAX = NQ_MAX = as_drawn("F74", 7.8, 2.9)  # 74F74 U37 (TP and write pulse, 0 to 70 C), clock to Q or /Q rising; typ 4.9
Q_RISE_MIN, Q_FALL_MIN = 3.0, 3.6
Q_FALL_MAX = as_drawn("F74", 9.2, 3.4)      # U37 falling; typ 5.8
F74_SETUP, F74_HOLD = 3.0, 1.0      # 74F74 data (0 to 70 C)
JK_SETUP, JK_HOLD = 4.8, 0.0        # 74ACT109 U39 J or /K (CW_VALID, DB_VALID)
F32, F32_MIN = as_drawn("F32", 6.6, 2.8), 2.2       # 74F32 U35; typ 3.8
F00, F00_MIN = as_drawn("F00", 6.0, 2.7), 1.0       # 74F00 U38; typ 3.3
F10, F10_MIN = as_drawn("F10", 6.0, 2.7), 1.0       # 74F10 U36; typ 3.3
GATE3, GATE3_MIN = as_drawn("ACT11", 10.5, 4.5), 1.0    # 74ACT11 U46; typ 6
INV, INV_MIN = as_drawn("ACT04", 8.5, 3.05), 2.4    # 74ACT04 U32 (CD74: 2.4 to 8.5)
TSEQ_DEC, DEC_MIN = as_drawn("ACT138", 10.9, 3.9), 3.1  # 74ACT138 U44, TSEQ step decode (CD74: 3.1 to 10.9)
DEC238 = as_drawn("ACT238", 14.2, 5.1)      # 74ACT238 U43, TS decode (CD74: 4.0 to 14.2)
TSEQ_EQ, EQ_MIN = as_drawn("F521", 11.0, 4.4), 2.7  # 74F521 U45, TSEQ step compare; typ 6.6
COUNT, COUNT_MIN = as_drawn("ACT161", 15.0, 5.4), 4.2   # 74ACT161 U41 step count, U47 console count (CD74: 4.2 to 15.0)
TS_COUNT = as_drawn("F161A", 11.0, 3.9)     # 74F161A U42 TS code, clock to Q, counting (0 to 70 C); typ 7.1
SHADOW = as_drawn("ACT157", 8.6, 3.05)      # 74ACT157 control-store address mux, data to Y (CD74: 2.5 to 8.6)
SRAM = as_drawn("AS7C256C", 15.0, 0.0)      # AS7C256C-15 address access (memory access: no spread)
CW_BUF = as_drawn("ACT541", 7.5, 2.7)       # 74ACT541 control-word fan-out (CD74: 2.1 to 7.5)

# anticipated
CQ, CQ_MIN = part("ACT574", 10.2, 3.65), 2.9        # 74ACT574 register (CD74: 2.9 to 10.2)
SETUP, CE_SETUP = 2.5, 4.5          # 574 data; 74F377A clock enable
BUF, BUF_MIN = part("ACT244", 10.0, 3.0), 1.5           # 74ACT244, also the backplane driver; typ 7
SCHMITT, SCHMITT_MIN = part("ACT14", 13.2, 4.75), 2.4   # 74ACT14 remote clock receiver (CD74: 3.7 to 13.2 rising, 2.4 to 8.6 falling)
RCV, EN, WIRE = 9.0, 12.5, 5.0      # receiver, 3-state enable (parts not chosen: fixed), one crossing
GATE = part("ACT08/32", 11.7, 3.5)  # 74ACT08/32 (CD74ACT08 3.3 to 11.7; SN74ACT32 typ 6.5, max 10)
XOR = part("ACT86", 10.5, 2.0)      # 74ACT86, typ 8.5
FAST_GATE = part("F32", 6.6, 2.8)   # 74F11, F32 (the 11a decode); typ 3.8
D157, S157 = part("ACT157", 8.6, 3.05), part("ACT157", 13.2, 4.7)   # CD74: 2.5 to 8.6, 3.8 to 13.2
D153, S153 = part("ACT153", 8.2, 2.1), part("ACT153", 8.8, 2.2)     # SN74ACT153 data, select; typ 6.1, 6.6
D151, S151 = part("ACT151", 15.4, 5.5), part("ACT151", 19.6, 7.0)   # CD74: 4.4 to 15.4, 5.6 to 19.6
DEC = part("ACT138", 10.9, 3.9)     # 74ACT138 decoders off this board
EQ = part("F521", 11.0, 4.4)        # 74F521 comparators off this board
ADD12 = part("F283", 27.5, [3.2, 3.2, 3.9])     # three 74F283: C0 to C4 twice, C0 to sum; typ 5.3, 6.6
ZERO = 30.0                         # 12-bit NOR tree (allowance)
PRIORITY = 45.0                     # two-level priority encoder (allowance)
ENCODE = 20.0                       # FP_CMD encoder (allowance)
LVC, LVC_EN = part("LVC245A", 6.3, 2.5), part("LVC245A", 8.5, 4.1)  # 74LVC245A at 3.3 V; typ 3.8, 4.4
LVC32_MIN, LVC32_MAX = 1.0, 3.8
OC_RISE = part("F38", 13.0, 3.4)    # 74F38, open collector, rising; typ 9.6
BUS_C = 200e-12                     # allowance for a loaded backplane line
PULL_STRONG, PULL_WEAK = 220.0, 4700.0
MRAM = dict(taa=35.0, toe=15.0, pulse=15.0, hold=12.0, aw=18.0, dw=10.0)     # Everspin MR256A08B

# Maximum delays of the line drivers, which --driver-slack lengthens: the parts that drive a wire
# (bus and backplane buffers, 3-state enables, the control-word fan-out buffer, open-collector
# drivers, and the memory level translators).
DRIVER_MAXIMA = ("BUF", "EN", "CW_BUF", "OC_RISE", "LVC", "LVC_EN")


def derive():
    """The figures built from the part delays; rerun after any part delay changes."""
    global BP, CW, L, RL, TS_CODE, TS_DEC, TS_REMOTE, CLK_MIN
    BP = BUF + WIRE + RCV               # one driven backplane crossing
    CW = SHADOW + SRAM + CW_BUF + WIRE  # address stable to control word at its receivers
    L = NQ_MAX + BUF + CQ               # CPU output rank (r2) valid, buffered clock
    RL = Q_FALL_MAX + BUF + WIRE + SCHMITT + CQ     # a controller's output rank valid
    TS_CODE = NQ_MAX + TS_COUNT         # U42, clocked by TS_COUNT_CLK: the TP flip-flop's /Q
    TS_DEC = TS_CODE + DEC238
    TS_REMOTE = TS_DEC + BP
    CLK_MIN = Q_RISE_MIN + BUF_MIN      # earliest capture clock after the edge that starts TP


def configure(oc_load_pf=200.0, crossing=5.0, driver_slack=0.0, global_fraction=0.7):
    """Set the sensitivity assumptions; the defaults are the design's."""
    global BUS_C, WIRE, G
    BUS_C, WIRE, G = oc_load_pf * 1e-12, crossing, global_fraction
    for name in DRIVER_MAXIMA:
        globals()[name] = BASE[name] + driver_slack if driver_slack else BASE[name]
    derive()


BASE = {name: globals()[name] for name in DRIVER_MAXIMA}
derive()

# ---------------------------------------------------------------------------
# Timing model
# ---------------------------------------------------------------------------

FAST, SLOW = (5, 8, 6, 5), (6, 8, 7, 7)
CONTEXTS = {                        # name: (MS, TS lengths, TSs with a two-step TP)
    "FETCH": ("FETCH", FAST, ()),
    "DEFER": ("DEFER", FAST, ()),
    "DEFER auto": ("DEFER", SLOW, (4,)),
    "EXECUTE": ("EXECUTE", SLOW, (3, 4)),
    "INTERRUPT": ("INTERRUPT", SLOW, (3,)),
    "DMA": ("DMA", SLOW, (2,)),
    "CONSOLE": ("CONSOLE", (9,), (1,)),
}
SEQUENCER_MAP = ("A14..A12 = MS_EFF, A11..A10 = TS_CODE (TS-1), A9 = HLT_REQ, A8 = FP_STOP, "
                 "A7..A5 = SEQ_OVL, A4 = /DMA_REQ, A3 = IR_SEQ, A2 = IR_NO_EXECUTE, A1 = IR_OPR_HLT, A0 = 0")
REGISTERS = ("AC L MQ PC MA MB IR EA_ADDR IF DF DIF IB IE II CIFP SKIP IOT_TRANSFER HLT_REQ MS RUN "
             "MAPR").split()


@dataclass
class Row:
    """One check: `path`, in `context` and TS `ts`, arrives at `need` ns against a limit of `due`
    ns. For an edge check, `due` is the time available and `need` the time required."""
    context: str
    ts: int
    path: str
    due: object
    need: object
    statistical: bool = True

    @property
    def margin(self) -> float:
        """The slack in ns with every part at its maximum; negative when it misses the target."""
        return wc(self.due) - wc(self.need)

    @property
    def stat_margin(self) -> float:
        """The slack in ns of the statistical figure; the stacked margin for a check that must
        hold at the stacked figures."""
        return wc(self.due) - stat(self.need) if self.statistical else self.margin


class State:
    """Arrival times in one TS of one execution case."""

    def __init__(self, ms, ts, changed, group, external_iot, pullup):
        self.ms, self.ts, self.changed, self.group = ms, ts, changed, group
        self.external_iot, self.pullup = external_iot, pullup
        self.halted = ms == "CONSOLE"

    def r(self, *names):
        """When the named registers' outputs are valid: L if the TP that ends the previous TS can
        change any of them, else 0.0 (stable from before the TS boundary)."""
        for n in names:
            assert n in REGISTERS, n
        return L if set(names) & self.changed else 0.0

    # external lines

    def response(self):
        """When an addressed controller's response lines (IO_*) are valid at the CPU during an
        external IOT; 0.0 otherwise. In TS 1 the controller's 3-state enable, which follows MS
        and RUN, can be later than its data."""
        if not self.external_iot:
            return 0.0
        match = self.r("MS", "RUN") + GATE + BP + GATE + EN + WIRE + RCV
        data = max(TS_REMOTE, RL) + 3 * GATE + BP
        return max(match, data) if self.ts == 1 else data

    def int_req(self):
        """When /INT_REQ is valid at the CPU: a controller's output rank and gating, then the
        open-collector rise, the RC of the pull-up and the line's capacitance from 0.4 V to 2.0
        V."""
        rise = self.pullup * BUS_C * 1e9 * 0.43                    # RC rise from 0.4 V to 2.0 V
        return RL + 2 * GATE + OC_RISE + rise + WIRE + RCV

    def dma_req(self):
        """When /DMA_REQ is valid at the sequencer address: the later of a controller's request and
        the enable it is gated with, which the CPU decodes from TS, MS, RUN, and IR and sends
        across the backplane."""
        ie = max(TS_DEC, self.r("MS", "RUN") + D157 + 2 * GATE, self.r("IR") + DEC + 3 * GATE) + GATE + BP
        request = RL + GATE + BP + 2 * GATE
        return max(ie + GATE, request, RL + 2 * GATE) + GATE + BP

    # address formation

    def ms_eff(self):
        """When MS_EFF is valid: through the 157's select if RUN changed, its data if only MS
        did."""
        if "RUN" in self.changed:
            return L + S157
        return (L + D157) if "MS" in self.changed else 0.0

    def exec_bit(self):
        """When MS_EFF_IS_EXECUTE is valid; it is registered (decision 11a), so it follows MS and
        RUN."""
        return self.r("MS", "RUN")                          # decision 11a: registered

    def fp_cmd(self):
        """When the encoded front-panel command FP_CMD is valid; it is read only while halted."""
        return CQ + ENCODE if self.halted else 0.0

    def after(self, t, d):
        """`t` + `d`, or 0.0 if `t` is: an input stable from before the boundary stays stable."""
        return t + d if t else 0.0

    def overlay_input(self, s):
        """When the datapath overlay input `s` is valid. An input the model does not know is an
        error, so a new one cannot be left out."""
        a = self.after
        if s.startswith("IO_"):
            return self.response()
        table = {
            "IOT_READ_PENDING": lambda: a(self.r("IOT_TRANSFER"), GATE),
            "IOT_WRITE_PENDING": lambda: a(self.r("IOT_TRANSFER"), GATE),
            # qualified by the SRQ decode: no other variant of its group depends on it
            "/INT_REQ": lambda: 0.0 if self.external_iot else self.int_req() + GATE,
            "SKIP": lambda: max(a(self.r("SKIP"), D157), a(self.r("RUN"), S157)),
            "FP_CMD": lambda: max(a(self.fp_cmd(), D157), a(self.r("RUN"), S157)),
            "AUTO_INDEX_REQUIRED": lambda: max(a(self.r("EA_ADDR"), EQ + GATE), a(self.r("IR"), 2 * GATE)),
            "CIFP": lambda: self.r("CIFP"),
            "IE": lambda: self.r("IE"),
            "IF_CHANGE_PENDING": lambda: self.r("CIFP"),
            "ISZ_SKIP_REQ": lambda: max(a(self.r("MB"), ZERO + GATE), a(self.r("IR"), 2 * GATE)),
        }
        if s not in table:
            sys.exit(f"address input not modeled: {s}")
        return table[s]()

    def datapath_address(self):
        """When the datapath slice's address is stable: the TS code, MS_EFF, VARIANT (MAPR in
        EXECUTE, the IR class decode outside it), and the selected overlay group's inputs."""
        a = self.after
        executing = self.ms == "EXECUTE"
        variant = [a(self.exec_bit(), S157), a(self.r("MAPR"), D157) if executing
                   else a(self.r("IR"), DEC + 2 * GATE + D157)]
        select = max(a(self.exec_bit(), S157), a(self.r("MAPR"), D157) if executing else 0.0)
        overlay = [a(select, S153)] + [a(self.overlay_input(s), D153) for s in self.group]
        return max([TS_CODE, self.ms_eff()] + variant + overlay)

    def sequencer_address(self):
        """When the sequencer slice's address is stable, one input per field of SEQUENCER_MAP."""
        a = self.after
        inputs = [TS_CODE, self.ms_eff(), self.r("HLT_REQ"), L]         # L: captured STOP and modes
        irv = max(self.r("IE"), a(self.r("II"), GATE), self.int_req() + GATE) + GATE
        running = a(self.fp_cmd(), D157) if self.halted else max(irv, L) + D157
        inputs += [running, a(self.r("RUN"), S157), self.dma_req() if not self.halted else 0.0]
        inputs += [a(self.r("IR"), DEC + 2 * GATE), a(self.exec_bit(), S157)]
        inputs += [a(self.r("MAPR"), D157) if self.ms == "EXECUTE" else a(self.r("IR"), GATE + D157)]
        return max(inputs)


def operation(u, s, cw):
    """Arrival at the register input (or device pins) for one micro-operation."""
    r, a = s.r, s.after

    def idb(source):
        """On the internal data bus: the drive enable decoded from the control word, or `source`
        through the bus."""
        return max(cw + DEC + EN + WIRE, source + RCV + WIRE)

    def m153(*data):
        """Through a 74x153 whose select comes from the control word."""
        return max([cw + S153] + [d + D153 for d in data])

    def m157(*data):
        """Through a 74x157 whose select comes from the control word."""
        return max([cw + S157] + [d + D157 for d in data])

    def m151(*data):
        """Through a 74x151 whose select comes from the control word."""
        return max([cw + S151] + [d + D151 for d in data])

    def alu(op, *operands):
        """(the ALU result through its output multiplexer, the adder's raw output) for `op` on the
        registers named in `operands`."""
        a_in = m153(*[r(x) for x in operands[:1]])
        b_in = m157(*[r(x) for x in operands[1:]])
        if op in ("ADD", "INC"):
            out = max(a_in, b_in, cw + GATE) + ADD12
        elif op == "AND":
            out = max(a_in, b_in) + GATE
        else:
            out = 0.0
        return max(cw + S153, out + D153), out

    def merge(field):
        """`field` ORed into AC, through the 151 that selects it."""
        return m151(max(r("AC"), field) + GATE)

    ea = max(a(r("IR"), S157), a(r("MA"), D157))
    ir_ctl = a(r("IR"), DEC + 2 * GATE)
    opr = max(ir_ctl, r("AC", "L", "MQ"), L) + GATE + GATE + XOR + ADD12 + XOR + D153

    if u in ("AC_AND_MB", "ADD_AC_MB", "AC_CLEAR"):
        op = {"AC_AND_MB": "AND", "ADD_AC_MB": "ADD", "AC_CLEAR": "CLEAR"}[u]
        result, adder = alu(op, "AC", "MB")
        t = m151(idb(result))
        return max(t, m153(adder + XOR)) if op == "ADD" else t
    if u == "MQ_CLEAR":
        return m157(idb(alu("CLEAR")[0]))
    if u == "MB_INC":
        return m153(idb(alu("INC", "MB")[0]))
    if u == "PC_INC":
        return m157(alu("INC", "PC")[0])

    table = {
        "AC_TO_DF": lambda: m151(r("AC")), "AC_TO_DIF": lambda: m151(r("AC")),
        "AC_TO_L": lambda: m153(r("AC")), "L_CLEAR": lambda: m153(),
        "AC_TO_MB": lambda: m153(idb(r("AC"))), "PC_TO_MB": lambda: m153(idb(r("PC"))),
        "PC_TO_MA": lambda: m153(r("PC")), "EA_ADDR_TO_MA": lambda: m153(r("EA_ADDR")),
        "MA_CLEAR": lambda: m153(),
        "CIFP_CLEAR": lambda: cw, "CIFP_SET": lambda: cw, "IE_CLEAR": lambda: cw, "IE_SET": lambda: cw,
        "II_CLEAR": lambda: cw, "II_SET": lambda: cw,
        "IOT_TRANSFER_CAPTURE": lambda: cw, "IOT_TRANSFER_CLEAR": lambda: cw,
        "DF_CLEAR": lambda: m151(), "DIF_CLEAR": lambda: m151(), "IF_CLEAR": lambda: m153(),
        "DIF_TO_IF": lambda: m153(r("DIF")),
        "FP_DF_TO_DF": lambda: m151(L), "FP_IF_TO_DIF": lambda: m151(L), "FP_IF_TO_IF": lambda: m153(L),
        "FP_SR_TO_MB": lambda: m153(L),
        "FP_SR_TO_PC": lambda: m153(idb(L)) + D157,
        "IB_TO_DF": lambda: m151(r("IB")), "IB_TO_DIF": lambda: m151(r("IB")),
        "IR_DF_TO_DF": lambda: m151(r("IR")), "IR_IF_TO_DIF": lambda: m151(r("IR")),
        "IF_DF_TO_IB": lambda: r("IF", "DF"),
        "DF_TO_AC": lambda: merge(r("DF")), "IF_TO_AC": lambda: merge(r("IF")),
        "IB_TO_AC": lambda: merge(r("IB")),
        "GTF_FLAGS_TO_AC": lambda: merge(max(r("L", "IE", "II", "IB"), s.int_req() + GATE)),
        "IR_ADDR_TO_EA_ADDR": lambda: m157(ea), "IR_ADDR_TO_PC": lambda: m153(ea) + D157,
        "MB_TO_EA_ADDR": lambda: m157(idb(r("MB"))), "PC_TO_EA_ADDR": lambda: m157(idb(r("PC"))),
        "MB_TO_PC": lambda: m153(idb(r("MB"))) + D157,
        "PC_LOAD_EA_ADDR": lambda: m153(idb(r("EA_ADDR"))) + D157,
        "PC_SET_1": lambda: m153() + D157,
        "OPR_PASS": lambda: max(m151(opr), m153(opr)),
        "OPR_PASS_TO_MQ": lambda: m157(max(ir_ctl + GATE, r("AC", "MQ")) + 2 * GATE),
        # SKIP's input, OPR_SKIP_REQ; SKIP loads it at every main-sequence TP (Registers, SKIP).
        "SKIP_DATA": lambda: max(a(r("AC", "L"), ZERO), ir_ctl) + 3 * GATE + XOR,
        "DB_READ_TO_AC": lambda: db_read(s, cw),
    }
    if u in table:
        return table[u]()
    if u in ("MEM_READ_TO_MB", "MDB_TO_IR"):
        t = memory_read(s, cw)
        return m153(t) if u == "MEM_READ_TO_MB" else t
    if u in ("MEM_WRITE_FROM_MB", "MEM_WRITE_FROM_FP_SR", "DB_WRITE_FROM_AC"):
        return None                                         # checked at the receiving device
    sys.exit(f"micro-operation not modeled: {u}")


def db_open():
    """When the DB transfer window opens: two TSTEPs into the TS, from IOT_TRANSFER."""
    return 2 * STEP + CQ + GATE                             # two TSTEPs into the TS, from IOT_TRANSFER


def db_read(s, cw):
    """When data a controller drives onto the DB arrives at AC's input."""
    strobe = db_open() + BP + GATE + EN + WIRE + RCV
    data = RL + D151 + BP                                   # the controller's own register
    return max(cw + S151, max(strobe, data, s.r("AC")) + GATE + D151)


def memory_address(s, cw):
    """When the memory address and field are valid at the memory."""
    ab = max(cw + S157, s.r("MA", "PC") + D157)
    mfb = max(cw + S157, s.r("IF", "DF") + D157)
    return max(ab, mfb) + BUF + WIRE + RCV


def memory_read(s, cw, taa=None):
    """When read data is valid at the CPU; `taa` replaces the memory's access time."""
    address = memory_address(s, cw) + (MRAM["taa"] if taa is None else taa)
    strobe = 3 * STEP + CQ + GATE + BP
    chip = max(address, strobe + MRAM["toe"]) + LVC
    return max(chip, strobe + LVC_EN) + WIRE + RCV


# ---------------------------------------------------------------------------
# Inputs from the generated artifacts
# ---------------------------------------------------------------------------

def load(path):
    """The JSON file at `path`."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def inputs():
    """What the budget derives its paths from, read from the generated artifacts: the execution
    cases; the symbolic words by case; each overlay group's signals; the registers each
    micro-operation writes; the encoded control fields; and the sequencer's fields. Exits if the
    packer's sequencer address map is not the one State.sequencer_address models."""
    cases = load(ROM + "execution-definitions.json")["cases"]
    symbolic = {c["execution_case_id"]: c for c in load(ROM + "symbolic-control-words.json")["cases"]}
    packing = load(glob.glob(BUILD + "control-store-packer/control-store-packing.json")[0])
    schema = load(ROM + "control-word-schema.json")
    groups = {}
    for g in packing["overlay_groups"]:
        bits = g["bits"] + g.get("running_bits", [])
        groups[g["code"]] = sorted({b["signal"] for b in bits})
    targets = {}
    for u in load(glob.glob(BUILD + "micro-operation-extractor/*.json")[0])["micro_operations"]:
        names = {re.split(r"[\[\s]", x)[0] for x in u["targets"]}
        if names - set(REGISTERS) - {"DB", "M"}:
            sys.exit(f"target not modeled: {u['name']} {sorted(names)}")
        targets[u["name"]] = names & set(REGISTERS)
    encoded = [f["name"] for f in schema["fields"] if f["control_word_role"] == "encoded"]
    seq = [x["field"] for x in packing["sequencer_layout"]]
    if packing["address_maps"]["sequencer_slice"] != SEQUENCER_MAP:
        sys.exit("the sequencer address map changed: update State.sequencer_address")
    return cases, symbolic, groups, targets, encoded, seq


def case_group(case, symbolic, groups, ts):
    """The overlay group signals an EXECUTE case's datapath address reads in TS `ts`. An external
    IOT reads the response group (2) in TS 4 and group 0 otherwise; any other case reads group 3
    or 2 if every overlay signal its symbolic words compare is in it, and none otherwise."""
    cid = case["id"]
    if cid.startswith("iot:external"):
        return groups[2 if ts == 4 else 0]
    text = json.dumps(symbolic.get(cid, {}).get("field_assignments", {}))
    used = {s for g in (2, 3) for s in groups[g] if re.search(r"(?<![A-Za-z_/])" + re.escape(s) + r" !?=", text)}
    for g in (3, 2):
        if used and used <= set(groups[g]):
            return groups[g]
    return []                                               # group 0: responses, idle outside an external IOT


def case_ops(case):
    """Every micro-operation of `case`, conditional ones included."""
    return list(case["micro_operations"]) + [c["micro_operation"] for c in case["conditional_micro_operations"]]


# ---------------------------------------------------------------------------
# The budget
# ---------------------------------------------------------------------------

def budget(pullup, decoded):
    """Every check of every context and TS, and the main-memory access time each memory read allows
    (as (limit, context, TS)). `pullup` is the /INT_REQ pull-up in ohms; `decoded` is True when
    /INITIALIZE, /RD, and the MDB drive are decoded outside the control store."""
    cases, symbolic, groups, targets, encoded, seq_fields = inputs()
    by = defaultdict(list)
    for c in cases:
        ms = next((t.split("= ")[1] for t in c["context"] if t.startswith("MS =")), "CONSOLE")
        by[ms, c["timing_state"] or 1].append(c)

    rows, taa = [], []
    for name, (ms, lengths, wide) in CONTEXTS.items():
        for ts, n in enumerate(lengths, 1):
            setup_steps = n - (2 if ts in wide else 1)
            rise = setup_steps * STEP
            due = rise + CLK_MIN
            if ts == 1:
                changed = set(REGISTERS) - {"IR"}           # anything a TP4 or TPC can commit
            else:
                changed = {"MAPR", "HLT_REQ", "SKIP"}       # MAPR and SKIP load at every TP
                for c in by[ms, ts - 1]:
                    for u in case_ops(c):
                        changed |= targets[u]
                if ms == "EXECUTE":
                    changed.add("IOT_TRANSFER")
            for case in by[ms, ts]:
                ops = case_ops(case)
                if name == "DEFER":                         # no auto-index in the fast DEFER
                    ops = [u for u in ops if u not in ("MB_INC", "MEM_WRITE_FROM_MB")]
                ext = case["id"].startswith("iot:external")
                group = groups[1] if ms != "EXECUTE" else case_group(case, symbolic, groups, ts)
                s = State(ms, ts, changed, group, ext, pullup)
                cw = s.datapath_address() + CW
                cws = s.sequencer_address() + CW

                def add(path, need, limit=due):
                    """Record that `path` arrives at `need` against `limit`."""
                    rows.append(Row(name, ts, path, limit, need))

                for u in ops:
                    t = operation(u, s, cw)
                    if t is not None:
                        add(u, t + SETUP)

                for f in encoded:
                    if f in seq_fields:
                        if f == "/INITIALIZE":
                            if decoded:                     # decoded outside the control store
                                d = max(TS_DEC, s.r("MS", "RUN"), s.fp_cmd()) + 2 * GATE
                            else:
                                d = cws
                            add("/INITIALIZE settled at CW_VALID", d, 3 * STEP + CQ_MIN)
                            if (ms, ts) in (("EXECUTE", 4), ("CONSOLE", 1)):
                                add("/INITIALIZE at a controller", max(d, 3 * STEP + CQ) + GATE + BP + GATE + SETUP)
                        else:
                            add(f"sequencer {f}", cws + CE_SETUP)
                    elif f.endswith("_LOAD") or f == "PC_INC":
                        extra = GATE if f in ("PC_LOAD", "PC_INC") else 0.0
                        add(f"enable {f}", cw + extra + CE_SETUP)
                    elif f in ("/RD", "MDB_SRC"):
                        d = cw + (DEC if f == "MDB_SRC" else 0.0)
                        io_dependent = ms == "EXECUTE" and case["id"].startswith("iot:")
                        if decoded and io_dependent:            # qualified off during every IOT
                            d = s.r("MS", "RUN") + GATE
                        add(f"{f} settled at CW_VALID", d, 3 * STEP + CQ_MIN)
                    elif f in ("/DB_READ", "/DB_WRITE"):
                        add(f"{f} settled at its window", s.r("IOT_TRANSFER") + GATE, 2 * STEP + CQ_MIN)
                    elif not (f.endswith(("_SRC", "_VAL", "_OP")) or f in ("IDB_DRIVE", "/WR")):
                        sys.exit(f"control field not modeled: {f}")

                if ts in wide and ms != "DMA":
                    add("/WR settled at the pulse", cw + BP, rise + Q_FALL_MIN)
                if any(u.startswith("MEM_WRITE") for u in ops):
                    start = rise + Q_FALL_MIN
                    add("write: address and field", memory_address(s, cw) + 0.0, start)
                    data = max(3 * STEP + CQ + GATE, cw + DEC) + EN + WIRE + RCV + LVC
                    data = max(data, (L if "FP_SR" in " ".join(ops) else s.r("MB")) + BUF + WIRE + RCV + LVC)
                    add("write: data", data, start)
                if "DB_WRITE_FROM_AC" in ops:
                    data = max(db_open() + EN, s.r("AC") + BUF) + WIRE + RCV
                    add("DB write at a controller", data + 2 * GATE + SETUP)
                    add("DB write: controller load enable", max(TS_REMOTE, RL) + 2 * GATE + CE_SETUP)
                if "MEM_READ_TO_MB" in ops:
                    fixed = memory_address(s, cw) + LVC + WIRE + RCV
                    taa.append((float(due - SETUP - D153 - fixed), name, ts))

                if ts == len(lengths) or ms == "CONSOLE":
                    add("MS, RUN data", cws + SETUP)
                if ms != "CONSOLE":
                    add("MAPR", max(TS_CODE, s.r("IR")) + SHADOW + SRAM + SETUP)
                    add("SKIP data", operation("SKIP_DATA", s, cw) + SETUP)
                    rom = max(TS_CODE, s.ms_eff(), s.after(s.r("EA_ADDR"), EQ + GATE)) + SHADOW + SRAM
                    compare = TSEQ_EQ + F32 + max(F10, F00)     # TIMING_D[2:0], step compare to TP/write D
                    double = 2 * F32 + 2 * F00                  # TIMING_D3 (DOUBLE_TP) to write D
                    add("timing ROM at first compare", rom + max(compare, double) + F74_SETUP, 4 * STEP)

                if ms == "DMA":
                    if ts == 1:
                        add("arbiter selection", RL + GATE + BP + PRIORITY + SETUP)
                    if ts == 2:
                        drive = max(TS_REMOTE, RL + BP + EQ) + GATE + EN + WIRE + RCV
                        start = rise + Q_FALL_MIN
                        add("DMA write: address, data, /WR", drive + LVC, start)
                        chip = max(drive + MRAM["taa"], drive + MRAM["toe"]) + LVC
                        read = max(chip, drive + LVC_EN) + WIRE + RCV
                        add("DMA read at the controller", read + SETUP)
                    if ts == 3:
                        add("arbiter burst end", RL + GATE + BP + 2 * D151 + 2 * GATE + SETUP)
    return rows, taa


def edge_checks():
    """Checks between clock edges: they do not depend on the TS."""
    rows = []

    def add(path, have, need=0.0, statistical=False):
        """Record that `path` has `have` ns available against `need` required. Only a setup
        check (`statistical`) may pass on its statistical figure."""
        rows.append(Row("edges", 0, path, have, need, statistical))

    def setup(path, have, need):
        """A setup check between edges."""
        add(path, have, need, True)

    r1_max = Q_MAX + BUF + CQ
    r2_min = STEP + Q_RISE_MIN + BUF_MIN
    setup("r1 to r2 setup", r2_min, r1_max + SETUP)
    setup("r1 to r2, through the 11a decode", r2_min, r1_max + FAST_GATE + SETUP)
    remote_r1 = Q_MAX + BUF + SCHMITT + CQ                  # the wire delay is common to both edges
    remote_r2 = STEP + Q_FALL_MIN + BUF_MIN + SCHMITT_MIN
    setup("controller r1 to r2 setup", remote_r2, remote_r1 + SETUP)
    change = STEP + CQ_MIN
    add("CPU capture hold", change, Q_MAX + BUF + 5.0)
    add("controller capture hold", change + 2 * BUF_MIN, Q_MAX + BUF + WIRE + SCHMITT + 5.0)
    # TS & TP generator (as drawn): each path starts at a TCLK edge and ends at the next one.
    # Clock skew between U1's outputs (counters on TCLK_A_Y4, U37 and U39A on Y5) is not modeled.
    step_tp = COUNT + TSEQ_EQ + F32 + max(F10, F00)            # U41, U45, U35, U36 or U38
    console_tp = COUNT + GATE3 + F00 + F10                     # U47, U46, U38, U36 (both orders)
    setup("TP and write-pulse D, from the step count", STEP, step_tp + F74_SETUP)
    setup("TP and write-pulse D, from the console count", STEP, console_tp + F74_SETUP)
    setup("CW_VALID J, from the step count", STEP, COUNT + TSEQ_DEC + F00 + JK_SETUP)   # U44 /Y3, U38D
    setup("CW_VALID J, from the console count", STEP,
          COUNT + INV + F10 + F00 + JK_SETUP)                  # U32A, U36C, U38D
    setup("DB_VALID J, from the step count", STEP, COUNT + TSEQ_DEC + INV + JK_SETUP)   # U44 /Y2, U32F
    tp_hold = COUNT_MIN + min(EQ_MIN + F32_MIN + min(F10_MIN, F00_MIN), GATE3_MIN + F00_MIN + F10_MIN)
    add("TP and write-pulse D, hold", tp_hold, F74_HOLD)
    j_hold = COUNT_MIN + min(DEC_MIN + min(F00_MIN, INV_MIN), INV_MIN + F10_MIN + F00_MIN)
    add("CW_VALID and DB_VALID J, hold", j_hold, JK_HOLD)
    turn_off = CQ + GATE + EN + WIRE
    add("DB turnaround: CPU off before controller on", db_open(), turn_off)
    remote_off = CQ + GATE + BP + GATE + EN + WIRE
    add("DB turnaround: controller off before CPU on", 2 * STEP + CQ_MIN + 2.0, remote_off)

    narrow = (Q_FALL_MAX - Q_RISE_MIN) + 2 * (BUF - BUF_MIN) + (LVC32_MAX - LVC32_MIN)
    add("write pulse at an MRAM", STEP - narrow, MRAM["pulse"])
    end = STEP + Q_MAX + 2 * BUF + LVC32_MAX
    moved = 2 * STEP + CQ_MIN + 4 * BUF_MIN + 2.4           # address path at every minimum
    add("write: address hold at an MRAM", moved - end, MRAM["hold"])
    released = 2 * STEP + CQ_MIN + 3 * BUF_MIN
    add("write: data hold", released - end)
    return rows


def main(argv=None):
    """Print the budget tables. Exit status 1 if any path fails: misses its stacked maximum and,
    where allowed, its statistical figure too."""
    parser = argparse.ArgumentParser(description="Timing budget of the control design.")
    parser.add_argument("--weak-pullup", action="store_true", help="a weak /INT_REQ pull-up")
    parser.add_argument("--strobes-from-store", action="store_true",
                        help="/INITIALIZE, /RD, and the MDB drive from the control store")
    parser.add_argument("--oc-load", type=float, default=200.0, metavar="PF",
                        help="capacitance on an open-collector line (default 200)")
    parser.add_argument("--crossing", type=float, default=5.0, metavar="NS",
                        help="delay of each backplane or ribbon crossing (default 5)")
    parser.add_argument("--driver-slack", type=float, default=0.0, metavar="NS",
                        help="delay added to every line driver's maximum (default 0)")
    parser.add_argument("--global-fraction", type=float, default=0.7, metavar="G",
                        help="share of each part's spread that is common to every part (default 0.7; "
                             "1 makes the statistical figure the stacked maximum)")
    parser.add_argument("--all", action="store_true", help="list every path in the Tightest table")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    configure(args.oc_load, args.crossing, args.driver_slack, args.global_fraction)
    weak, stored = args.weak_pullup, args.strobes_from_store
    rows, taa = budget(PULL_WEAK if weak else PULL_STRONG, not stored)
    rows += edge_checks()
    worst, worst_stat = {}, {}
    for r in rows:
        key = (r.context, r.ts, r.path)
        if key not in worst or r.margin < worst[key].margin:
            worst[key] = r
        worst_stat[key] = min(worst_stat.get(key, r.stat_margin), r.stat_margin)
    ordered = sorted(worst.values(), key=lambda r: r.margin)

    def sm(r):
        """The worst statistical margin of `r`'s path."""
        return worst_stat[(r.context, r.ts, r.path)]

    over = [r for r in ordered if r.margin < -EPS]
    failing = [r for r in over if sm(r) < -EPS]

    print("model: approved changes;", "weak" if weak else "strong", "pull-up;",
          ("strobes from the control store" if stored else "strobes decoded") +
          f"; {args.oc_load:g} pF open collector, {args.crossing:g} ns crossing, "
          f"{args.driver_slack:g} ns driver slack; global fraction {args.global_fraction:g}")
    print(f"{len(rows)} checks, {len(worst)} distinct paths, {len(failing)} failing "
          f"({len(over)} over the stacked maximum, {len(over) - len(failing)} of them passing statistically)\n")
    print("| Context | TS | Setup limit | Worst path | Arrives | As drawn | Margin | Statistical |")
    print("|---|---:|---:|---|---:|---:|---:|---:|")
    done = set()
    table = []
    for r in ordered:
        if r.context != "edges" and (r.context, r.ts) not in done:
            done.add((r.context, r.ts))
            table.append(r)
    order = list(CONTEXTS)
    for r in sorted(table, key=lambda r: (order.index(r.context), r.ts)):
        print(f"| {r.context} | {r.ts} | {wc(r.due):.1f} | {r.path} | {wc(r.need):.1f} | {drawn(r.need):.1f} "
              f"| {r.margin + 0.0:.1f} | {sm(r):.1f} |")
    print("\n| Between edges | Available | Required | As drawn | Margin | Statistical |")
    print("|---|---:|---:|---:|---:|---:|")
    for r in ordered:
        if r.context == "edges":
            st = f"{sm(r):.1f}" if r.statistical else "—"
            dr = f"{drawn(r.need):.1f}" if isinstance(r.need, Delay) else "—"
            print(f"| {r.path} | {wc(r.due):.1f} | {wc(r.need):.1f} | {dr} | {r.margin + 0.0:.1f} | {st} |")
    count = len(ordered) if args.all else 22
    print("\n| Tightest | TS | Path | Margin | Statistical |")
    print("|---|---:|---|---:|---:|")
    for r in ordered[:count]:
        print(f"| {r.context} | {r.ts} | {r.path} | {r.margin + 0.0:.1f} | {sm(r):.1f} |")
    if over:
        print("\n| Over the stacked maximum | TS | Path | Margin | Statistical | Result |")
        print("|---|---:|---|---:|---:|---|")
        for r in over:
            result = "fails" if sm(r) < -EPS else "passes statistically"
            print(f"| {r.context} | {r.ts} | {r.path} | {r.margin:.2f} | {sm(r):.2f} | {result} |")
    limit = min(taa)
    print(f"\nMain-memory access time limit: {limit[0]:.1f} ns ({limit[1]} TS{limit[2]}).")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
