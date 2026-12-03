# Handoff: PDP-8 Homebrew

**Your job:** continue the project with the user: a PDP-8/E-compatible computer in discrete logic, documented in `docs/`, with a microcoded control store generated from those documents and a simulator that runs the generated images. This file is where to start. It describes the project as it stands, the decisions not to reopen, the work that comes next, and how to work here.

Read this file first, then [Documentation Conventions](docs/00-overview/97-documentation-conventions.md), before touching anything.

---

## 1. The Project

| Part | Where | What it is |
|---|---|---|
| Design documents | [`docs/`](docs/README.md) | the authority for the machine: ISA, architecture, microarchitecture, control, buses, memory, I/O, interrupts, timing |
| Control store generation | [`tools/rom-generation/`](tools/rom-generation/README.md) | extracts the control specifications from `docs/`, generates and validates the control words, and packs them into verified logical control-store images |
| Maintained artifacts | `rom/microcode/` | the reviewed, promoted outputs of the pipeline; the images are built from them |
| Simulator | [`sim/`](sim/README.md) | runs the packed images one timing state at a time, in lock-step with an instruction-level reference model, and runs DEC MAINDEC-8E diagnostics |
| Timing budget | [`tools/timing-budget/`](tools/timing-budget/README.md) | the worst-case timing of every timing state, from the artifacts |
| Checks | [`tools/doc-checks/`](tools/doc-checks/README.md) | the documentation link check and the JSON artifact comparison |
| Diagrams | `diagrams/` | draw.io and WaveDrom sources with PNG exports, drawn by the user |

