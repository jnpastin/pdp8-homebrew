# RK8E-Compatible Storage Controller Contract

## 1. Purpose

This document defines the architectural contract presented by an RK8E-compatible storage controller.

The controller provides:

- RK8E-compatible disk control at device address `74`
- RK05-compatible disk geometry
- asynchronous disk operations
- DMA transfers between the controller and memory
- RK8E-compatible status, completion, error, skip, and interrupt behavior
- RK8E-compatible bootstrap behavior

This document does not define the controller implementation.

---

## 2. Scope

This document defines:

- default device address
- programmer-visible registers and flags
- RK05-compatible geometry
- IOT semantics
- IOT response timing
- interrupt and skip behavior
- /INITIALIZE and abort behavior
- disk-operation completion behavior
- DMA participation
- bootstrap-visible behavior
- unsupported-operation behavior

This document does not define:

- SD or CF interface technology
- backing-image file format
- card filesystem
- internal buffering
- caching
- sector translation implementation
- internal state machines
- internal register-transfer sequencing
- CRC implementation
- physical media-selection mechanism
- connector type
- component selection
- address-configuration hardware
- DMA-priority configuration hardware

Those items belong to the controller design and physical implementation documentation.

---

## 3. Compatibility Target

The controller must reproduce the programmer-visible behavior required by the DEC RK8E controller operating with RK05-compatible media.

Internal implementation differences are permitted only when they do not change behavior visible through:

- IOA
- IOP
- DB
- controller response signals
- interrupt requests
- /INITIALIZE behavior
- DMA request and grant behavior
- MFB
- AB
- MDB
- /RD
- /WR
- programmer-visible registers
- status indications
- completion behavior
- error behavior
- IOT results

The controller implements the RK8E interface only.

The RK8/RK01 instruction family using device addresses `73` through `75` is a different controller interface and is not implemented.

---

## 4. Device Address

| Address | Function |
|---:|---|
| `74` | RK8E-compatible disk controller |

Device address `74` defines the standard compatibility configuration.

An alternate address is permitted when:

- the controller supports address configuration
- the associated software uses the configured address

The address-configuration mechanism is outside this contract.

Device addresses `73` and `75` are not assigned to this controller.

---

## 5. Emulated Drives

The controller presents up to four RK05-compatible drives.

The Command Register selects the active drive using the standard RK8E unit-select field.

Drive numbering is:

```text
0 through 3
```

The mapping between an emulated drive number and physical storage is outside this contract.

A drive that is absent, has no media, or is otherwise not ready shows it in the Status Register while selected: `STATUS[7]` (File Not Ready) and `STATUS[10]` read 1 (section 11.1). DLAG to such a drive sets Drive Status Error and starts nothing (section 19).

---

## 6. RK05-Compatible Geometry

Each emulated drive presents the following geometry:

| Property | Value |
|---|---:|
| Cylinders | 203 |
| Surfaces per cylinder | 2 |
| Sectors per surface | 16 |
| Sectors per cylinder | 32 |
| Words per sector | 256 |
| Word width | 12 bits |

The controller must interpret the RK8E disk address as the corresponding:

- drive
- cylinder
- surface
- sector

The Disk Address Register layout is section 10's. A cylinder above 202 sets Drive Status Error and Control Done: the drive reports that its capacity is exceeded (PDP-8/E Maintenance Manual, volume 3, Table 11-12, bit 10, p. 11-38, and §11.15.4.10, p. 11-78).

The physical storage organization does not alter the geometry visible to software.

---

## 7. Programmer-Visible State

The controller presents the following programmer-visible registers:

- 12-bit Command Register
- 12-bit Current Address Register
- 12-bit Disk Address Register
- 12-bit Status Register

The controller also presents the RK8E-defined:

- Control Done condition
- Error condition
- controller-busy condition
- interrupt-enable state
- selected-drive state
- 128-word or 256-word transfer selection

The widths, bit assignments, and programmer-visible meanings of the Command Register and Status Register must match the DEC RK8E definitions exactly.

No implementation-specific status bits may be exposed through the RK8E Status Register.

---

## 8. Command Register

The Command Register is 12 bits wide.

The Command Register is loaded by `DLDC`.

The Command Register is cleared by:

- system initialization
- `DCLC`

### 8.1 Bit Assignments

| Bit or field | Name | Meaning |
|---:|---|---|
| `0` | Extended Cylinder Address | Most significant cylinder-address bit |
| `2:1` | Drive Select | Selects emulated drive `0` through `3` |
| `5:3` | Memory Field | Supplies MFB during DMA |
| `6` | Half-Block Transfer | Selects a 128-word transfer when set |
| `7` | Enable Done on Seek Done | Enables Control Done when a seek completes |
| `8` | Interrupt Enable | Enables controller interrupt contribution when Control Done or Error is asserted |
| `11:9` | Function | Selects the disk operation |

