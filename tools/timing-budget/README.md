# Timing Budget

## 1. Purpose

Computes the timing of every timing state of the control design, at the stacked maximum and statistically, against the limits of [Timing Architecture §11.4](../../docs/09-timing/02-timing-architecture.md#114-timing-budget), and reports every path's margin.

No timing margin should be quoted from a hand-picked path: run this tool. Hand-picked paths were wrong repeatedly while the timing was being designed.

---

## 2. Scope

The path list is derived from the artifacts, not chosen:

- every micro-operation of every execution case, in its TS
- every encoded control field, at its consumer, in every TS
- every overlay and sequencer address input of the packed control store
- what changes at the start of each TS: exactly what the previous TP can commit

An unknown micro-operation, control field, or address input is an error, so a new one cannot be left out of the budget silently.

It models the timing the documents define: the TS lengths and TP widths of [Timing Architecture §5.1](../../docs/09-timing/02-timing-architecture.md#51-structure), the two register ranks (§7.6), the SRAM-shadowed control store ([Control Store Organization §8](../../docs/04-control/08-control-store-organization.md#8-device-summary)), and the physical limits of §11.4. Device delays are datasheet maxima over temperature at 50 pF, and minima where a race needs one. Each path is computed twice: at the stacked maximum, the target, and statistically (section 7.1).

---

## 3. Prerequisites

Python 3.10 or later, standard library only, and a pipeline run, so that `build/simulation_outputs/rom-generation/` holds the packer and extractor outputs:

```text
python tools/rom-generation/pipeline/src/run_pipeline.py --dry-run
```

---

## 4. Command Line

```text
python -I -X utf8 tools/timing-budget/src/timing_budget.py [--weak-pullup] [--strobes-from-store]
    [--oc-load PF] [--crossing NS] [--driver-slack NS] [--global-fraction G] [--all]
```

| Option | Effect |
|---|---|
| `--weak-pullup` | model a weak (4.7 kΩ) `/INT_REQ` pull-up instead of the strong one the design requires |
| `--strobes-from-store` | model `/INITIALIZE`, `/RD`, and the MDB drive taken from the control store instead of decoded and qualified |
| `--oc-load PF` | capacitance on an open-collector line (default 200) |
| `--crossing NS` | delay of each backplane or ribbon crossing (default 5) |
| `--driver-slack NS` | delay added to every line driver's maximum: the bus and backplane buffers, 3-state enables, the control-word fan-out buffer, open-collector drivers, and the memory level translators (default 0) |
| `--global-fraction G` | the share of each part's spread that is common to every part (default 0.7; section 7.1). 1 makes the statistical figure the stacked maximum |
| `--all` | list every path in the "Tightest" table, not only the 22 tightest |

The first two options each remove one correction that the budget shows to be needed. Both make paths fail. The next three make an assumption worse, for the sensitivity check (section 9).

---

## 5. Inputs and Outputs

- **Inputs:** `rom/microcode/` (execution definitions, symbolic control words, control-word schema) and, under `build/`, the control-store packing and the extracted micro-operations.
- **Output**, as Markdown tables on standard output:
  - the model and the number of checks, distinct paths, and failing paths, with how many are over the stacked maximum and how many of those pass statistically
  - for each context and TS: its setup limit, worst path, arrival, margin, and statistical margin
  - the checks between clock edges (two-rank setup and hold, the write pulse, DB turnaround), with a statistical margin for the setup checks only
  - the tightest paths
  - every path over the stacked maximum, and whether it passes statistically
  - the main-memory access time limit, at the stacked maximum
- **Exit status:** 0 when every path passes, 1 when any path fails: over its stacked maximum and, where allowed, over its statistical figure too. A missing input raises an error.

---

## 6. Tests

```text
python -m unittest discover -s tools/timing-budget/tests -p "test_*.py"
```

The tests run the budget on the repository's artifacts: the design must pass, a 10 ns crossing must still pass (statistically, for the paths over the stacked maximum), and `--weak-pullup` and the three sensitivity assumptions together must fail. They also check the statistical model: a single part is at its maximum, the same part type twice adds linearly, the statistical figure never exceeds the stacked maximum, a global fraction of 1 gives the stacked maximum, and hold, pulse, and turnaround checks use the stacked figures. They are skipped when `build/` has no pipeline output. `sim/run_all_tests.py` runs them with the other tool tests.

---

## 7. Device Figures

The budget uses these figures, defined at the top of `timing_budget.py`. Logic figures are datasheet maxima (and minima where named) over −40 to 85 °C, CL = 50 pF, VCC 4.5 to 5.5 V, from TI datasheets unless noted. The spread column feeds the statistical figure only (section 7.1).

| Function | Part | Status | Figure (ns) | Spread (ns) |
|---|---|---|---|---|
| TS & TP flip-flops, clock to Q / setup / hold | 74F74 | as drawn, U37 | 7.8 rising, 9.2 falling; rising min 3.0, falling min 3.6 / 3.0 / 1.0 | 2.9 rising (typ 4.9), 3.4 falling (typ 5.8) / — / — |
| `CW_VALID` and `DB_VALID` flip-flops, J setup / hold | 74ACT109 | as drawn, U39 | 4.8 / 0 | — |
| Step counter and console counter, clock to Q | 74ACT161 | as drawn, U41 and U47 | 15.0 (min 4.2) | 5.4 (CD74: 4.2 to 15.0) |
| TS code counter, clock to Q | 74F161A | as drawn, U42 | 11.0 | 3.9 (typ 7.1) |
| Step compare | 74F521 | as drawn, U45 | 11.0 (min 2.7) | 4.4 (typ 6.6) |
| Step decode / TS decode | 74ACT138 / 74ACT238 | as drawn, U44 / U43 | 10.9 (min 3.1) / 14.2 | 3.9 / 5.1 (CD74: 3.1 to 10.9, 4.0 to 14.2) |
| Fast NAND, 2- and 3-input | 74F00, F10 | as drawn, U38, U36 | 6.0 (min 1.0) | 2.7 (typ 3.3) |
| Fast OR | 74F32 | as drawn, U35 | 6.6 (min 2.2) | 2.8 (typ 3.8) |
| 3-input AND | 74ACT11 | as drawn, U46 | 10.5 (min 1.0) | 4.5 (typ 6) |
| Inverter | 74ACT04 | as drawn, U32 | 8.5 (min 2.4) | 3.05 (CD74: 2.4 to 8.5) |
| Control-store address mux, data to Y | 74ACT157 | as drawn | 8.6 | 3.05 (CD74: 2.5 to 8.6) |
| Control-store SRAM, address access | AS7C256C-15 (Alliance Memory) | as drawn | 15 | — (memory access) |
| Control-word fan-out buffer | 74ACT541 | as drawn | 7.5 | 2.7 (CD74: 2.1 to 7.5) |
| Register, clock to Q / setup | 74ACT574 | anticipated | 10.2 (min 2.9) / 2.5 | 3.65 (CD74: 2.9 to 10.2) / — |
| Clock-enable setup | 74F377A | anticipated | 4.5 | — |
| Buffer, also the backplane driver | 74ACT244 | anticipated | 10 (min 1.5) | 3.0 (typ 7) |
| Remote clock receiver | 74ACT14 | anticipated | 13.2 (min 2.4) | 4.75 (CD74: 3.7 to 13.2 rising, 2.4 to 8.6 falling) |
| Bus receiver / 3-state enable | not chosen | anticipated | 9 / 12.5 | — |
| AND, OR / XOR | 74ACT08, 32 / 86 | anticipated | 11.7 / 10.5 | 3.5 (SN74ACT32 typ 6.5; CD74ACT08 3.3 to 11.7) / 2.0 (typ 8.5) |
| Fast gate (the 11a decode) | 74F11, F32 | anticipated | 6.6 | 2.8 (typ 3.8) |
| 2:1 mux, data / select | 74ACT157 | anticipated | 8.6 / 13.2 | 3.05 / 4.7 (CD74: 2.5 to 8.6, 3.8 to 13.2) |
| 4:1 mux, data / select | 74ACT153 | anticipated | 8.2 / 8.8 | 2.1 / 2.2 (typ 6.1, 6.6) |
| 8:1 mux, data / select | 74ACT151 | anticipated | 15.4 / 19.6 | 5.5 / 7.0 (CD74: 4.4 to 15.4, 5.6 to 19.6) |
| Decoders and comparators off this board | 74ACT138, 74F521 | anticipated | 10.9 / 11.0 | 3.9 / 4.4 |
| 12-bit adder | three 74F283 | anticipated | 27.5 | 3.2, 3.2, 3.9: three packages (typ 5.3 carry, 6.6 sum) |
| 12-bit zero detect | NOR tree | anticipated, allowance | 30 | — |
| Level translator, at 3.3 V / enable | 74LVC245A | anticipated | 6.3 / 8.5 | 2.5 (typ 3.8) / 4.1 (typ 4.4) |
| Write gate | 74LVC32 | anticipated | 1.0 to 3.8 | — (pulse-width check only) |
| Open-collector driver, rising | 74F38 | anticipated | 13 | 3.4 (typ 9.6) |
| Open-collector line | 200 pF, pulled up by 220 Ω | anticipated | RC rise from 0.4 to 2.0 V | — |
| Main memory | Everspin MR256A08B (3.3 V MRAM) | anticipated | access 35, output enable 15, write pulse 15, address valid to end of write 18, data valid to end of write 10, address hold 12 | — (memory access) |
| Allowances, not datasheet figures | two-level DMA priority encoder / `FP_CMD` encoder | anticipated, allowance | 45 / 20 | — |
| Wiring | each backplane or ribbon crossing | anticipated | 5 | — |

- **As drawn:** the part is in the timing and control schematic, with the figures of the datasheet its symbol links. In `timing_budget.py` these are made with `as_drawn()`, under the heading "as drawn".
- **Anticipated:** the part is on a board not yet drawn, is not yet chosen, or is an allowance. Its figures are those of the datasheet of the part the design expects. Where the same part type is also drawn on this board, its symbol's datasheet is used.
- The budget output's **As drawn** column gives how much of each arrival, in ns along the path latest at the stacked maximum, comes from parts as drawn. The rest is anticipated parts, wires, setup times, and fixed figures.

- The 74F parts (74F00, F10, F32, F74, F161A, F521) are specified for 0 to 70 °C only, so their figures are over that range.
- The TS & TP generator figures follow the schematic as drawn: the step counter U41 and console counter U47 feed U44 ('138), U45 (F521), U38, U35 and U36 (F00, F32, F10), and U46 and U32 (ACT11, ACT04), into U37 and U39. The TS code register U42 (74F161A) is clocked by the TP flip-flop's /Q, so `TS_CODE` is that flip-flop's clock to /Q plus the counter's clock to Q: 18.8 ns. Clock skew between the outputs of the TCLK buffer U1 is not modeled.
- The AS7C256C-15 is specified for 0 to 70 °C only, and into 30 pF plus one TTL load, lighter than the 50 pF used for logic. A control-word bit that fans out to several boards goes through the fan-out buffer.
- In normal running the control-store SRAMs have `/CE` and `/OE` asserted and `/WE` deasserted, so their address access time applies.
- The main memory is a 3.3 V part, so its address, data, and strobes pass through the level translators ([Memory Timing §10](../../docs/06-memory/04-memory-timing.md#10-technology-timing-requirements)).
- The spread is always the datasheet's, so a figure padded above its datasheet keeps its padding in the statistical figure too.

### 7.1 Statistical Figure

Each path is computed twice:

- **Stacked maximum:** every part at its maximum. This is the target.
- **Statistical:** each part's spread is its datasheet maximum minus its typical, or minus the midpoint of its minimum and maximum where the datasheet gives no typical (the CD74ACT parts). The spread is split into a global share G (temperature and supply, the same for every part) and a random share 1 − G (process, independent between packages):

  statistical = Σ nominal + G · Σ spread + (1 − G) · √(Σ spread²)

  with nominal = maximum − spread. The square root is over packages: parts of the same type in one path count as one package, whose spreads add before squaring. This is exact for gates in one package and conservative for separate packages of one type. A part alone, or one part type alone, is at its maximum. G is 0.7 by default (`--global-fraction`), about 20 % of each spread back for every package after the first.

Where paths join, the statistical figure follows the path that is latest statistically, which need not be the path latest at the stacked maximum.

Only chip propagation delays have a spread. Wires, the RC rise of an open-collector line, setup and hold times, memory access times, allowances, and parts not yet chosen (the bus receiver and 3-state enable) are fixed. Driver slack is added as a fixed delay.

A setup path that misses its stacked maximum passes if its statistical figure fits: a setup miss can be cured by a slower TCLK. Hold, write-pulse width, and DB turnaround checks must meet their stacked figures, as must the main-memory access time limit.

### 7.2 Changes of 2026-12-27

Four figures were brought into line with the datasheets the schematic symbols link:

| Figure | Was | Now | Source |
|---|---|---|---|
| Register clock to Q (`CQ`, `CQ_MIN`) | 12 (min 2) | 10.2 (min 2.9) | CD74ACT574 |
| AND, OR (`GATE`) | 10 | 11.7 | CD74ACT08 |
| Remote clock receiver (`SCHMITT`, `SCHMITT_MIN`) | 12.5 (min 1.5) | 13.2 (min 2.4) | CD74ACT14 |
| 4:1 mux, data / select (`D153`, `S153`) | 16.4 / 20.0 | 8.2 / 8.8 | SN74ACT153 |

Two allowances were replaced by the parts as drawn: the control-store address buffer (`SHADOW`, 9) by the 74ACT157 address mux (8.6), and the control-word fan-out buffer (`CW_BUF`, 9) by the 74ACT541 (7.5).

---

## 8. Result

Generated 2026-12-27 from the artifacts at that date, by the command in section 4 with no options. Rerun it after any change to the control store, the timing, or a device figure.

- **Model:** strong pull-up, strobes decoded, 200 pF open collector, 5 ns per crossing, no driver slack, global fraction 0.7.
- **Result:** 2,557 checks over 804 distinct paths, **0 failing**, and none over the stacked maximum.
- **Main-memory access time limit: 191.3 ns** (CONSOLE TS1).

Worst path in each TS (ns from the TS boundary, at the stacked maximum; As drawn is the part of the arrival from parts as drawn; the statistical margin is that path's):

| Context | TS | Setup limit | Worst path | Arrives | As drawn | Margin | Statistical |
|---|---:|---:|---|---:|---:|---:|---:|
| FETCH | 1 | 204.5 | sequencer MS_NEXT | 189.5 | 40.3 | 15.0 | 22.0 |
| FETCH | 2 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| FETCH | 3 | 152.9 | MDB_SRC settled at CW_VALID | 117.9 | 38.9 | 35.0 | 40.9 |
| FETCH | 4 | 204.5 | sequencer MS_NEXT | 189.5 | 40.3 | 15.0 | 22.0 |
| DEFER | 1 | 204.5 | sequencer MS_NEXT | 189.5 | 40.3 | 15.0 | 22.0 |
| DEFER | 2 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DEFER | 3 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DEFER | 4 | 204.5 | sequencer MS_NEXT | 189.5 | 40.3 | 15.0 | 22.0 |
| DEFER auto | 1 | 152.9 | MDB_SRC settled at CW_VALID | 105.9 | 38.9 | 47.0 | 52.8 |
| DEFER auto | 2 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DEFER auto | 3 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DEFER auto | 4 | 253.6 | write: data | 204.7 | 0.0 | 48.9 | 50.1 |
| EXECUTE | 1 | 152.9 | MDB_SRC settled at CW_VALID | 124.9 | 38.9 | 28.0 | 32.8 |
| EXECUTE | 2 | 152.9 | MDB_SRC settled at CW_VALID | 92.4 | 38.9 | 60.5 | 64.9 |
| EXECUTE | 3 | 254.5 | DB_READ_TO_AC | 213.7 | 0.0 | 40.8 | 43.8 |
| EXECUTE | 4 | 152.9 | MDB_SRC settled at CW_VALID | 124.9 | 38.9 | 28.0 | 32.8 |
| INTERRUPT | 1 | 152.9 | MDB_SRC settled at CW_VALID | 105.9 | 38.9 | 47.0 | 52.8 |
| INTERRUPT | 2 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| INTERRUPT | 3 | 253.6 | write: data | 204.7 | 0.0 | 48.9 | 50.1 |
| INTERRUPT | 4 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DMA | 1 | 152.9 | MDB_SRC settled at CW_VALID | 105.9 | 38.9 | 47.0 | 52.8 |
| DMA | 2 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DMA | 3 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| DMA | 4 | 152.9 | MDB_SRC settled at CW_VALID | 91.8 | 38.9 | 61.1 | 65.5 |
| CONSOLE | 1 | 152.9 | MDB_SRC settled at CW_VALID | 105.9 | 38.9 | 47.0 | 52.8 |

| Between edges | Available | Required | As drawn | Margin | Statistical |
|---|---:|---:|---:|---:|---:|
| TP and write-pulse D, hold | 7.2 | 1.0 | — | 6.2 | — |
| CW_VALID and DB_VALID J, hold | 8.3 | 0.0 | — | 8.3 | — |
| TP and write-pulse D, from the step count | 50.0 | 41.6 | 38.6 | 8.4 | 10.6 |
| write pulse at an MRAM | 24.0 | 15.0 | — | 9.0 | — |
| TP and write-pulse D, from the console count | 50.0 | 40.5 | 37.5 | 9.5 | 11.7 |
| CW_VALID J, from the console count | 50.0 | 40.3 | 35.5 | 9.7 | 11.7 |
| DB_VALID J, from the step count | 50.0 | 39.2 | 34.4 | 10.8 | 12.3 |
| CW_VALID J, from the step count | 50.0 | 36.7 | 31.9 | 13.3 | 14.7 |
| controller r1 to r2 setup | 57.5 | 43.7 | 7.8 | 13.8 | 15.9 |
| controller capture hold | 55.9 | 41.0 | 7.8 | 14.9 | — |
| r1 to r2, through the 11a decode | 54.5 | 37.1 | 7.8 | 17.4 | 19.2 |
| write: address hold at an MRAM | 29.7 | 12.0 | — | 17.7 | — |
| r1 to r2 setup | 54.5 | 30.5 | 7.8 | 24.0 | 25.2 |
| write: data hold | 25.8 | 0.0 | — | 25.8 | — |
| DB turnaround: controller off before CPU on | 104.9 | 75.1 | 0.0 | 29.8 | — |
| CPU capture hold | 52.9 | 22.8 | 7.8 | 30.1 | — |
| DB turnaround: CPU off before controller on | 121.9 | 39.4 | 0.0 | 82.5 | — |

The tool also lists the 22 tightest paths; run it to see them.

The main-memory access time limit is the slowest address access a memory device could have and still meet every read: the tightest read is CONSOLE TS1. The MR256A08B's 35 ns is well inside it.

---

## 9. Sensitivity

Each assumption made worse, rerun with the options of section 4:

| Assumption made worse | Options | Over the stacked maximum | Failing | Tightest, stacked / statistical (ns) |
|---|---|---:|---:|---:|
| 300 pF on open-collector lines | `--oc-load 300` | 0 | 0 | 5.5 / 12.6 |
| 10 ns for each crossing | `--crossing 10` | 16 | 0 | −0.02 / 7.0 |
| 2 ns more on every line driver | `--driver-slack 2` | 0 | 0 | 5.0 / 5.0 |
| all three together | `--oc-load 300 --crossing 10 --driver-slack 2` | 18 | 18 | −15.5 / −8.4 |

The tightest path of the third row is the write-pulse check, which has no statistical figure.

300 pF and 2 ns of driver slack each still fit. A 10 ns crossing puts the sequencer paths of FETCH and DEFER TS1 and TS4 0.02 ns over their stacked maximum; they pass statistically with 7.0 ns to spare. Crossings up to 12 ns pass statistically; at 13 ns they fail. All three together fail, at the stacked maximum and statistically, by 8.4 ns. The design therefore relies on the physical limits of [Timing Architecture §11.4](../../docs/09-timing/02-timing-architecture.md#114-timing-budget): 5 ns per crossing, 200 pF on an open-collector line, and 50 pF per output.

---

## 10. Not Covered

- ringing, crosstalk, and ground bounce
- the panel input register's settling, and the console-command synchronizers
- the shadow copy and the power-on sequence
- the front-panel display paths
- the two priority encoders, which are allowances (section 7)
