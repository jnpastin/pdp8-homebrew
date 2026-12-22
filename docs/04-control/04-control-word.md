# Control Word

## 1. Purpose

Defines the structure and role of the control word (CONTROL_WORD).

This document establishes:
- what the control word represents
- how it is partitioned
- how it relates to control behavior

This document defines structure only.

Signal definitions are provided in:
- [Microarchitectural Control Signals](./20-control-output-definitions/01-microarchitectural-control-signals.md)
- [Architectural Control Signals](./20-control-output-definitions/02-architectural-control-signals.md)
- [Sequencing Control Signals](./20-control-output-definitions/03-sequencing-control-signals.md)

Control address formation is defined in:
- [Control Addressing](./02-control-addressing.md)

Constraints are defined in:
- [Control Constraints](./03-control-constraints.md)

---

## 2. Control Word Definition

The control word is the output of the control store:

```
CONTROL_WORD = ROM[CTRL_ADDR]
```

Where:

- CTRL_ADDR is defined in [Control Addressing](./02-control-addressing.md)
- CONTROL_WORD defines all control outputs for a cycle

Constraint:
- CONTROL_WORD must fully determine system behavior for the current cycle.
- No additional decoding or interpretation is permitted after ROM lookup, except the realizations listed in [Control Model §8.4](./01-control-model.md#84-realizations-outside-the-control-word).

### 2.1 Encoding Notation

The encodings listed for a control-output field ([Control Output Definitions](./20-control-output-definitions/00-index.md)) are octal numerals, following PDP-8 convention. For example, `12` means binary `1010` (decimal 10), not decimal 12.

---

## 3. Role of the Control Word

The control word represents the result of a control decision.

Control flow:

```
(MS, TS, IR_FIELDS, FLAGS, EXT)
→ CTRL_ADDR
→ CONTROL_WORD
→ system behavior
```

Interpretation:

- input domains define the condition space
- CTRL_ADDR selects a control case
- CONTROL_WORD defines the outcome of that case

Constraint:
- CONTROL_WORD encodes outcomes, not conditions.

---

## 4. Control Word Partitioning

The control word is partitioned into categories of signals.

These categories reflect functional roles, not encoding structure.

---

### 4.1 Microarchitectural Control Signals

Control internal datapath behavior.

Defined in:
- [Microarchitectural Control Signals](./20-control-output-definitions/01-microarchitectural-control-signals.md)

---

### 4.2 Architectural Control Signals

Control architecturally visible state updates.

Defined in:
- [Architectural Control Signals](./20-control-output-definitions/02-architectural-control-signals.md)

---

### 4.3 Sequencing Control Signals

Control progression of execution.

Defined in:
- [Sequencing Control Signals](./20-control-output-definitions/03-sequencing-control-signals.md)

---

## 5. Physical Implementation Considerations

The control word is physically implemented using ROM devices.

Typical ROM devices provide fixed-width outputs (commonly 8 bits per device).

---

### 5.1 Width Composition

A complete CONTROL_WORD may be assembled from multiple ROM devices operating in parallel.

Example:

```
ROM0 → bits [7:0]
ROM1 → bits [15:8]
ROM2 → bits [23:16]
...
```

Constraint:
- All ROM outputs together must form the complete CONTROL_WORD.
- All bits must be aligned and stable within the timing window.

---

### 5.2 Arbitrary Control Word Width

Constraint:
- CONTROL_WORD width is not required to be a multiple of 8 bits.
- The logical width is defined by control requirements, not device boundaries.

Implication:
- Unused bits in ROM devices are allowed.
- Partial device utilization is permitted.

---

### 5.3 Unused Bits

Constraint:
- Unused bits within CONTROL_WORD are permitted.
- Unused bits must not influence system behavior.

Constraint:
- Behavior must not depend on unspecified or uninitialized bits.

---

### 5.4 Extensibility

Constraint:
- CONTROL_WORD must be extensible.

Future expansion may require:
- additional control fields
- increased word width
- new signal categories

Example:
- adding Extended Arithmetic Element (EAE) control signals

Constraint:
- new fields must be added without altering existing control semantics.
- existing CONTROL_WORD encodings must remain valid unless explicitly revised.

---

### 5.5 Device Independence

Constraint:
- CONTROL_WORD structure must be independent of physical ROM organization.

Implication:
- logical field definition must not depend on:
  - device width
  - number of devices
  - specific hardware layout

---

### 5.6 Physical Bit Sharing

A field whose **Value Required When** condition is false in a control word has no effect in that word.

Constraint:
- Physical packing may assign the same ROM bits to two or more fields only if no reachable control word requires a value for more than one of them.
- Each field keeps its logical definition; sharing is a property of the physical packing, not of the field.
- A field that does not require a value in a given control word may hold any encoding there, including a reserved one.
- The physical packing must be verified to produce, for every reachable control word, the required value of every field whose condition is true.

---

## 6. Structural Requirements

### 6.1 Completeness

Constraint:
- CONTROL_WORD must include all signals required to:
  - fully define datapath behavior
  - fully define architectural state updates
  - fully define sequencing behavior

---

### 6.2 Explicitness

Constraint:
- All control effects must be explicitly encoded in CONTROL_WORD.
- No implicit behavior is permitted.

---

### 6.3 Non-Redundancy

Constraint:
- Signals within CONTROL_WORD must not be redundant.
- No duplicated control information is permitted.

---

### 6.4 Exclusivity

Constraint:
- Each control function must be represented by a single, well-defined signal or encoding.
- Overlapping control definitions are prohibited.

---

## 7. Control Signal Application

### 7.1 Signal Assertion

Each field in CONTROL_WORD directly drives control signals.

Constraint:
- CONTROL_WORD bits must directly correspond to control signals or encoded control fields.

---

### 7.2 Combinational Effect During TS

Constraint:
- CONTROL_WORD defines enables, selections, and operations during TS.
- Datapath behavior within TS must be combinational.

---

### 7.3 State Update at TP

Constraint:
- State updates occur only at TP.
- CONTROL_WORD must be stable before TP.

---

### 7.4 No Implicit Behavior

Constraint:
- No operation may occur without explicit CONTROL_WORD signals.

---

## 8. Control Signal Interpretation Model

Control signals are interpreted according to their functional role.

Control signals fall into three categories:

---

### 8.1 Enable Signals

Enable signals control whether an operation occurs.

Examples:
- register load signals
- memory and I/O controls

Behavior:
- inactive (0): no operation occurs
- active (1): operation occurs

Constraint:
- Operations must only occur when explicitly enabled.

---

### 8.2 Select Signals

Select signals define parameters of an operation.

Examples:
- MDB_SRC
- AB_SRC
- ALU_OP

Behavior:
- must always contain a valid encoding
- are interpreted only when associated operations are enabled

Constraint:
- Select signals must not use invalid or undefined encodings.
- If the associated operation is not enabled, select signals must have no effect on system behavior.

---

### 8.3 State-Output Signals

State-output signals define next-state values.

Examples:
- MS_NEXT
- RUN_NEXT
- HLT_REQ_NEXT
- MS_LOAD

Behavior:
- must be explicitly defined for every CONTROL_WORD
- are applied unconditionally at the state update point (TP)

Constraint:
- No "noop" encoding is permitted.
- RUN and HLT_REQ update at every TP to the value CONTROL_WORD specifies, even if unchanged. MS updates only when `MS_LOAD = 1`, and holds otherwise.

---

### 8.4 Interaction of Signal Types

Operations are defined by combinations of enable and select signals.

Model:

```
if ENABLE == 1:
    apply operation using SELECT parameters
else:
    no operation occurs
```

Constraint:
- Select signals must not cause effects unless the corresponding operation is enabled.

---

### 8.5 Inactive Behavior

Constraint:
- Every signal whose Value Required When condition holds must be assigned a defined, valid value.
- A signal whose condition does not hold must have no effect on system behavior, whatever its encoding (section 5.6).

---

### 8.6 Deterministic Interpretation

Constraint:
- Interpretation of CONTROL_WORD must be fully deterministic.
- No signal may have context-dependent or implicit meaning outside the rules defined above.
- A physical bit shared under section 5.6 carries exactly one field's meaning in any control word: the field whose condition holds.

---

## 9. Sequencing Responsibility

Constraint:
- CONTROL_WORD must define all sequencing state outputs.
  - MS_NEXT
  - RUN_NEXT
  - HLT_REQ_NEXT
  - MS_LOAD
  
- Control flow must be determined entirely by CONTROL_WORD.

---

## 10. Isolation from Addressing

Constraint:
- CONTROL_WORD must not influence CTRL_ADDR formation within the TS in which it is read.
- CONTROL_WORD may reach control inputs only through state committed at a TP, such as MS loaded from `MS_NEXT` ([Sequencing Control Signals §3.1](./20-control-output-definitions/03-sequencing-control-signals.md#31-functional-model)). Such state changes only at the TP that ends the TS, so it affects only the following control word.
- No combinational path from CONTROL_WORD to control inputs is permitted.

---

## 11. Timing Relationship

Constraint:
- CONTROL_WORD must be stable during TS.
- CONTROL_WORD must be valid before TP.

---

## 12. DMA Control Ownership

DMA behavior is represented through normal control input and output mechanisms.

DMA request handling follows the standard control path:

```text
(MS, TS, IR_FIELDS, FLAGS, EXT)
→ CTRL_ADDR
→ CONTROL_WORD
→ system behavior
```

DMA is not an external override of `CONTROL_WORD`.

### 12.1 DMA Request Handling

`/DMA_REQ` is an external input in the `EXT` domain.

Constraint:
- `/DMA_REQ` may influence `CTRL_ADDR` formation.
- `/DMA_REQ` must not directly suppress or modify control signals.
- `/DMA_REQ` must not directly alter processor state.

### 12.2 DMA Service State

When control selects DMA service:
- `MS_NEXT` selects `DMA`
- `/DMA_GRANT` is asserted by the `MS_EFF` decode once the DMA major state begins ([Control Store Organization §5.1](./08-control-store-organization.md#51-major-state-and-timing-state-codes))
- CPU-initiated memory and I/O operations remain inactive unless explicitly defined by the DMA control word

Constraint:
- DMA service must be represented by defined control words.
- No hidden control suppression mechanism is permitted.

### 12.3 DMA Grant

`/DMA_GRANT` represents the externally visible result of DMA service selection.

Constraint:
- `/DMA_GRANT` must be generated only by the `MS_EFF` decode, from the major state that `CONTROL_WORD` selected; it is not a control-word field.
- `/DMA_GRANT` must not be generated by external arbitration logic.
- `/DMA_GRANT` must not alter `CONTROL_WORD`.

### 12.4 No External Control Masking

External devices may use `/DMA_GRANT` to determine when DMA service is available.

Constraint:
- External devices must not mask CPU control signals.
- External devices must not modify CPU sequencing state.
- External devices must not alter `CTRL_ADDR` or `CONTROL_WORD`.

---

## 13. Design Principles

### 13.1 Outcome Encoding

Constraint:
- CONTROL_WORD encodes outcomes only.

---

### 13.2 Centralization

Constraint:
- All control behavior must originate from CONTROL_WORD.

---

### 13.3 Layer Separation

Constraint:
- CONTROL_WORD must not perform:
  - instruction decoding
  - condition evaluation
  - address formation

---

## 14. Summary

Definition:

```
CONTROL_WORD = ROM[CTRL_ADDR]
```

Execution model:

```
CONTROL_WORD → control signals → datapath evaluation (TS) → state update (TP)
```

Constraint:
- CONTROL_WORD must fully define system behavior with no implicit dependencies.