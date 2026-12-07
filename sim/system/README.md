# System Harness

## 1. Purpose

Joins the [CPU simulator](../cpu/README.md) and the [memory model](../memory/README.md) into a machine and drives it as an operator would. Importing `pdp8_system` puts both packages on the import path; no install step is needed.

## 2. Machine

`pdp8_system.machine.Machine` powers on a CPU with fresh memory and offers console helpers. Each helper sets the front-panel switches and presses one console key, so every operation runs through the console microcode:

| Helper | Console operation |
|---|---|
| `load_address(address, instruction_field, data_field)` | LOAD ADDRESS |
| `deposit(value)`, `deposit_block(address, values, instruction_field)` | DEPOSIT |
| `examine()` | EXAMINE; returns MB |
| `start()`, `cont()`, `clear()` | START, CONTINUE, CLEAR |
| `run(max_ts)` | steps timing states until the processor halts |

With `keep_trace=True`, every TS and console transaction is recorded in `trace`, with both control-store addresses, the decoded words, and the committed loads and memory operations.

The control store is loaded and validated once per process (`load_store`).

## 3. Command Line

```text
python sim/system/src/run_sim.py --check
```

Validates the images, the packing description, and the field encodings, then deposits and examines a HLT instruction and runs it from START. Exits 0 on success.

## 4. Lock-Step Comparison

`pdp8_system.lockstep.Lockstep` runs a machine beside the [reference model](../reference/README.md). After every instruction, and after every interrupt entry, both must agree on AC, L, MQ, PC, IF, DF, IE, the memory words written, whether the processor halted, whether an interrupt was recognized at that boundary, the simulated time elapsed, and each controller's state. The reference model times each major state from [Timing Architecture §5.1](../../docs/09-timing/02-timing-architecture.md#51-structure) itself, so the elapsed-time comparison checks the simulator's timing ROM image against the document. A controller's state includes a running count and CRC-32 of what it has printed, punched, or written to a pack, so its output is compared at every step without comparing whole lists. The first difference raises `Divergence`, naming the step, the instruction (field, address, word, and mnemonic), and, for each differing register, the major state and TP at which the simulator committed it.

A boundary in the simulator is the TP4 that completes an instruction, or the TP4 of an INTERRUPT or DMA major state. `int_req` supplies the interrupt request for each step, held constant within it. The reference model serves DMA one word per step between instructions; with a `DmaArbiter` attached (`Machine(devices=[master], dma=DmaArbiter([master]))`), both models must also agree on each DMA cycle's memory write, the test master's state, and the arbiter's selection and burst count. Single Step and Single Instruction are outside the comparison.

`reference_from(machine)` builds a reference model from the machine's current state, so a comparison can start at any instruction boundary; `reference_from(machine, timing)` gives the reference model another timing table, for a run that deliberately uses one.

## 5. Paper Tapes and Controllers

`pdp8_system.papertape` reads DEC BIN-format tapes (leader, field settings, origins, data words, rubouts, checksum) and `load_tape(machine, tape)` loads one through console LOAD ADDRESS and DEPOSIT, refusing a tape whose checksum does not match.

`Machine(devices=[KL8E()])` attaches [I/O controller models](../io/README.md), such as `KL8E`, `PC8E`, and `RK8E`; a DMA controller also needs an arbiter (`Machine(devices=[rk], dma=DmaArbiter([rk]))`). `Machine.boot_rk8e()` toggles in DEC's RK8E bootstrap at 0023 and starts it, as an operator boots OS/8. `Machine.core_residue(seed)` gives every memory word an arbitrary defined value before a program is loaded, standing in for what core memory retained from earlier use: core keeps its contents through power-on and CLEAR, and some diagnostics read words they never load. It also gives the interrupt save field IB an arbitrary value, since nothing initializes IB before the first interrupt and GTF reports it (D0BB runs GTF before any interrupt and masks those bits). A program that does not depend on leftover contents must give the same result for every seed. Without it, memory stays UNDEFINED.

## 6. Testing

```text
python -m unittest discover -s sim/system/tests -p "test_*.py"
```

`test_instructions.py` is the milestone M1 suite. Each program is placed with DEPOSIT and started with START or CONTINUE, and its expected results are derived from the ISA and interrupt documentation, citing the section each test checks:

| Area | Covered |
|---|---|
| Operate | every instruction 7000–7777 from five starting states |
| Memory reference | AND, TAD (carry into L), ISZ, DCA, JMS, JMP; direct, indirect, zero page, current page at a page's last word; autoindex in fields 0 and 1; PC wrap |
| Memory extension | CDF, CIF, CDF CIF, RDF, RIF; DF for indirect AND/TAD/ISZ/DCA operands; IF for JMP and JMS targets |
| Processor IOTs | ION, IOF, SKON, SRQ, GTF, RTF, SGT, CAF (no interrupt at CAF completion); external IOT with no device |
| Interrupts | ION delay, entry from non-zero fields, CIF inhibit window, RIB, RMF and `JMP I 0` return |
| Run control | HLT and CONTINUE, Single Step through DEFER, Single Instruction, STOP |

`test_lockstep.py` is the milestone M2 suite: the M1 programs and an interrupt-service program compared after every instruction; seeded random runs over all eight fields from random processor states, with memory biased toward the processor and memory-extension IOTs, checked for coverage of interrupts, field changes, and every processor IOT; and two checks that a divergence is detected and reported with its instruction and TP.

`test_papertape.py` checks the loader against every tape in `sim/test_programs`: checksums, the octal dumps, and the D0AB, DHPCA, and DHRKA listings. `test_kl8e.py` runs the KL8E through the external-IOT microcode in lock-step with the reference model's KL8E, including a character sent and received through the loop-back jumper, two characters read through the paper-tape reader, two keys typed after a prompt, and a printed character read back through the punch-to-reader loop. `test_pc8e.py` runs the PC8E the same way: a tape copied to the punch with RFC, RRB, and PLS, and with RRB RFC and PPC, then with the reader's and punch's own timing, a second PLS replacing a character before it is punched, characters read back through the punch-to-reader loop, an interrupt-driven read, and CAF cancelling both. `test_rk8e.py` runs the RK8E the same way, with its DMA through the arbiter: DEC's two-instruction bootstrap, a write read back on the last sector, half-block transfers, the Current Address wrapping in its field and cleared by DCLC, absent drives, seek-only and recalibration with Done on seek done, DEC's busy errors, write protect, and interrupts, one of them from an error that DLAG commits at TP4. `test_os8.py` boots OS/8 from the RK05 pack in `sim/test_programs/os8` and runs DIR SYS: in lock-step; it runs with the full passes (`PDP8_FULL_PASSES`), about 3 minutes under PyPy. `test_dma.py` (milestone M7) runs DMA through the control store in lock-step: bursts and the one-instruction fairness gap, DMA reads and writes visible to the program, fixed non-preemptive priority, interrupt precedence over DMA, CAF canceling a sampled request, no DMA after a halt, and random programs with two masters doing random transfers in all fields. `test_maindec.py` is the MAINDEC suite (milestones M3 and M4). D0AB and D0BB run for two passes each in lock-step, plus D0BB's end-of-pass bell. D2AB PRG2 routine 4 runs with the paper-tape reader to its routine-end halt, and D2AB PRG10 and MAINDEC-08-DHPCA PRG2 (the PC8E reading at full speed) for a bounded 150,000 instructions; DHPCA's tapes and punched-tape checks are checked too. DHRKC runs in accept mode for a bounded 200,000 instructions and must write at least one sector. `test_d2ab_tapes.py` (`PDP8_LONG_TESTS`) checks the reader's tape against what D2AB PRG12 punches, and that D2AB PRG10 finds a wrong character on it and D2AB PRG5 one in its punched tape. `test_dhrkc_pass.py` (`PDP8_LONG_TESTS`, about 17 minutes under PyPy) runs a whole DHRKC accept-mode pass on the reference model and checks its report: no hard or soft errors. The random and specialized tests D0CC to D0JC are long (D0DB to D0JC take about 1.2 to 4.7 million instructions per pass, and D0CC's fast test types its end message after about 0.74 million), so each runs for a bounded 25,000 instructions in lock-step under two core residues, with no error halt and no error printout allowed. The suite takes about 4 minutes.

`pdp8_system.maindec` holds how each diagnostic is operated and judged, taken from its write-up (`maindec.catalog`), and runs and judges it (`maindec.harness`): the switch settings and deposits, the progress characters (each marks a completed pass, except D1FB's `5`, which marks about five minutes of run time), and the start-up characters and line breaks to ignore. Any halt is an error halt, and any other printed text is an error printout (D0CC prints only before an error halt, so only its halts count). D2AB PRG2, PRG3, and PRG10 run with the binary count pattern tape in the [paper-tape reader](../io/README.md#6-paper-tape-reader) (`reader_tape`), at 110 baud. `maindec.d2ab_routine(program, routine)` gives one routine of a D2AB program, judged at its routine-end halt (`d2ab-prg2-r4`, `d2ab-prg2-r5`). D2AB PRG10 runs until stopped and reads its options at any time: the harness sets them once the reader has started its first character (`running_switches`), sets SR0 after 768 characters (`stop_reads`), and passes the run at the error count halt with AC = 0 (`count_halts`). `d2ab-prg10` reads with random stalls between characters and `d2ab-prg10-fast` at full speed. D2AB PRG6 and PRG11 are typed from a script through the [keyboard](../io/README.md#7-keyboard) (`keys`), and SR is set when a prompt prints (`sr_steps`). The user's check of their printout is the run's `expected` texts, which must print in order (`maindec.InOrder`); PRG11, which has no halts, ends when the last of them prints (`expected_ends`). D2AB PRG4's printer patterns are checked against write-up §8.5 the same way. D2AB PRG5 and PRG7 run with the punched tape fed back into the reader (`punch_loop`, the [punch-to-reader loop](../io/README.md#6-paper-tape-reader)); PRG5, which runs until stopped, passes once both its data blocks have been punched, read, and checked (`pass_punched`). D2AB PRG1 runs with the KL8E's output jumpered to its input (`loopback`, the [loop-back jumper](../io/README.md#5-loop-back-jumper)), at 1200 baud (`d2ab-prg1`) and at 110 baud (`d2ab-prg1-110`). MAINDEC-08-DHPCA runs with a timed [PC8E](../io/README.md#8-pc8e) (`pc8e_tape`, `pc8e_loop`): `dhpca-prg0` to `dhpca-prg15`, with `-fast` for full speed where the program has random stalls. Its programs that run until stopped pass after a set simulated time with no error printout (`pass_seconds`); PRG13 and PRG14 have SR0 set and cleared at 30 s and 60 s (`sr_at`) and must type the PC04's 300 and 50 characters a second. What PRG1, PRG3, PRG5, PRG11, and PRG12 punch is checked against the write-up and the test tapes (`punched_check`). Its test tapes are not in the archive, so `maindec` holds them as its own programs punch them (`DHPCA_PATTERN`, `DHPCA_D2G4`, `DHPCA_ALL_ZEROS`, `DHPCA_ONES_AND_ZEROS`), and PRG6 reads the tape PRG5 punches on the reference model (`maindec.punched_by`). PRG7 runs through the PC8E's [punch-to-reader loop](../io/README.md#8-pc8e) (`pc8e_punch_loop`). MAINDEC-08-DHRKC runs with an [RK8E](../io/README.md#9-rk8e) and its DMA arbiter (`rk8e_drives`, each drive a blank pack): accept mode on drive 0, its questions answered from a script with the console at 9600 baud, and its prompts judged as information lines. It passes after a set simulated time with no error printout: 10 s (`dhrkc`) or 120 s (`dhrkc-long`). `Outcome.sectors_written` counts the sectors the drives wrote. `maindec.run(name, max_steps, seed, lockstep, stop_after_markers)` runs one program and returns an `Outcome`. Pass `lockstep=False` to run the simulator alone.

The simulator uses only the standard library, so it also runs unchanged under PyPy (tested with PyPy 3.12 v8.0.1), and every suite passes there. PyPy is 4 to 10 times faster: about 19,000 instructions per second in lock-step against 4,700 under CPython, and a D0DB full pass in lock-step takes 72 seconds instead of 754. Run long passes with it, for example `pypy3 -m unittest test_maindec` from `sim/system/tests` (32 seconds instead of about 4 minutes). Observed pass lengths (instructions to the first pass marker): D0DB 1.22 million, D0GC 2.45 million, D0EB 2.83 million, D0FC 3.26 million, D0HC 3.62 million, D0IB 3.70 million, D0JC 4.65 million.