### 8.2 Drive Select Encoding

| `COMMAND[2:1]` | Selected drive |
|---:|---:|
| `00` | `0` |
| `01` | `1` |
| `10` | `2` |
| `11` | `3` |

### 8.3 Memory Field Encoding

`COMMAND[5:3]` is interpreted as an unsigned three-bit binary field number.

| `COMMAND[5:3]` | Memory field |
|---:|---:|
| `000` | `0` |
| `001` | `1` |
| `010` | `2` |
| `011` | `3` |
| `100` | `4` |
| `101` | `5` |
| `110` | `6` |
| `111` | `7` |

The selected memory field remains unchanged when the Current Address Register wraps from `7777` to `0000`.

### 8.4 Transfer-Length Selection

| `COMMAND[6]` | Transfer length |
|---:|---:|
| `0` | 256 words |
| `1` | 128 words |

### 8.5 Function Encoding

| `COMMAND[11:9]` | Function |
|---:|---|
| `000` | Read Data |
| `001` | Read All |
| `010` | Set Write Protect |
| `011` | Seek Only |
| `100` | Write Data |
| `101` | Write All |
| `110` | Unused |
| `111` | Unused |

An unused function encoding initiates no disk operation. DLAG with one still makes the controller busy, and nothing ends that until Timeout Error sets Control Done, 280 ms later (PDP-8/E Maintenance Manual, volume 3, §11.15.4.6, p. 11-78). MAINDEC-08-DHRKB expects status `4040` after DLAG with function `111`.

Set Write Protect write-protects the selected drive when DLAG is issued. A later Write Data or Write All on that drive sets Write Lockout Error and stops (PDP-8/E Maintenance Manual, volume 3, §11.11.1.5, p. 11-42). Only the operator clears the protection, with the drive's WT PROT switch on an RK05; DCLC and system initialization do not. The emulated drive's equivalent of the switch is outside this contract. Control Done is set when the drive is protected; DEC does not say, and this is inferred.

### 8.6 Interrupt Contribution

When `COMMAND[8]` is set, the controller asserts its interrupt contribution when:

```text
CONTROL_DONE OR ERROR
```

### 8.7 Seek Completion

When `COMMAND[7]` is set, Control Done is set whenever the selected drive becomes ready to seek, read, or write while the controller is idle, including when DLDC loads the Command Register (section 12).

### 8.8 Extended Cylinder Address

`COMMAND[0]` combines with the cylinder-address bits supplied through the Disk Address Register to select one of the 203 valid RK05-compatible cylinders.

The complete disk-address field mapping is in section 10.

---

## 9. Current Address Register

The Current Address Register is 12 bits wide.

The Current Address Register identifies the memory address used by DMA.

The Current Address Register is loaded by `DLCA`.

For each successful DMA word transfer:

1. The transfer uses the Current Address Register's value as the memory address.
2. The Current Address Register then increments, at TP3 (section 26.6).

The first word of an operation is therefore transferred at the address loaded by `DLCA`. This matches the RK8-E, whose current address register "is also incremented after each memory transfer" (PDP-8/E Small Computer Handbook (1973), RK8-E, "Current Address Register").

After a transfer at `7777`, the Current Address Register wraps to:

```text
0000
```

The memory-field value does not increment when the Current Address Register wraps.

---

## 10. Disk Address Register

The Disk Address Register is 12 bits wide.

The Disk Address Register identifies the requested RK05-compatible disk location.

The Disk Address Register is loaded by `DLAG`.

The Disk Address Register and `COMMAND[0]` select the cylinder, surface, and sector:

| Field | Meaning |
|---|---|
| `COMMAND[0]`, `DAR[11:5]` | Cylinder, `0` through `202`; `COMMAND[0]` is its most significant bit |
| `DAR[4]` | Surface |
| `DAR[3:0]` | Sector |

This is DEC's layout (PDP-8/E Maintenance Manual, volume 3, Figure 11-5, p. 11-7, and §11.11.1.12, p. 11-42). DEC gives the largest valid address as `14537` octal, cylinder 202, with `COMMAND[0]` as its leading bit.

`DLAG` also initiates the operation selected by the Command Register.

---

## 11. Status Register

The Status Register is 12 bits wide.

The Status Register is read by `DRST`.

Reading the Status Register does not clear it.

The Status Register is cleared by:

- `DCLS`
- `DCLC`
- a successful `DLDC`
- system initialization

