# PC8E-Compatible Paper-Tape Controller Contract

## 1. Purpose

This document defines the architectural contract presented by a PC8E-compatible high-speed paper-tape reader and punch controller.

The controller provides:

- paper-tape reader input at device address `01`
- paper-tape punch output at device address `02`
- PDP-8/E PC8E-compatible programmer-visible behavior
- optional interrupt requests based on reader and punch flags

This document does not define the controller implementation.

---

## 2. Scope

This document defines:

- default device addresses
- programmer-visible state
- character representation
- interrupt behavior
- /INITIALIZE behavior
- IOT semantics
- IOT response timing
- externally visible acceptance and completion behavior
- unsupported-operation behavior

This document does not define:

- internal buffering
- internal register-transfer sequencing
- physical reader control
- physical punch control
- serial protocol
- baud rate
- character framing
- voltage levels
- connector type
- physical flow-control mechanism
- controller component selection
- address-configuration hardware

Those items belong to the controller design and physical implementation documentation.

---

## 3. Compatibility Target

The controller must reproduce the programmer-visible behavior required by the PDP-8/E PC8E high-speed paper-tape interface.

The controller implements the standard DEC PC8E instruction set only.

The following third-party extensions are not implemented:

- additional meanings for reader IOP values `3`, `5`, and `7`
- reader direction control
- end-of-tape detection
- end-of-tape interrupt behavior
- an extended reader command register

Internal implementation differences are permitted only when they do not change behavior visible through:

- IOA
- IOP
- DB
- controller response signals
- interrupt requests
- /INITIALIZE behavior
- controller flags
- IOT results

---

## 4. Device Addresses

| Address | Function |
|---:|---|
| `01` | High-speed paper-tape reader |
| `02` | High-speed paper-tape punch |

These addresses define the standard compatibility configuration.

Alternate addresses are permitted when:

- the controller supports address configuration
- the associated software uses the configured addresses

The address-configuration mechanism is outside this contract.

---

## 5. Programmer-Visible State

The controller presents the following state:

- one 8-bit reader buffer
- one reader flag
- one 8-bit punch buffer
- one punch flag
- one shared interrupt-enable bit

No additional state is visible through the PC8E-compatible device addresses.

---

## 6. Character Representation

Paper-tape characters are eight bits wide.

### 6.1 Reader Character

The reader buffer maps to:

```text
AC[7:0] <- character
```

Reader transfers use OR semantics:

- the reader character is ORed into `AC[7:0]`
- `AC[11:8]` is unaffected

### 6.2 Punch Character

For a punch operation:

- the controller accepts `AC[7:0]`
- `AC[11:8]` is ignored

---

## 7. Interrupt Behavior

The reader and punch interfaces share one controller-local interrupt-enable bit.

`RPE` sets the shared interrupt-enable bit.

`PCE` clears the shared interrupt-enable bit.

The controller asserts its interrupt contribution when:

```text
INTERRUPT_ENABLE
AND
(READER_FLAG OR PUNCH_FLAG)
```

The controller does not modify the CPU interrupt-enable state.

---

## 8. System Initialization

The controller enters its initialized state when /INITIALIZE is asserted.

| State | Initialized value |
|---|---|
| Reader buffer | 000 |
| Reader flag | Clear |
| Punch buffer | 000 |
| Punch flag | Clear |
| Shared interrupt enable | Set |
| Controller interrupt contribution | Inactive |

Initialization sets the shared interrupt enable, as on the PDP-8/E, where the PC8-E is connected to the interrupt system "by a previous 6010 instruction, or by the INITIALIZE signal" (PDP-8/E Maintenance Manual, volume 3, §1.4, p. 2-2). Software disables the controller's interrupt contribution with PCE and enables it again with RPE. Both flags are clear after initialization, so no interrupt request results until a flag sets.

The reader flag remains clear until a reader operation completes.  
The punch flag remains clear until a punch operation completes.  
/INITIALIZE cancels any controller operation not yet reported as complete.  
Characters not yet represented by a completed programmer-visible operation may be discarded.

The controller responds to /INITIALIZE regardless of IOT_ACTIVE, address match, IOP, or interrupt state.  
The initialized state commits at the TP ending the /INITIALIZE assertion.  
No other controller action commits at that TP.