The machine matches the PDP-8/E per instruction class:
- OPR and a direct JMP complete in FETCH, and a JMP I in DEFER, as on the 8/E. The other MRIs, and every IOT, complete in EXECUTE; IOT keeping EXECUTE is a deliberate difference ([IOT Execution §3](docs/03-microarchitecture/06-iot-execution.md#3-external-iot-execution-model)).
- FETCH and non-auto-index DEFER are fast states (24 TSTEPs, 1.2 µs); the others are slow (28, 1.4 µs). TSTEP is 50 ns.
- The control store is EEPROM, shadowed into SRAM at power-on, and the machine runs from the SRAM.

There is one control design. Its maintained artifacts are in `rom/microcode/`, and every tool's output goes to `build/simulation_outputs/rom-generation/`; `tools/rom-generation/common/design.py` and `sim/cpu/src/pdp8_cpu/design.py` name those paths.

---

## 2. Start Here

1. **Build and confirm a clean baseline.** `build/` is not committed, so a fresh checkout needs a pipeline dry run before the simulator can load images.

   | Check | Expected |
   |---|---|
   | `run_pipeline.py --dry-run` | "Clean: no warnings, nothing pending" |
   | packed images | 40 datapath bits in 5 devices, a 7-bit sequencer slice, 105,411 verified address checks |
   | `python sim/run_all_tests.py --quick` | "All suites passed": the tool tests, the link check, and the unit suites (cpu 141, memory 3, reference 18, io 72) |
   | system suite under PyPy | 114 tests OK, 8 skipped (the long D2AB timing and tape tests, and the opt-in full passes) |
   | `timing_budget.py` | 2,551 checks, 0 failing; main-memory access limit 168.7 ns |
   | `check_links.py` | 0 bad |

   If anything differs, stop and report it before changing anything.
2. **Read** [`docs/README.md`](docs/README.md) and follow its reading order, then `sim/README.md` and each package README.
3. **Read** [Control Store Organization](docs/04-control/08-control-store-organization.md) and [Timing Architecture](docs/09-timing/02-timing-architecture.md) before any change that touches control or timing.

---

## 3. Settled Decisions

These are the user's decisions. Do not reopen them; check documents and code against them. Each is stated in the docs at the place named.

**Timing** ([Timing Terminology](docs/09-timing/01-terminology.md), [Timing Architecture](docs/09-timing/02-timing-architecture.md)):
- Everything a TSn uses derives from state committed by TP(n−1). Nothing selects or commits during a TS, and a controller's response never depends on DB in the same TS.
- Nothing visible changes during TP. Every register that holds machine state has two ranks: r1 captures at TP's leading edge, r2 publishes as TP ends, together with the TS change. The one decode between the ranks is `MS_EFF_IS_EXECUTE` (CSO §5.1).
- One TP clock from one flip-flop; TSn is a synchronous enable. Never gate a clock from TP and TS.
- TCLK 20 MHz. TS lengths: fast 5/8/6/5, slow 6/8/7/7, console transaction 9. TP is two TSTEPs only where memory can be written (auto-index DEFER TS4, EXECUTE TS3 and TS4, INTERRUPT TS3, DMA TS2, `TP_FP`); `/WR_PULSE` is its first step.
- The DB strobes are decoded from `IOT_TRANSFER` within `DB_VALID`, 100 ns into the TS. `/RD` and the CPU's MDB drive are gated off in an IOT's EXECUTE. `/INITIALIZE` is decoded. There is no I/O wait state.
- Do not propose again: trailing-edge capture, bus-hold latches with single-rank registers, both ranks on one edge, r2 before r1, a memory capture register, or mid-TS validity windows.

**Control and datapath:**
- [Control Model §8.4](docs/04-control/01-control-model.md#84-realizations-outside-the-control-word) lists the only realizations outside the control word: predecode gates, the OPR pass unit, registered `MAPR`, `MS_EFF_IS_EXECUTE`, and `SKIP`, RUN-selected overlays, decoded outputs, and the timing ROM.
- `SKIP` is the one stored decision: a Group 2 OPR's skip, from FETCH TP3 to TP4.
- OPR's functions exist only in the pass unit, selected by IR bits; the ALU has ADD, AND, INC, and CLEAR. `AC_CLEAR` uses `AC_SRC` = ZERO, so an IOT can skip and clear at one TP.
- A field needs a valid value only where its Value Required When condition holds (packer bit sharing).
- A direct JMP loads IF at FETCH TP4 and a JMP I at DEFER TP4, as on the KM8-E. A JMS loads IF at EXECUTE TP1, a documented one-TP difference.

**Console and power-on:**
- The panel input register (STOP, SS, SI, `FP_SR`, `FP_IF`, `FP_DF`) captures at every TP, and at command acceptance while halted. `/INT_REQ` has no extra synchronizer.
- EXAMINE and DEPOSIT load FETCH as the held major state, as START does, so CONTINUE starts a new instruction, as on the 8/E.
- The power-on reset ends by running one console CLEAR transaction.

**I/O and DMA** ([Controller Contract](docs/07-io/04-controller-contract.md), [DMA Arbitration](docs/07-io/06-dma-arbitration.md)):
- An IOT that clears its controller's interrupt condition or enable, or a DMA request, commits the clear by TP3; CAF is the exception.
- A device event wins over an IOT clear at the same TP; `/INITIALIZE` and an aborting IOT are the exceptions.
- A DMA request reflects the transfer at the TP2 that completes it. A held selection with no request is dropped at TP1; TP3 with no selection clears burst-enable.
- The RK8E follows the Small Computer Handbook (1973), pp. 6-70 to 6-74: it transfers at the Current Address and then increments, DCLR clears status first, and a seek sets Done when it starts.

---

## 4. Next Work

Take these in order unless the user says otherwise. Propose each piece and wait for approval (section 5).

### 4.1 Simulator: I/O

- **D2AB: check the test equipment's inferences.** Every MAINDEC-8E-D2AB program passes in lock-step (PRG0 to PRG7, PRG10, and PRG11; PRG12's tape is checked on the reference model), with test equipment around the unchanged KL8E model that injects inputs at instruction boundaries, so the reference model's KL8E sees the same inputs: the loop-back jumper (`LoopbackJumper`; PRG1); the paper-tape reader on the KL8E's reader-run output ([KL8E §9.4](docs/07-io/10-controllers/01-kl8e-uart.md#94-reader-run)) with the binary count pattern tape loop, as PRG12 punches it (`PaperTapeReader`, `BINARY_COUNT_PATTERN`; PRG2, PRG3, PRG10); the punched tape fed back into the reader (`PunchedTapeLoop`; PRG5, PRG7); and the keyboard typed from a script (`Keyboard`; PRG6, PRG11). The printout DEC leaves to the user's eye (§4.8 note) is checked against the write-up: PRG4's patterns (§8.5), PRG6's echo and octal codes, and PRG11's lines. PRG3, PRG4, and PRG7 run whole only in `PDP8_FULL_PASSES=all`. The Small Computer Handbook's KL8-E pages (6-55 to 6-57) settle none of these points, which are inferred; check them against the KL8-E's own documentation or a real ASR33 when at hand: a looped-back or read character reaches the receive register when the teleprinter flag sets (PRG1 routine 12 reads KRB right after TSF, with no KSF); the reader and the keyboard start a character at the first boundary at which they may; the punch punches all that prints, with 60 blank characters from punch to reader; and the write-up's two misprints, §4.9's SR = 0200 for PRG7's halt on error (it is SR5, 0100) and §4.10's SR6 = 0 for PRG10's (SR5). PRG5's and PRG7's halts at 1247, 1452, 1455, and 1465 are not in §6.1 and are read from the code. The write-up is in `sim/test_programs/maindec-8e-d2ab/` (§4 procedure, §5.1 and §6.1 halts, §7 tapes, §8 program descriptions).
- **The PC8E and D2CA.** Write the PC8E model from [`docs/07-io/10-controllers/02-pc8e-paper-tape.md`](docs/07-io/10-controllers/02-pc8e-paper-tape.md), with its reference-model counterpart and unit tests. D2CA has no write-up in the archive; ask the user whether to reverse-engineer it before starting.
- **Then the RK8E and OS/8** ([`docs/07-io/10-controllers/03-rk8e-storage.md`](docs/07-io/10-controllers/03-rk8e-storage.md)), with the RK8E diagnostics and the DECX8 RK8 modules as the DEC validation, including DMA.

### 4.2 Open items

Raise these with the user; do not resolve them alone.

- **Repeated DMA drive states:** [Interface and Ownership Control](docs/04-control/30-direct-control-definitions/02-interface-and-ownership-control.md) §5.2 and §5.4 state the same DMA drive states under two headings. Merging them changes the parsed artifacts.
- **Long sentences:** about a dozen sentences in `docs/` run over the conventions' 40 words (Documentation Conventions §3.2).
- **KEY CONTROL and INT INHIBIT:** on the KM8-E, console loads (KEY CONTROL) also set INT INHIBIT (PDP-8/E Maintenance Manual, volume 2, §2.10.1, p. 2-11). Check the console docs against it when the front panel is designed.
- **Physical image format:** not defined ([ROM generation §13](tools/rom-generation/README.md)). Do not generate physical ROM images until it is.
- **Unwritten documents:** the front panel, the backplane and physical design, verification, and the implementation plan ([docs/README.md](docs/README.md) §2). `hardware/` is a stub.
- **Diagrams:** the High-Level Architecture diagram could list the timing ROM in its timing plane and the control store in its control plane, if the user wants it.

---

## 5. Rules (the user's)

- **Never commit or push unless the user says to.** Stop after each piece of work so the user can check and commit. Work on `main`. End a commit message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Propose, then apply after approval,** one item at a time unless the user groups them. Test every change in a scratch copy first (section 6.3).
- **Never promote in the repository.** Run `--dry-run` there; the user runs the pipeline and promotes. You may promote in scratch copies.
- **Never edit diagrams.** The user draws them. Validate them from their source files, never from a rendering: connections, direction, and labels against the docs. They show flow only: no ranks, clocks, or resets, and no labels on unlabelled flow lines. Shared line segments are read by their arrowheads and rounded corners.
- **Match DEC.** For each design option, give the PDP-8/E precedent, quoted from a DEC document with its section and page ([docs/README.md](docs/README.md) §4 lists the sources). Keep documented fact apart from inference. Do not copy undocumented DEC behavior.
- **The docs explain the design as it is.** Give the reasons for the decisions kept; never record rejected ideas or features added and then removed. Git keeps the history.
- `docs/` must read well for people and parse correctly for the pipeline. When the two conflict, ask.
- **Never quote a timing margin without running** `tools/timing-budget/src/timing_budget.py`. Hand-picked paths were wrong repeatedly.
- Hardware is discrete logic: EEPROM, SRAM, and 7400-series parts, with no PAL, GAL, CPLD, FPGA, or microcontroller. Define a new term before using it, and add new abbreviations to the [Abbreviation Dictionary](docs/00-overview/99-Abbreviations.md).
- Python 3, standard library only, deliberately simple. Each tool and simulator package has `src/`, `tests/`, and a README.
- No subagents unless the user asks. Never send personal or project details to outside services.
- Downloaded files are untrusted: put each in its own new directory and read it with `python -I`. bitsavers refuses automated fetches; deramp.com has the DEC scans with OCR text layers.

---

## 6. How to Work Here

### 6.1 Environment (Windows)

- Git Bash for shell work; PowerShell for `System.Drawing` (cropping and reading images). Use absolute paths.
- PyPy is at `~/Downloads/pypy3.12-v8.0.1-win64/pypy3.12-v8.0.1-win64/pypy3.12.exe`, 4 to 10 times faster than CPython with identical results. Use it for the system suite (about 45 s per design) and the MAINDEC full passes.
- `python -I` ignores `PYTHONIOENCODING`, so add `-X utf8`. Open JSON with `encoding="utf-8"`.
- Write long scripts to a file rather than a heredoc. A comment such as `# ... encoding: 7401` is read by Python as a source-encoding declaration.
- Many docs use trailing double spaces as Markdown line breaks; edit scripts must preserve them, and line endings may be CRLF.

### 6.2 Commands

```text
python tools/rom-generation/pipeline/src/run_pipeline.py --dry-run
python sim/run_all_tests.py --quick                 # add --build on a fresh checkout
cd sim/system/tests; <pypy> -m unittest discover -p "test_*.py"
cd sim/system/tests; PDP8_FULL_PASSES=short <pypy> -m unittest test_maindec_full_passes
python -I -X utf8 tools/timing-budget/src/timing_budget.py
python -I tools/doc-checks/src/check_links.py
```

`PDP8_FULL_PASSES=long` runs the MAINDECs to a full pass (about 4 hours under PyPy, bounded by D2AB PRG5), and `PDP8_FULL_PASSES=all` adds D2AB PRG3, PRG4, and PRG7 (about a day, bounded by PRG7). It keeps the system from sleeping for the whole run, prints each program's result as it finishes, and prints a status every minute in between. `PDP8_LONG_TESTS=1` adds the D2AB timing routines, the PRG12 tape check, and PRG10 and PRG5 with a wrong character on the tape, on the reference model.

### 6.3 Testing a change in scratch

1. Copy the tracked and untracked files: `git ls-files -co --exclude-standard | tar -cf - -T - | tar -xf - -C <scratch>`, and copy `build/`.
2. Make it a git repository, and promote there until nothing changes.
3. Snapshot `rom/microcode` and the packed images.
4. Apply the change, then promote again until nothing changes.
5. Compare each artifact with `tools/doc-checks/src/json_content_diff.py` and the images with `diff -rq`. A docs edit that only moves lines shows as "source lines only"; the user promotes it with `--accept-moved`.
6. Run the suites and the link check.
7. Apply the change to the repository and confirm that each file matches the scratch copy.

### 6.4 Editing parsed documents

The pipeline parses parts of `docs/`; the conventions document lists which parts and the traps. A prose edit inside a parsed region can change the control store, and adding lines above parsed content moves every source line reference after it. After any docs change, run the dry run and diff the artifacts' content, not only the images. Known traps: one code block per label; value ranges written in binary, one digit per bit; a new input gets no `control_uses` until it is reviewed into the maintained schema.

### 6.5 Reference material

- DEC documents: [docs/README.md](docs/README.md) §4. The user has PDF copies of the Maintenance Manual volumes; the Small Computer Handbook and an RK08 maintenance manual are scans without a text layer, read by extracting the page images and converting them with `System.Drawing`.
- MAINDEC tapes and write-ups: [`sim/test_programs/`](sim/test_programs/README.md), with provenance and SHA-256.
- SIMH (`PDP8/pdp8_cpu.c`, `pdp8_tt.c`, `pdp8_rk.c`) is an occasional cross-check of the reference model, never an authority.
