# Documentation

## 1. Purpose
This directory contains all human-readable design documentation for the system.

It serves as the authoritative source for:
- System behavior
- Architecture
- Design constraints

---

## 2. Structure

Before editing, read the [Documentation Conventions](./00-overview/97-documentation-conventions.md). Some of these documents are parsed to build the control store, and ordinary prose edits can change it.

- `00-overview` - High-level system overview and goals
- `01-architecture` - Programmer-visible machine model
- `02-isa` - Instruction set architecture
- `03-microarchitecture` - Execution model and micro-operations
- `04-control` - Control signals and state behavior
- `05-buses-and-signals` - Bus definitions and signal lists
- `06-memory` - Memory architecture and access model
- `07-io` - I/O system definition
- `08-interrupts-and-skip` - Interrupt and skip behavior
- `09-timing` - Clocking and timing model
- `10-physical-design` - Cards, backplane, and card construction

The front panel, verification, and the implementation plan are not yet written; their sections will be added when they are.

### 2.1 Reading Order

To learn the machine, read in this order:

1. [Overview](./00-overview/README.md): goals, principles, and status
2. [Architecture](./01-architecture/README.md): the programmer-visible registers and data paths
3. [ISA](./02-isa/README.md): what each instruction does
4. [Microarchitecture](./03-microarchitecture/README.md): how each instruction executes, major state by major state
5. [Control](./04-control/README.md): how the control store selects each control word
6. [Timing](./09-timing/README.md): TSTEP, TS, and TP, and how they commit state

Then, as needed: [buses and signals](./05-buses-and-signals/README.md), [memory](./06-memory/README.md), [I/O](./07-io/README.md), [interrupts and skips](./08-interrupts-and-skip/README.md), and [physical design](./10-physical-design/README.md).

---

## 3. Rules

### 3.1 Separation of Concerns
Each section represents a distinct abstraction layer:

- ISA defines observable behavior
- Architecture defines the machine model
- Microarchitecture defines execution structure
- Control defines signal behavior
- Timing defines ordering of events
- Physical documents define implementation

Layers must not be conflated.

---

### 3.2 Single Source of Truth
Each concept is defined in exactly one location.

- Definitions must not be duplicated

---

## 4. DEC Sources

The design follows the PDP-8/E. A statement about DEC behavior cites the DEC document it comes from, by section and page. The documents cited:

| Cited as | Document | Used for |
|---|---|---|
| PDP-8/E Maintenance Manual, volume 1 | PDP-8/E, 8/F, 8/M Maintenance Manual, Volume 1: Processor (September 1973, DEC-8E-HMM1A-D-D) | the KK8-E processor and the M8330 timing generator: major states, timing, register gating, OPR, skip |
| PDP-8/E Maintenance Manual, volume 2 | Volume 2 of the same manual (January 1974, DEC-8E-HMM2A-D-D) | the KM8-E memory extension (chapter 2): fields, CIF, interrupt inhibit |
| KM8-E Memory Extension, Theory of Operation | the KM8-E chapter of volume 2, published separately | as volume 2 |
| PDP-8/E Maintenance Manual, volume 3 | Volume 3: External Bus Options (July 1973, DEC-8E-HMM3A-C-D) | external-bus I/O |
| PDP-8/E Small Computer Handbook, 1973 | PDP-8/e, 8/m, 8/f Small Computer Handbook (1973) | instruction behavior and programming conventions |
| KL10 Technical Reference, EK-OKL10-TM | KL10 Technical Reference | precedent for a control store loaded into RAM at startup |
| MAINDEC-8E-D1HA, -D2AB, and the other diagnostics | DEC MAINDEC diagnostic programs | behavior the diagnostics check; their provenance is in [`sim/test_programs`](../sim/test_programs/README.md) |

KK8-E names the PDP-8/E's processor board set and M8330 its timing generator module; volume 1 describes both, and citations name the board where it helps.
