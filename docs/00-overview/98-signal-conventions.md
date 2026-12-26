# Signal Conventions

## 1. Purpose

This document defines global conventions for signal polarity, naming, and electrical behavior.

These rules apply to all signal classes and must be followed by all system modules.

---

## 2. Signal Polarity

Signal polarity is selected according to the electrical role of the interface rather than by applying one polarity to all control signals.

Active-low signals are used when:

- the receiving component provides an active-low control input
- the signal is a persistent shared request suitable for open-collector or open-drain aggregation
- a pull-up establishes the required inactive state during reset, power-on, or disconnection
 
Active-high signals are used for point-to-point qualified actions and authorization signals when active-low operation provides no required electrical or interface benefit.
 
Encoded buses and fields do not have an asserted polarity. Their individual bits represent binary values.
 
Behavioral text should use the terms asserted and deasserted unless the electrical level is specifically relevant.

---

## 3. Naming Conventions

### 3.1 Documentation

- Active-high signals:
  SIGNAL_NAME

- Active-low signals:
  /SIGNAL_NAME

### 3.2 Schematics

- Active-low signals:
  SIGNAL_NAME with a bar drawn over the whole name, written /SIGNAL_NAME in these documents

### 3.3 Buffered Fanout Signals

A signal buffered to manage fanout is named `SIGNAL_<id>_<n>`. `<id>` is a letter that identifies the buffer, carried on its schematic symbol in a field named `buffer_id`.

- Each buffer has one `buffer_id`, unique on its board. Every fanout output of the buffer uses it.
- For a single signal, `<n>` is `Y` followed by the output's Y index, for example `TCLK_A_Y3`. A single signal spread across several buffers takes each buffer's own `buffer_id`.
- For a word, `<n>` is the bit number, for example `AC_G_[0..11]`. A bit prefix that names the kind of line stays with the bit number, after the `<id>`: address lines `ROM_CPY_A[0..14]` become `ROM_CPY_G_A[0..14]`. All buffers that hold one copy of a word are drawn on the same sheet and share one `buffer_id`. A second copy of the same word is a separate group with its own `buffer_id`.
- When single signals use spare outputs in a word's buffers, they all go on one of those buffers, so that a Y index names exactly one output.

Signals buffered for any other reason, and register outputs, keep their functional names.

---

## 4. Asserted and Deasserted Levels
 
For an active-low signal:
 
- asserted means electrical value 0
- deasserted means electrical value 1
 
For an active-high signal:
 
- asserted means electrical value 1
- deasserted means electrical value 0
 
Expressions that describe electrical values must reflect the defined polarity. Expressions that describe behavior should prefer asserted and deasserted terminology.

---

## 5. High-Impedance (High-Z) State

### 5.1 Definition

A signal is in High-Z when:
- the output driver is electrically disconnected
- the device does not drive logic HIGH or LOW

### 5.2 Properties

- affects output only
- devices can still read the bus

---

## 6. Bus Electrical Model

All Class A buses follow this model:

- exactly one active driver
- all other devices in High-Z
- weak pull-up defines default state

### 6.1 Resulting Behavior

- driven HIGH -> logic 1
- driven LOW -> logic 0
- undriven -> defaults HIGH

---

## 7. Pull Resistors

- pull-ups ensure a defined HIGH state when a line is undriven
- a weak pull-up is used where a line needs only an idle level, such as the Class A buses (section 6)
- a line that changes value by being released, such as `/INT_REQ`, needs a pull-up of 220 Ω or a termination at least as strong, because a weak one takes about 400 ns to rise, longer than a TS

### 7.1 Rationale

- compatible with wired-OR signals
- avoids floating nodes
- aligns with TTL-style logic behavior

---

## 8. Shared Active-Low Request Signals

### 8.1 /INT_REQ

`/INT_REQ` is a shared active-low interrupt-request line.

- interrupt-capable controllers may pull the line LOW
- no controller may actively drive the line HIGH
- a pull-up of the strength given in section 7 defines the deasserted HIGH state
- the line remains LOW while any controller asserts an interrupt request

Electrically, the line is wired-AND because it is HIGH only when all controllers release it. Functionally, asserted-low interrupt requests combine as a wired-OR.

### 8.2 DMA_ENABLE

`DMA_ENABLE` is a combinational output from the DMA arbiter to the DMA-request aggregation logic.

- It qualifies whether asserted controller `/DMA_REQ[n]` lines may contribute to aggregate `/DMA_REQ`.
- It is asserted during the TS4 in which `INSTR_END` is asserted (an instruction's completion), so pending DMA requests may participate in the TP4 major-state transition decision.
- It reflects retained arbiter burst state during DMA.
- It is not a controller-facing request line.
- It is not stored state.

### 8.3 Aggregate /DMA_REQ

Aggregate `/DMA_REQ` is an active-low combinational output from the DMA-request aggregation logic to the CPU.

It is generated by:

```text
/DMA_REQ =
    NOT (
        DMA_ENABLE
        AND
        ANY_CONTROLLER_REQUEST_ASSERTED
    )
```

The aggregation logic continuously evaluates `DMA_ENABLE` and `/DMA_REQ[14:0]`.

`DMA_ENABLE`, `/DMA_REQ[14:0]`, and aggregate `/DMA_REQ` must be stable at least `T_CS` before TP4, the TP that accepts it ([External Inputs §2](../04-control/10-control-input-definitions/04-external-inputs.md#2-timing-model)).

Aggregate `/DMA_REQ` is a single-driver signal. It is not a wired-OR or wired-AND connection of `/DMA_REQ[14:0]`.

---

### 8.4 System Initialization (/INITIALIZE)
  
/INITIALIZE is the active-low system-wide reset signal.

Properties:
- The CPU is the sole driver.
- The signal is distributed to all I/O controllers.
- CAF asserts /INITIALIZE during EXECUTE TS4.
- An accepted front-panel CLEAR or START operation asserts /INITIALIZE for its whole console transaction while RUN = 0, and deasserts it when the transaction ends.
- The power-on reset asserts /INITIALIZE while it is active, and ends by running one console CLEAR transaction, at whose TP_FP the controllers initialize ([Timing Terminology §3.4](../09-timing/01-terminology.md#34-power-on-reset)).
- A pull-up establishes the deasserted HIGH state.

When asserted:
- Each I/O controller enters its documented initialized state at the TP ending the assertion (EXECUTE TP4 for CAF, TP_FP for CLEAR or START).
- /INITIALIZE overrides controller commands, transfers, flag updates, interrupt requests, DMA activity, and other controller-local actions that would otherwise commit at that TP.

CAF and CLEAR also clear AC, L, and IE through micro-operations in the same TS; START clears AC, L, MQ, IE, and II.

The exact initialized state of each I/O controller is defined in that controller's documentation.

---

## 9. Global Invariants

- All signals must have explicit polarity
- No implicit active level is allowed
- Only one device may drive a bus at a time
- High-Z is required for all non-driving devices

---

## 10. Summary

This document establishes consistent rules for:
- signal polarity
- naming
- electrical behavior

These conventions ensure:
- clarity in control logic
- prevention of electrical contention
- consistent interpretation across all system components