These clear the latched bits, `STATUS[6:0]` and `STATUS[11]`. `STATUS[7]`, `STATUS[8]`, and `STATUS[10]` show the selected drive's state, so they follow the drive and are not cleared (section 11.1).

### 11.1 Bit Assignments

| Bit | Name | Meaning |
|---:|---|---|
| `0` | Cylinder Address Error | The header word read did not match the cylinder address. Control Done is set |
| `1` | Drive Status Error | DLAG found the selected drive not ready or failed, or the drive reported a write check error or a seek failure (section 19) |
| `2` | Data Request Late | A data break was granted too late and the data buffer overran. The operation stops and Control Done is set |
| `3` | CRC Error | The CRC read from the disk did not match the data. The operation stops and Control Done is set |
| `4` | Write Lockout Error | DLAG started a write on a write-protected drive. Nothing is written, and Control Done is set |
| `5` | Timeout Error | The controller was busy for more than 280 ms, which happens only after DLAG with an unused function (section 8.5). Control Done is set |
| `6` | Control Busy Error | DLAG, DLCA, DLDC, DCLD, or DCLS with `AC[1:0]` = `00` was issued while the controller was busy (sections 15 and 18.2.1) |
| `7` | File Not Ready | The selected drive is not ready. Follows the drive |
| `8` | Seek Fail | The selected drive failed to reach a cylinder. Follows the drive; a recalibration clears it |
| `9` | Not Used | Always reads as `0` |
| `10` | Not Ready to Seek, Read, or Write | The selected drive is seeking or not ready. Follows the drive: set when a seek-only operation or a recalibration starts, cleared when the drive reaches the cylinder |
| `11` | Control Done | The active operation completed or terminated with an error |

Each bit is DEC's (volume 3, Table 11-12, pp. 11-36 to 11-38), whose bit 0 is `STATUS[11]` here. With no drive, the Status Register reads `2200` after a clear: `STATUS[10]` and `STATUS[7]` (MAINDEC-08-DHRKA-E, TST0 and TST4).

### 11.2 Error Condition

The controller-wide Error condition is:

```text
STATUS[0]
OR STATUS[1]
OR STATUS[2]
OR STATUS[3]
OR STATUS[4]
OR STATUS[5]
OR STATUS[6]
```

`STATUS[7]` through `STATUS[11]` do not contribute to Error. This is DEC's error logic (RK8-E engineering drawings, October 1972, drawing D-CS-M7104-0-1, sheet 7, "Status Register Error Detect"). A not-ready drive or a failed seek raises Error only through Drive Status Error, when DLAG is issued (volume 3, Table 11-12, bits 3, 4, and 10). With no drive, DSKP does not skip after initialization, though `STATUS[7]` is set (MAINDEC-08-DHRKA-E, TST1).

### 11.3 Control Done

`STATUS[11]` is set when required by RK8E-compatible behavior, including:

- completion of a data transfer
- the drive's acknowledgement of a seek-only operation or a recalibration (section 15.1)
- the selected drive becoming ready while the controller is idle, when `COMMAND[7]` is set (section 12)
- an error that terminates an active operation

Drive Status Error from a not-ready drive does not set Control Done (section 19).

For a write operation, Control Done must not be set until all accepted write data has been committed to the emulated media.

### 11.4 DSKP Condition

`STATUS[11]` is Control Done (§12) and `STATUS[6:0] != 0` is Error (§13).

During TS4 of `DSKP`, the controller asserts `IO_SKIP_REQ` when:

```text
CONTROL_DONE OR ERROR
```

`DSKP` does not clear the Status Register.

### 11.5 Interrupt Condition

The controller asserts its interrupt contribution when:

```text
COMMAND[8]
AND
(CONTROL_DONE OR ERROR)
```

### 11.6 Unused Bit

`STATUS[9]` is not used and must read as `0`.

The controller must not expose implementation-specific status through this bit.

---

## 12. Control Done

Control Done is set when required by RK8E-compatible behavior, including:

- successful completion of a data transfer
- the drive's acknowledgement of a seek-only operation or a recalibration (section 15.1)
- the selected drive becoming ready while the controller is idle, when `COMMAND[7]` is set
- an error that terminates an active operation

In DEC's logic, Control Done is set whenever the controller returns from busy to idle, except during a DCLR instruction (RK8-E drawings D-CS-M7104-0-1, sheet 7, and D-CS-M7106-0-1, sheet D10). An error that ends an operation returns the controller to idle, so it sets Control Done. DCLC's abort does not, nor does a recalibration of a not-ready drive (section 18.2.3).

