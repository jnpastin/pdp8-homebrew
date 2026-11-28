# Timing Budget

## 1. Purpose

Computes the worst-case timing of every timing state of the v2 control design, against the limits of [Timing Architecture §11.4](../../docs/09-timing/02-timing-architecture.md#114-timing-budget), and reports every path's margin.

No timing margin should be quoted from a hand-picked path: run this tool. Hand-picked paths were wrong repeatedly while the timing was being designed.

---

## 2. Scope

The path list is derived from the artifacts, not chosen:

- every micro-operation of every execution case, in its TS
- every encoded control field, at its consumer, in every TS
- every overlay and sequencer address input of the packed control store
- what changes at the start of each TS: exactly what the previous TP can commit

An unknown micro-operation, control field, or address input is an error, so a new one cannot be left out of the budget silently.

It models the timing the documents define: the TS lengths and TP widths of [Timing Architecture §5.1](../../docs/09-timing/02-timing-architecture.md#51-structure), the two register ranks (§7.6), the SRAM-shadowed control store ([Control Store Organization §8](../../docs/04-control/08-control-store-organization.md#8-device-summary)), and the physical limits of §11.4. Device delays are datasheet maxima over temperature at 50 pF, and minima where a race needs one.

---

## 3. Prerequisites

Python 3.10 or later, standard library only, and a v2 pipeline run, so that `build/simulation_outputs/rom-generation-v2/` holds the packer and extractor outputs:

```text
python tools/rom-generation/pipeline/src/run_pipeline.py --dry-run --design v2
```

---

## 4. Command Line

```text
python -I -X utf8 tools/timing-budget/src/timing_budget.py [--weak-pullup] [--strobes-from-store]
    [--oc-load PF] [--crossing NS] [--driver-slack NS] [--all]
```

| Option | Effect |
|---|---|
| `--weak-pullup` | model a weak (4.7 kΩ) `/INT_REQ` pull-up instead of the strong one the design requires |
| `--strobes-from-store` | model `/INITIALIZE`, `/RD`, and the MDB drive taken from the control store instead of decoded and qualified |
| `--oc-load PF` | capacitance on an open-collector line (default 200) |
| `--crossing NS` | delay of each backplane or ribbon crossing (default 5) |
| `--driver-slack NS` | delay added to every line driver's maximum: the bus and backplane buffers, 3-state enables, the control-word fan-out buffer, open-collector drivers, and the memory level translators (default 0) |
| `--all` | list every path in the "Tightest" table, not only the 22 tightest |

The first two options each remove one correction that the budget shows to be needed. Both make paths fail. The next three make an assumption worse, for the sensitivity check (section 9).

---

## 5. Inputs and Outputs

- **Inputs:** `rom/microcode/v2/` (execution definitions, symbolic control words, control-word schema) and, under `build/`, the control-store packing and the extracted micro-operations.
- **Output**, as Markdown tables on standard output:
  - the model and the number of checks, distinct paths, and failing paths
  - for each context and TS: its setup limit, worst path, arrival, and margin
  - the checks between clock edges (two-rank setup and hold, the write pulse, DB turnaround)
  - the tightest paths
  - the main-memory access time limit
- **Exit status:** 0 when every path meets its limit, 1 when any path fails. A missing input raises an error.

---

## 6. Tests

```text
python -m unittest discover -s tools/timing-budget/tests -p "test_*.py"
```

The tests run the budget on the repository's artifacts: the design must pass, a 10 ns crossing must still pass, and `--weak-pullup` and the three sensitivity assumptions together must fail. They are skipped when `build/` has no v2 pipeline output. `sim/run_all_tests.py` runs them with the other tool tests.

---

## 7. Device Figures

The budget uses these figures, defined at the top of `timing_budget.py`. Logic figures are datasheet maxima (and minima where named) over −40 to 85 °C, CL = 50 pF, VCC 4.5 to 5.5 V, from TI datasheets unless noted. Typical values are not used.

| Function | Part | Figure (ns) |
|---|---|---|
| Register, clock to Q / setup | 74ACT574 | 12 (min 2) / 2.5 |
| Clock-enable setup | 74F377A | 4.5 |
| Flip-flop, clock to Q | 74ACT74 | 13 max; rising min 4, falling min 3.5, falling max 11.5 |
| TP flip-flop setup | 74F74 | 3.0 |
| Buffer, also the backplane driver | 74ACT244 | 10 (min 1.5) |
| Remote clock receiver | 74ACT14 | 12.5 (min 1.5) |
| Bus receiver / 3-state enable | | 9 / 12.5 |
| AND, OR / XOR | 74ACT08, 32 / 86 | 10 / 10.5 |
| Fast gate | 74F11, F32 | 6.6 |
| 2:1 mux, data / select | 74ACT157 | 8.6 / 13.2 |
| 4:1 mux, data / select | 74ACT153 | 16.4 / 20.0 |
| 8:1 mux, data / select | 74ACT151 | 15.4 / 19.6 |
| 3:8 decoder | 74ACT138 | 10.9 |
| 8-bit comparator | 74F521 | 11.0 |
| 12-bit adder | three 74F283 | 27.5 |
| 12-bit zero detect | NOR tree | 30 |
| Counter, clock to Q | 74ACT163 | 15.2 |
| Control-store SRAM, address access | AS7C256C-15 (Alliance Memory) | 15 |
| SRAM address buffer (shadow copy) / control-word fan-out buffer | | 9 / 9 |
| Level translator, at 3.3 V / enable | 74LVC245A | 6.3 / 8.5 |
| Write gate | 74LVC32 | 1.0 to 3.8 |
| Open-collector driver, rising | 74F38 | 13 |
| Open-collector line | 200 pF, pulled up by 220 Ω | RC rise from 0.4 to 2.0 V |
| Main memory, the reference device | Everspin MR256A08B (3.3 V MRAM) | access 35, output enable 15, write pulse 15, address valid to end of write 18, data valid to end of write 10, address hold 12 |
| Allowances, not datasheet figures | two-level DMA priority encoder / `FP_CMD` encoder | 45 / 20 |
| Wiring | each backplane or ribbon crossing | 5 |

- The AS7C256C-15 is specified for 0 to 70 °C only, and into 30 pF plus one TTL load, lighter than the 50 pF used for logic. A control-word bit that fans out to several boards goes through the fan-out buffer.
- In normal running the control-store SRAMs have `/CE` and `/OE` asserted and `/WE` deasserted, so their address access time applies.
- The main memory is a 3.3 V part, so its address, data, and strobes pass through the level translators ([Memory Timing §10](../../docs/06-memory/04-memory-timing.md#10-technology-timing-requirements)).

---

## 8. Result

Generated 2026-11-27 from the v2 artifacts at that date, by the command in section 4 with no options. Rerun it after any change to the control store, the timing, or a device figure.

- **Model:** strong pull-up, strobes decoded, 200 pF open collector, 5 ns per crossing, no driver slack.
- **Result:** 2,551 checks over 798 distinct paths, **0 failing**.
- **Main-memory access time limit: 168.7 ns** (CONSOLE TS1).

Worst path in each TS (ns from the TS boundary):

| Context | TS | Setup limit | Worst path | Arrives | Margin |
|---|---:|---:|---|---:|---:|
| FETCH | 1 | 205.5 | sequencer MS_NEXT | 188.0 | 17.5 |
| FETCH | 2 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| FETCH | 3 | 152.0 | MDB_SRC settled at CW_VALID | 123.4 | 28.6 |
| FETCH | 4 | 205.5 | sequencer MS_NEXT | 188.0 | 17.5 |
| DEFER | 1 | 205.5 | sequencer MS_NEXT | 188.0 | 17.5 |
| DEFER | 2 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DEFER | 3 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DEFER | 4 | 205.5 | sequencer MS_NEXT | 188.0 | 17.5 |
| DEFER auto | 1 | 152.0 | MDB_SRC settled at CW_VALID | 121.3 | 30.7 |
| DEFER auto | 2 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DEFER auto | 3 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DEFER auto | 4 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| EXECUTE | 1 | 152.0 | MDB_SRC settled at CW_VALID | 140.3 | 11.7 |
| EXECUTE | 2 | 152.0 | MDB_SRC settled at CW_VALID | 112.5 | 39.5 |
| EXECUTE | 3 | 152.0 | MDB_SRC settled at CW_VALID | 112.5 | 39.5 |
| EXECUTE | 4 | 152.0 | MDB_SRC settled at CW_VALID | 140.3 | 11.7 |
| INTERRUPT | 1 | 152.0 | MDB_SRC settled at CW_VALID | 121.3 | 30.7 |
| INTERRUPT | 2 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| INTERRUPT | 3 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| INTERRUPT | 4 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DMA | 1 | 152.0 | MDB_SRC settled at CW_VALID | 121.3 | 30.7 |
| DMA | 2 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DMA | 3 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| DMA | 4 | 152.0 | MDB_SRC settled at CW_VALID | 108.9 | 43.1 |
| CONSOLE | 1 | 152.0 | MDB_SRC settled at CW_VALID | 121.3 | 30.7 |

| Between edges | Available | Required | Margin |
|---|---:|---:|---:|
| controller r1 to r2 setup | 56.5 | 50.0 | 6.5 |
| TP flip-flop, one TSTEP | 50.0 | 42.4 | 7.6 |
| write pulse at an MRAM | 22.7 | 15.0 | 7.7 |
| controller capture hold | 55.0 | 45.5 | 9.5 |
| r1 to r2, through the 11a decode | 55.5 | 44.1 | 11.4 |
| write: address hold at an MRAM | 23.6 | 12.0 | 11.6 |
| r1 to r2 setup | 55.5 | 37.5 | 18.0 |
| write: data hold | 19.7 | 0.0 | 19.7 |
| CPU capture hold | 52.0 | 28.0 | 24.0 |
| DB turnaround: controller off before CPU on | 104.0 | 73.5 | 30.5 |
| DB turnaround: CPU off before controller on | 122.0 | 39.5 | 82.5 |

The tool also lists the 22 tightest paths; run it to see them.

The main-memory access time limit is the slowest address access a memory device could have and still meet every read: the tightest read is CONSOLE TS1. The reference device's 35 ns is well inside it.

---

## 9. Sensitivity

Each assumption made worse, rerun with the options of section 4:

| Assumption made worse | Options | Failing | Tightest (ns) |
|---|---|---:|---:|
| 300 pF on open-collector lines | `--oc-load 300` | 0 | 6.5 |
| 10 ns for each crossing | `--crossing 10` | 0 | 2.5 |
| 2 ns more on every line driver | `--driver-slack 2` | 0 | 3.7 |
| all three together | `--oc-load 300 --crossing 10 --driver-slack 2` | 18 | −13.0 |

Each assumption alone still fits; all three together do not. The design therefore relies on the physical limits of [Timing Architecture §11.4](../../docs/09-timing/02-timing-architecture.md#114-timing-budget): 5 ns per crossing, 200 pF on an open-collector line, and 50 pF per output.

---

## 10. Not Covered

- ringing, crosstalk, and ground bounce
- the panel input register's settling, and the console-command synchronizers
- the shadow copy and the power-on sequence
- the front-panel display paths
- the two priority encoders, which are allowances (section 7)