---

## 9. Reader Interface

### 9.1 Reader Buffer

The reader buffer contains the current character available to software.

### 9.2 Reader Flag

The reader flag indicates whether the reader buffer contains a valid character.

The reader flag is set when a reader operation completes and a character is available in the reader buffer.

The reader flag is cleared by:

- `RRB`
- `RFC`
- `RRB RFC`
- /INITIALIZE

If a character becomes available at the same TP as one of these clears, the flag is set ([Controller Contract §5.1](../04-controller-contract.md#51-event-and-clear-at-the-same-tp)).

### 9.3 Reader Capacity Contract

After setting the reader flag, the controller must preserve the visible reader character until software reads or clears it.

The controller must not replace the visible character while the reader flag remains set.

If additional physical input cannot be accepted while the visible character remains pending, the controller may reject or discard the additional input.

The mechanism used to control or limit physical input is outside this contract.

No reader-overrun status is visible through the PC8E-compatible interface.

### 9.4 Reader Operation Contract

`RFC` requests acquisition of the next paper-tape character.

The reader flag remains clear while the requested character is unavailable.

When the requested character becomes available:

- the character becomes visible through the reader buffer
- the reader flag is set at a TP event

How the controller acquires the physical character is outside this contract.

---

## 10. Device 01 IOT Table

| IOT | Mnemonic | Contract |
|---:|---|---|
| `6010` | RPE | Set shared interrupt enable |
| `6011` | RSF | Request skip when reader flag is set |
| `6012` | RRB | OR reader buffer into AC and clear reader flag |
| `6013` | Undefined | Ignore |
| `6014` | RFC | Clear reader flag and request the next character |
| `6015` | Undefined | Ignore |
| `6016` | RRB RFC | OR reader buffer into AC, clear reader flag, and request the next character |
| `6017` | Undefined | Ignore |

---

## 11. RPE

### 11.1 Controller Contract

At TP2:

```text
INTERRUPT_ENABLE <- 1
```

### 11.2 Response Signals

No controller response signal is required.

RPE does not modify AC.

---

## 12. RSF

### 12.1 Controller Contract

During TS4, the controller asserts `IO_SKIP_REQ` when:

```text
IOT_ACTIVE
AND
ADDRESS_MATCH
AND
(IOP = 1)
AND
READER_FLAG
```

RSF does not modify controller state.

---

## 13. RRB

### 13.1 Controller Contract

During TS2:

- the controller asserts `IO_READ_REQ`

At TP2, CPU control accepts the read request.

During TS3:

- CPU control asserts `/DB_READ`
- the controller drives the reader buffer onto DB

At TP3:

```text
AC <- AC OR DB
READER_FLAG <- 0
```

The character represented by the reader buffer is consumed at TP3.  
RRB does not request AC clear.

The commit is at TP3, not TP4, so that the instruction-completion decision at TP4 sees the cleared reader flag ([Controller Contract §9.1](../04-controller-contract.md#91-interrupt-contribution)).

---

## 14. RFC

### 14.1 Controller Contract

At TP3:

```text
READER_FLAG <- 0
```

At TP3, the controller accepts the request to acquire the next character.

The reader flag is set later, at a TP event, when the requested character becomes available in the reader buffer.

### 14.2 Response Signals

No controller response signal is required.

---

## 15. RRB RFC

A character requested by this RFC cannot arrive at the TP that requests it, so preserving the old reader buffer through TP4 does not conflict with the event-wins rule of section 9.2.

### 15.1 Controller Contract

During TS3:

- the controller asserts `IO_READ_REQ`

At TP3:

- CPU control accepts the read request
- the controller accepts the request to acquire the next character
- `READER_FLAG <- 0`

During TS4:

- CPU control asserts `/DB_READ`
- the controller drives the previously visible reader-buffer value onto DB

At TP4:

```text
AC <- AC OR DB
```

The previously visible character is consumed at TP4.

The reader flag is set later, at a TP event, when the requested next character becomes available in the reader buffer. The controller must preserve the previous reader-buffer value through TP4 even if acquisition of the next character begins at TP3.

---

## 16. Punch Interface

### 16.1 Punch Buffer

The punch buffer contains the character loaded by the most recent `PPC` or `PLS`.

The punch buffer keeps that character until the next `PPC` or `PLS`, or /INITIALIZE.

### 16.2 Punch Flag

The punch flag indicates completion of a punch operation.

The punch flag is set when a punch operation has completed output.

The punch flag is cleared by:

- `PCF`
- `PLS`
- /INITIALIZE

If a punch operation completes at the same TP as one of these clears, the flag is set ([Controller Contract §5.1](../04-controller-contract.md#51-event-and-clear-at-the-same-tp)).

### 16.3 Punch Operation Contract

`PPC` and `PLS` always load the punch buffer. The controller never refuses a punch character.

If no punch operation is in progress, `PPC` or `PLS` begins one.

If a punch operation is in progress, `PPC` or `PLS` replaces the punch buffer and does not begin another operation. The operation in progress completes once and sets the punch flag once.

A punch operation outputs the character held in the punch buffer when its output begins:

- a replacement before output begins changes the character output
- a replacement after output begins does not change the character output, and that operation does not output the replacement; the replacement stays in the punch buffer

When output begins is outside this contract (§16.4).

Software that waits for the punch flag before supplying each character is unaffected by these rules: each character it supplies begins a new operation and is output.

These rules follow the PC8-E (PDP-8/E Maintenance Manual, volume 3, chapter 2):

- "Either the 6024 L signal or the 6026 L signal enables the Buffer Register to be loaded at TP3 time with the information carried on the DATA 4-11 lines. [...] Note that the information loaded at this time remains in the register until another punch instruction is issued or until the FEED switch is activated" (§2.9, p. 2-18). The load does not depend on whether the punch is busy.
- "When the 6026 IOT instruction is issued, for example, the PUNCH RUN flip-flop, E10, is set." A PUNCH SYNC from the punch mechanism then triggers the PUNCH BUSY one-shot, whose 10-ms PUNCH DONE signal punches "the character that was placed on the HOLE 1-8 lines by the punch buffer logic" (§2.8, p. 2-18).
- "After the tape has been punched and the punch mechanical cycle ends, the PUNCH BUSY one-shot times out. The PUNCH RUN flip-flop is cleared and [...] sets the PUNCH FLAG flip-flop" (§2.10, p. 2-18).

A punch instruction while PUNCH RUN is set leaves it set, and the one-shot clears it once when it times out: one operation and one flag. The manual does not say which character is punched when the buffer is replaced during PUNCH DONE, while the HOLE 1-8 lines drive the solenoids. This contract takes the character held when output begins (inferred).

### 16.4 Punch Completion Contract

The punch flag must not be set merely because a character was loaded into the punch buffer.

The punch flag is set only when a punch operation has completed.

If output cannot complete, the punch flag may remain clear indefinitely.

How the controller performs or detects physical punch completion is outside this contract.

---

## 17. Device 02 IOT Table

| IOT | Mnemonic | Contract |
|---:|---|---|
| `6020` | PCE | Clear shared interrupt enable |
| `6021` | PSF | Request skip when punch flag is set |
| `6022` | PCF | Clear punch flag |
| `6023` | Undefined | Ignore |
| `6024` | PPC | Load the punch buffer from `AC[7:0]`; begin a punch operation if none is in progress |
| `6025` | Undefined | Ignore |
| `6026` | PLS | Load the punch buffer from `AC[7:0]`, clear punch flag, and begin a punch operation if none is in progress |
| `6027` | Undefined | Ignore |

---

## 18. PCE

### 18.1 Controller Contract

At TP2:

```text
INTERRUPT_ENABLE <- 0
```

### 18.2 Response Signals

No controller response signal is required.

PCE does not modify AC.

---

## 19. PSF

### 19.1 Controller Contract

During TS4, the controller asserts `IO_SKIP_REQ` when:

```text
IOT_ACTIVE
AND
ADDRESS_MATCH
AND
(IOP = 1)
AND
PUNCH_FLAG
```

PSF does not modify controller state.

---

## 20. PCF

### 20.1 Controller Contract

At TP3:

```text
PUNCH_FLAG <- 0
```

### 20.2 Response Signals

No controller response signal is required.

---

## 21. PPC

### 21.1 Controller Contract

During TS2:

- the controller asserts `IO_WRITE_REQ`

At TP2, CPU control accepts the write request.

During TS3:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB

At TP3:

```text
PUNCH_BUFFER <- DB[7:0]
```

If no punch operation is in progress, a punch operation begins (§16.3).  
PPC does not clear the punch flag.

The buffer loads at TP3, as on the PC8-E: for a 6024 or 6026, "At TP3 time of the instruction the PUNCH STROBE signal clocks the register" (PDP-8/E Maintenance Manual, volume 3, chapter 2, p. 2-2).

---

## 22. PLS

### 22.1 Controller Contract

During TS2:

- the controller asserts `IO_WRITE_REQ`

At TP2, CPU control accepts the write request.

During TS3:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB

At TP3:

```text
PUNCH_BUFFER <- DB[7:0]
PUNCH_FLAG <- 0
```

If no punch operation is in progress, a punch operation begins (§16.3). PLS clears the punch flag whether or not an operation is in progress.

The commit is at TP3, not TP4, so that the instruction-completion decision at TP4 sees the cleared punch flag ([Controller Contract §9.1](../04-controller-contract.md#91-interrupt-contribution)). The PC8-E loads its buffer at TP3 as well (§21).

---

## 23. Asynchronous Controller Events

Reader-character availability and punch completion may originate outside the system timing domain.

Before changing programmer-visible controller state, the controller must synchronize those events to the system timing model.

Programmer-visible state changes occur only at TP events.

The controller may set:

- reader flag when the requested reader character becomes visible
- punch flag when a punch operation completes

The implementation-specific synchronization mechanism is outside this contract.

---

## 24. Interrupt-Service Interface

The PC8E-compatible controller contributes an interrupt request when the shared controller interrupt enable is set and either the reader flag or punch flag is set.

The interrupt service routine identifies the requesting interface using the controller's existing skip operations:

- RSF tests the reader flag.
- PSF tests the punch flag.

The interrupt service routine clears or services the reader interrupt condition using the existing reader operations:

- RRB reads the reader buffer and clears the reader flag.
- RFC clears the reader flag and requests acquisition of the next character.
- RRB RFC reads the current reader buffer, clears the reader flag, and requests acquisition of the next character.

After RFC or RRB RFC, completion of the requested reader operation sets the reader flag again. If the shared interrupt enable remains set, that completion establishes another controller interrupt condition.

The interrupt service routine clears or services the punch interrupt condition using the existing punch operations:

- PCF clears the punch flag.
- PLS loads a new punch character and clears the punch flag.

PPC loads a new punch character without clearing the punch flag. Therefore, PPC alone does not remove a punch interrupt condition.

RPE and PCE control whether reader and punch flags contribute to the controller interrupt request:

- RPE enables the shared controller interrupt contribution.
- PCE disables the shared controller interrupt contribution.

Servicing one flag does not clear the other flag. The controller interrupt contribution remains asserted while the shared interrupt enable is set and either flag remains set.

This section coordinates the existing controller operations for interrupt-service use. The individual instruction definitions remain authoritative for their complete behavior and timing.

---

## 25. Unsupported Operations

Unsupported IOP values are ignored.

For this controller, the unsupported operations are:

- `6013`
- `6015`
- `6017`
- `6023`
- `6025`
- `6027`

An ignored operation produces:

- no DB drive
- no DB capture
- no `IO_CLEAR_AC_REQ`
- no `IO_SKIP_REQ`
- no controller state change
- no flag change
- no interrupt-enable change
- no interrupt effect

---

## 26. DMA Behavior

The PC8E-compatible controller does not use DMA.

Reader and punch operations use programmed I/O and optional interrupts.

---

## 27. Implementation Boundary

The controller implementation must satisfy this contract but may choose its own:

- internal buffering
- internal state machines
- physical reader interface
- physical punch interface
- serial protocol
- flow-control mechanism
- baud-rate handling
- framing
- electrical representation
- connector
- component selection
- address-configuration mechanism

None of those choices may alter the programmer-visible behavior defined here.