DEC's logic also sets Control Done when three conditions become true together: the controller is idle, `COMMAND[7]` is set, and the selected drive is ready to seek, read, or write (RK8-E drawing D-CS-M7104-0-1, sheet 7). A seek or recalibration of the selected drive ends this way. So does a DLDC that leaves `COMMAND[7]` set with a ready drive selected: no drive is selected while the Command Register loads, so the selected drive becomes ready again as the load ends (drawing D-CS-M7105-0-1, sheet D05). MAINDEC-08-DHRKB expects status `4000` straight after DLDC `0200`. Selecting another drive with `COMMAND[7]` set can therefore set Control Done, the hazard DEC describes for overlapped seeks (volume 3, §11.12.5, p. 11-46).

Control Done remains set until cleared by a defined controller operation.

If an operation completes or fails at the same TP as DLDC or DCLS clears Control Done or Error, the completion wins and the bit is set ([Controller Contract §5.1](../04-controller-contract.md#51-event-and-clear-at-the-same-tp)). DCLC is the exception: it aborts the operation, which cancels the completion (section 18.2.2).

Control Done must not be set before all programmer-visible effects of a successful operation have completed.

For a write operation, Control Done must not be set until all accepted data has been committed to the emulated disk image.

---

## 13. Error Condition

The Error condition represents the logical OR of the RK8E-defined active error conditions.

The Error condition is used by:

- `DSKP`
- controller interrupt generation
- operation termination behavior

The controller must not expose implementation-specific storage errors directly.

An implementation-specific failure must be translated into the closest applicable RK8E-visible status and error condition.

When an emulated drive raises Data Request Late, CRC Error, or Cylinder Address Error depends on its timing and media, which the controller design defines (section 2). Timeout Error follows DLAG with an unused function (section 8.5). Each error's effect is section 11.1's.

---

## 14. Interrupt Behavior

The Command Register contains the RK8E interrupt-enable bit.

The controller asserts its interrupt contribution when:

```text
COMMAND[8]
AND
(CONTROL_DONE OR ERROR)
```

The controller does not modify the CPU interrupt-enable state.

Clearing the RK8E Status Register removes the interrupt contribution when neither Control Done nor another qualifying error remains asserted.

---

## 15. Busy Behavior

The controller is busy while an RK8E operation is active.

While busy, the following instructions must not replace the active operation state:

- `DLAG`
- `DLCA`
- `DLDC`
- `DCLD`

If one of those operations is attempted while the controller is busy:

- the requested state change is not performed
- Control Busy Error is set
- the active operation continues
- Control Done is set when the active operation later completes or terminates

This is DEC's list (volume 3, §11.15.4.5, p. 11-78). DCLS while busy is not refused, but it also sets Control Busy Error (section 18.2.1).

### 15.1 Seeks Do Not Keep the Controller Busy

A seek-only operation (Command Register function `011`) and a recalibration (DCLD) occupy the controller only until the drive acknowledges the disk address. An emulated drive acknowledges at the TP that starts a seek-only operation, and at the first TP after the DCLR instruction for a recalibration (section 18.2.3). DEC gives no time for the acknowledgement, and this is inferred. At the acknowledgement:

- Control Done is set
- `STATUS[10]` is set
- the controller is not busy, so the program may start another operation, including a seek on another drive

The drive then seeks on its own. When it reaches the cylinder:

- `STATUS[10]` clears
- Control Done is set again if `COMMAND[7]` (Enable Done on Seek Done) is set

This follows DEC's seek-only sequence: "TRANSFER DONE is set during a Seek Only when DISK ADDRESS ACKNOWLEDGE is received from the drive" (PDP-8/E Maintenance Manual, volume 3, §11.12.4, p. 11-45). The program then clears Done. It either waits for Done again with `COMMAND[7]` set, or polls `STATUS[10]`, which is 0 when the seek is complete. Recalibration, DCLR with AC = `0002`, follows the same sequence to cylinder `000` (volume 3, §11.12.6, p. 11-46; PDP-8/E Small Computer Handbook, 1973, pp. 6-73 and 6-74).

`DCLC` may abort an active operation.

---

## 16. Device 74 IOT Table

| IOT | Mnemonic | Contract |
|---:|---|---|
| `6740` | Undefined | Ignore |
| `6741` | DSKP | Request skip when Control Done or Error is set |
| `6742` | DCLR | Perform the AC-selected clear or recalibrate operation and clear AC |
| `6743` | DLAG | Load Disk Address Register, clear AC, and initiate the selected operation |
| `6744` | DLCA | Load Current Address Register and clear AC |
| `6745` | DRST | Clear AC and read Status Register |
| `6746` | DLDC | Load Command Register, clear AC, and clear Status Register |
| `6747` | DMAN | Clear AC (section 23) |

---

## 17. DSKP

### 17.1 Controller Contract

Nothing occurs during TS1 through TS3.

During TS4, the controller asserts `IO_SKIP_REQ` when:

```text
IOT_ACTIVE
AND
ADDRESS_MATCH
AND
(IOP = 1)
AND
(CONTROL_DONE OR ERROR)
```

DSKP does not modify controller state.

DSKP does not clear Control Done or Error.

---

## 18. DCLR

### 18.1 AC Selection

`DCLR` decodes `AC[1:0]`.

| `AC[1:0]` | Operation | Contract |
|---:|---|---|
| `00` | DCLS | Clear Status Register |
| `01` | DCLC | Clear RK8E controller logic and abort any active controller operation |
| `10` | DCLD | Initiate recalibration of the selected drive to cylinder `000` |
| `11` | DCLS | Clear Status Register, without the Control Busy Error of `00` (section 18.2.1) |

### 18.2 Controller Contract

During TS2:

- the controller asserts `IO_WRITE_REQ`

At TP2, CPU control accepts the write request.

During TS3:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB
- the controller asserts `IO_CLEAR_AC_REQ`
- the controller decodes `DB[1:0]`

At TP3:

- the Status Register clears, for every DCLR function, before the selected function acts
- the selected DCLR operation commits
- AC clears

The Status Register clear follows DEC: DCLS and DCLD clear it (PDP-8/E Small Computer Handbook, 1973, p. 6-72), and after DCLC "the Status Register contains all zeroes" (volume 3, Table 11-11, p. 11-34). Clearing it for a refused DCLD too is inferred.

The selected operation uses the pre-TP3 DB value. The commit is at TP3, not TP4, so that the instruction-completion decision at TP4 sees the cleared Done and Error, and, after DCLC, the deasserted DMA request ([Controller Contract §9.1](../04-controller-contract.md#91-interrupt-contribution)).  
No intermediate selector register is required.

#### 18.2.1 DCLS

At TP3:

```text
STATUS_REGISTER <- 0
CONTROL_DONE <- 0
ERROR <- 0
```

DCLS does not abort an active disk operation. With `AC[1:0]` = `00`, DCLS while the controller is busy then sets Control Busy Error, so Error stays set; with `11` it does not. In DEC's logic, Control Busy Error is set at the start of TP3 for DLAG, DLCA, DLDC, and DCLR with DEC's AC bit 11 clear, which is `AC[0]` here, while the controller is not idle (RK8-E drawing D-CS-M7104-0-1, sheet 7). DEC's text names DCLD (volume 3, §11.15.4.5, p. 11-78); DCLS follows from the same gate.

#### 18.2.2 DCLC

At TP3:

- the active controller operation is aborted
- RK8E controller logic is cleared
- Command Register is cleared
- Status Register is cleared
- Current Address Register is cleared; the Disk Address Register is not (MAINDEC-08-DHRKA-E, TST83 and TST21)
- controller DMA request is deasserted
- controller DMA ownership is released at the next permitted ownership boundary
- pending controller completion is canceled, including one that would commit at this TP

DCLC does not clear or reset the selected emulated drive state.

DCLC is destructive.

Data accepted for a write but not yet committed to the emulated disk may be discarded.

No additional error is raised solely because DCLC discarded uncommitted write data.

#### 18.2.3 DCLD

DCLD is refused while the controller is busy (section 15). At TP3, after the Status Register clear (section 18.2):

- no recalibration starts
- Control Busy Error is set
- the active operation continues
- AC clears

Otherwise, at TP3, after the Status Register clear:

- recalibration of the selected drive to cylinder `000` starts, as a seek (section 15.1)
- `STATUS[10]` is set
- the controller does not become busy

The drive acknowledges at the first TP after the DCLR instruction, and Control Done is set then: DEC's logic does not set Control Done during a DCLR (section 12). The time of the acknowledgement is inferred.

If the selected drive is not ready, no recalibration starts, and Drive Status Error is set instead of Control Done. With no drive, DHRKA reads status `2202` after DCLD (MAINDEC-08-DHRKA-E, TST55).

Recalibration completes asynchronously relative to the initiating IOT.

When recalibration completes:

- the selected drive is positioned logically at cylinder `000`
- `STATUS[10]` clears
- Control Done is set again if `COMMAND[7]` is set

No physical head movement is required by this contract.

---

## 19. DLAG

### 19.1 Controller Contract

During TS3:

- the controller asserts `IO_WRITE_REQ`

At TP3, CPU control accepts the write request.

During TS4:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB
- the controller asserts `IO_CLEAR_AC_REQ`

At TP4, when the controller is idle:

```text
DISK_ADDRESS_REGISTER <- DB
AC <- 0
```

The controller also initiates the operation selected by the Command Register.

If the selected drive is not ready, or has failed a seek (`STATUS[7]` or `STATUS[8]` set):

- Drive Status Error is set
- no operation starts
- Control Done is not set

DEC: "The TRANSFER DONE flag is not set as a result of DRIVE NOT READY" (volume 3, Table 11-12, bit 10, p. 11-38). With no drive, DHRKA reads status `2202` after DLAG (MAINDEC-08-DHRKA-E, TST56).

If the selected drive is still seeking (`STATUS[10]` set, `STATUS[7]` clear), DLAG loads the Disk Address Register but starts nothing, and sets neither an error nor Control Done. DEC's logic starts an operation only when the drive is ready to seek, read, or write (RK8-E drawing D-CS-M7106-0-1, sheet D10). A program waits for the seek to finish (section 15.1) before DLAG.

If the controller is busy:

- Disk Address Register is not loaded
- no new operation is started
- Control Busy Error is set
- the existing operation continues
- AC clears

The pre-TP4 DB value is used.

---

## 20. DLCA

### 20.1 Controller Contract

During TS3:

- the controller asserts `IO_WRITE_REQ`

At TP3, CPU control accepts the write request.

During TS4:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB
- the controller asserts `IO_CLEAR_AC_REQ`

At TP4, when the controller is idle:

```text
CURRENT_ADDRESS_REGISTER <- DB
AC <- 0
```

If the controller is busy:

- Current Address Register is not loaded
- Control Busy Error is set
- the existing operation continues
- AC clears

The pre-TP4 DB value is used.

---

## 21. DRST

### 21.1 Controller Contract

During TS3:

- the controller asserts `IO_CLEAR_AC_REQ`
- the controller asserts `IO_READ_REQ`

At TP3:

```text
AC <- 0
```

CPU control also accepts the read request at TP3.

During TS4:

- CPU control asserts `/DB_READ`
- the controller drives the Status Register onto DB

At TP4:

```text
AC <- AC OR DB
```

Because AC was cleared at TP3:

```text
AC <- DB
```

DRST does not modify controller state.  
DRST does not clear the Status Register.

---

## 22. DLDC

### 22.1 Controller Contract

During TS2:

- the controller asserts `IO_WRITE_REQ`

At TP2, CPU control accepts the write request.

During TS3:

- CPU control asserts `/DB_WRITE`
- the CPU drives AC onto DB
- the controller asserts `IO_CLEAR_AC_REQ`

At TP3, when the controller is idle:

```text
COMMAND_REGISTER <- DB
STATUS_REGISTER <- 0
CONTROL_DONE <- 0
ERROR <- 0
AC <- 0
```

Then, if `COMMAND[7]` is set and the selected drive is ready, Control Done is set (section 12).

If the controller is busy:

- Command Register is not loaded
- Status Register is not cleared
- Control Busy Error is set
- the existing operation continues
- AC clears

The pre-TP3 DB value is used. The commit is at TP3, not TP4, so that the instruction-completion decision at TP4 sees the cleared Done and Error ([Controller Contract §9.1](../04-controller-contract.md#91-interrupt-contribution)).

---

## 23. DMAN

`DMAN` clears AC and has no other effect.

During TS3, the controller asserts `IO_CLEAR_AC_REQ`. At TP3, AC clears.

DEC's maintenance functions are not implemented (PDP-8/E Maintenance Manual, volume 3, §11.11.2, pp. 11-43 and 11-44). They shift the RK8-E's internal CRC, Command, and Surface/Sector registers and its four-word data buffer through Data Buffer 4, which this controller does not reproduce. MAINDEC-08-DHRKA's maintenance tests are therefore out of scope.

---

## 24. Asynchronous Disk Operations

Disk operations initiated by `DLAG` continue after the IOT completes.

The processor may continue instruction execution between granted DMA cycles.

Software determines completion through:

- `DSKP`
- `DRST`
- interrupt service when enabled

The initiating IOT does not wait for the complete disk operation.

---

## 25. Transfer Length

The Command Register selects a transfer length of:

- 128 words
- 256 words

The controller maintains the number of words remaining in the active RK8E operation.

The operation count persists across multiple DMA grants.

The operation completes only after the required number of successful word transfers has occurred or an RK8E-defined terminating error occurs.

With half-block set (section 8.4):

- a read transfers the sector's first 128 words to memory, and not the other 128
- a write takes 128 words from memory and writes zeros in the sector's last 128 words
- Control Done is set at the end of the whole sector, after its CRC

This is DEC's half-block transfer (volume 3, §11.11.1.9, p. 11-42).

---

## 26. DMA Participation

### 26.1 DMA Capability

The RK8E-compatible controller uses DMA.  
The controller occupies one configured DMA priority channel in the range 0 through 14.  
DMA priority 15 is reserved as the no-controller-selected encoding and must not be assigned to the controller.  
DMA priority is independent of device address 74.  
The priority-configuration mechanism is outside this contract.

### 26.2 DMA Request

The controller asserts its configured /DMA_REQ[n] only when:

- an RK8E operation is active
- at least one word requires transfer
- the complete next DMA address is prepared
- the next transfer direction is prepared
- the next disk word is prepared for a disk-read operation
- the controller can capture the next memory word for a disk-write operation

Once selected, the controller must complete exactly one DMA word transfer at TP2.  
The controller must preserve its transfer readiness from request assertion through completion of the selected transfer.

The controller keeps its request asserted while additional immediately transferable words remain.  
At the TP2 that completes the current transfer, the controller deasserts its request when it cannot immediately complete another word transfer, including after the last word.  
The controller reasserts its request when another complete word transfer is prepared.

### 26.3 Grant Acceptance

The controller accepts DMA ownership only when:

```text
/DMA_GRANT = 0
AND
DMA_GRANT_ID = CONTROLLER_DMA_PRIORITY
```

The controller does not accept DMA ownership while DMA_GRANT_ID is 15.  
The controller must not drive DMA-owned interfaces without a matching valid controller selection.

### 26.4 DMA Read from Disk to Memory

For an RK8E disk-read operation, data moves:

```text
controller -> memory
```

The controller:

- supplies MFB from the Command Register memory-field bits
- supplies AB from the Current Address Register
- drives the next disk word onto MDB
- asserts /WR
- deasserts /RD

At TP2:

- memory accepts the word

At TP3:

- the Current Address Register increments (section 26.6)
- the RK8E operation count advances by one word
- the transferred word is complete from the RK8E DMA interface perspective

### 26.5 DMA Write from Memory to Disk

For an RK8E disk-write operation, data moves:

```text
memory -> controller
```

The controller:

- supplies MFB from the Command Register memory-field bits
- supplies AB from the Current Address Register
- asserts /RD
- deasserts /WR

Memory drives MDB.

At TP2:

- the controller accepts the memory word

At TP3:

- the Current Address Register increments (section 26.6)
- the RK8E operation count advances by one word
- the accepted word becomes part of the active disk-write operation

### 26.6 Address Increment

For every successful DMA word transfer, the transfer in TS2 uses the Current Address Register's value, and at TP3:

```text
CURRENT_ADDRESS_REGISTER <-
    (CURRENT_ADDRESS_REGISTER + 1) modulo 4096
```

The increment follows the transfer, as on the RK8-E (section 9).

The memory field remains unchanged when the Current Address Register wraps from `7777` to `0000`.

### 26.7 Bounded DMA Bursts

The RK8E operation count and DMA-arbiter burst count are independent.

The RK8E controller maintains:

- total words remaining in the active disk operation

The DMA arbiter maintains:

- words transferred during the current grant

An active RK8E operation may span multiple DMA grants.

When the arbiter terminates a grant because the configured burst limit is reached:

- the RK8E operation remains active
- the RK8E operation count is preserved
- the Current Address Register is preserved
- the controller keeps or later reasserts its DMA request while work remains
- the controller participates in normal re-arbitration

### 26.8 DMA Completion

One DMA major-state cycle transfers at most one RK8E word.

A word is counted only after a successful TP2 memory transfer and the corresponding TP3 count update.

A failed or uncommitted transfer must not advance:

- Current Address Register
- RK8E operation count
- Control Done state

### 26.9 DMA Grant Loss

When the controller-facing grant ends:

- the controller releases MFB
- the controller releases AB
- the controller releases MDB when applicable
- the controller releases /RD
- the controller releases /WR

The active RK8E disk operation remains pending when additional words remain.

---

## 27. Write Completion and Data Integrity

A disk-write operation is complete only after all accepted words have been committed to the emulated disk.

Control Done must not be set while accepted write data remains uncommitted.

Normal grant termination does not discard accepted write data.

The following operations may destructively cancel uncommitted write data:

- system initialization
- `DCLC`

When either destructive operation occurs:

- the active write is aborted
- uncommitted write data may be discarded
- no additional error is required solely because the destructive clear discarded the data

---

## 28. System Initialization

The controller enters its initialized state when /INITIALIZE is asserted.

System initialization clears:

- RK8E controller logic
- Command Register
- Current Address Register
- Disk Address Register
- Status Register
- Control Done
- Error
- controller DMA request
- active controller operation
- pending controller completion

System initialization also resets the emulated RK05 drive-control state, except write protection (section 8.5).

System initialization does not:

- erase an emulated disk image
- reformat media
- alter committed disk data

System initialization is destructive to active operations.

Uncommitted write data may be discarded without an additional error indication.

The controller responds to /INITIALIZE regardless of IOT_ACTIVE, address match, IOP, interrupt state, DMA request state, or DMA grant state.  
The initialized state commits at the TP ending the /INITIALIZE assertion.  
/INITIALIZE overrides all other controller actions that would otherwise commit at that TP.  
No other controller action commits at that TP.

---

## 29. DCLC and System Initialization Distinction

`DCLC` clears RK8E controller state but does not reset the selected emulated RK05 drive-control state.

System initialization clears both:

- RK8E controller state
- emulated RK05 drive-control state

Neither operation erases committed media contents.

---

## 30. Bootstrap Compatibility

### 30.1 Default Bootstrap Drive

The standard bootstrap drive is drive `0`.

Drive `0` must present valid RK05-compatible media for a successful bootstrap.

The mapping of drive `0` to physical storage is outside this contract.

### 30.2 Bootstrap Initial State

After system initialization, with drive 0 ready:

```text
COMMAND_REGISTER = 0000
CURRENT_ADDRESS_REGISTER = 0000
DISK_ADDRESS_REGISTER = 0000
STATUS_REGISTER = 0000
```

The controller is idle.

The controller DMA request is inactive.

### 30.3 Bootstrap Operation

The standard RK8E bootstrap may issue `DLAG` with:

```text
AC = 0000
```

This selects the RK8E operation and disk location represented by the cleared Command Register and cleared disk-address value.

The bootstrap-visible source location is:

- drive 0
- cylinder 0
- surface 0
- sector 0

Because the Current Address Register increments after each DMA transfer (section 9), the first transferred word is written to:

```text
memory field 0
address 0000
```

The standard bootstrap relies on this: it ends in a `JMP .` (PDP-8/E Maintenance Manual, volume 3, §11.12.3, p. 11-45), at `0031` in the commonly used listing (SIMH `pdp8_rk.c`, a secondary source), which the incoming sector overwrites.

The remainder of the sector is transferred into sequential memory locations using the RK8E Current Address rules.

### 30.4 Bootstrap Completion

Control Done is set only after the required bootstrap transfer has completed successfully.

Missing, unavailable, invalid, or unreadable drive-0 media must produce RK8E-compatible not-ready or error behavior.

The controller must not silently substitute zero-filled data for unavailable bootstrap media.

---

## 31. Interrupt-Service Interface

The RK8E-compatible controller contributes an interrupt request when:

- Command Register interrupt enable is set
- Control Done or Error is asserted

The interrupt service routine identifies a pending RK8E interrupt condition using DSKP.

DSKP requests a skip when either:

- Control Done is set
- Error is set

DSKP does not clear Control Done, Error, or the Status Register.

The interrupt service routine may use DRST to read the Status Register and determine the controller state responsible for the request.

DRST does not clear:

- the Status Register
- Control Done
- Error
- the controller interrupt condition

The interrupt condition is removed when the qualifying state is cleared or interrupt generation is disabled through an existing controller operation.

The existing operations that may clear the qualifying state are:

- DCLS clears the Status Register, Control Done, and Error.
- DCLC clears the controller logic, Command Register, Status Register, Control Done, and Error and aborts the active operation.
- A successful DLDC loads the Command Register and clears the Status Register, Control Done, and Error.

DCLC is destructive to an active controller operation. It must not be used as a routine interrupt acknowledgement when the active operation must continue.

A successful DLDC also establishes the subsequent controller interrupt-enable state from the newly loaded Command Register. Loading a Command Register value with the interrupt-enable bit clear disables further controller interrupt contribution.

If an operation remains active after status is cleared, later completion or a later error may establish Control Done or Error again. If the Command Register interrupt-enable bit remains set, that condition produces another interrupt request.

This section coordinates the existing controller operations for interrupt-service use. The individual instruction, status, abort, completion, and busy-state definitions remain authoritative for their complete behavior and timing.

---

## 32. Unsupported Operations

`6740` is unsupported.

An unsupported operation produces:

- no DB drive
- no DB capture
- no `IO_CLEAR_AC_REQ`
- no `IO_SKIP_REQ`
- no controller state change
- no register change
- no interrupt effect
- no DMA effect

Device addresses `73` and `75` are not part of this controller.

---

## 33. Implementation Boundary

The controller implementation must satisfy this contract but may choose its own:

- internal buffering
- internal state machines
- SD or CF interface
- backing-image representation
- disk-image selection mechanism
- card filesystem
- caching
- write aggregation
- CRC implementation
- geometry-translation logic
- component selection
- DMA-priority configuration mechanism
- device-address configuration mechanism

None of those choices may alter the programmer-visible behavior defined in this document.
