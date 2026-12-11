# PDP-8/e Compatible Discrete Logic Computer

## Overview
This repository contains the design, documentation, and implementation artifacts for a homebrew computer compatible with the PDP-8/e architecture, implemented using discrete logic.

The primary goal is to achieve software compatibility sufficient to run OS/8 and associated toolchains.

---

## Objectives
- PDP-8/e instruction set compatibility
- OS/8 support
- Discrete logic implementation (no microcontrollers)
- Modular PCB-based system with backplane
- Strong observability and debugging support

---

## Repository Structure

- `/docs` - Design documentation and specifications
- `/hardware` - KiCad schematics and PCB designs
- `/rom` - ROM and microcode content
- `/sim` - Simulation models and test programs
- `/tools` - Supporting utilities and scripts
- `/diagrams` - Block diagrams and timing diagrams
- `/specs` - Structured machine-readable specifications
- `/notes` - Working notes and exploration
- `/build` - Generated artifacts (gerbers, ROM images, etc.)

---

## Current Status
Active design phase.

Defined:
- Architecture, register model, and ISA (`docs/01`, `docs/02`)
- Microarchitecture: major states, micro-operations, and execution of every instruction class, interrupts, front-panel operations, and DMA (`docs/03`)
- Control: control inputs and outputs, control word, control addressing, and control store organization (`docs/04`)
- Buses and signals, memory, I/O and DMA interfaces, interrupts and skip, and timing (`docs/05` to `docs/09`)

Implemented:
- ROM-generation toolchain: extracts the control specifications from the documentation, generates and validates symbolic control words, and packs them into verified logical control-store images (`tools/rom-generation`, `rom/microcode`)
- Simulation of the packed control store, in lock-step with an instruction-level reference model, running the DEC MAINDEC-8E diagnostics (`sim/`)
- Timing budget of every timing state (`tools/timing-budget`)
- Physical design: cards, CPU division, backplane, and card construction rules (`docs/10`), with the pinout and dimensions still open

Not yet started:
- Physical ROM image format
- Front panel, verification plan, and implementation plan
- Hardware design (`hardware/`)

---

## Design Philosophy
- Strict separation of ISA, microarchitecture, and implementation
- Prioritize correctness over performance
- Build for observability and incremental validation

---

## Getting Started
Start with:
- `/docs/00-overview`
