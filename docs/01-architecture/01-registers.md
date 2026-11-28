# Register Model Specification

## 1. Purpose
Defines all system state.

All stable values in the system must reside in registers.

Every register has a capture rank and an output rank ([Timing Architecture §7.6](../09-timing/02-timing-architecture.md#76-rule-6--two-ranks)). A load at TPn captures at that TP's leading edge and becomes visible as the TP ends. The widths below are the architectural widths, of one rank.

---

## 2. Architectural Registers
- AC: [Accumulator](#ac--accumulator)
- DF: [Data Field](#df--data-field)
- IE: [Interrupt Enable](#ie--interrupt-enable)
- IF: [Instruction Field](#if--instruction-field)
- L:  [Link](#l--link)
- MQ: [Multiplier Quotient](#mq--multiplier-quotient)
- PC: [Program Counter](#pc--program-counter)
- FP_SR: [Switch Register](#fp_sr--switch-register)


---

## 3. Control-Visible State
- CIFP: [Change Instruction Field Pending](#cifp--change-instruction-field-pending)
- HLT_REQ: [Halt Request](#hlt_req--halt-request)
- II: [Interrupt Inhibit](#ii--interrupt-inhibit)
- IR: [Instruction Register](#ir--instruction-register)
- MS: [Major State](#ms--major-state)
- RUN: [Run State](#run--run-state)
- SKIP: [Skip](#skip--skip)

---

## 4. Internal Registers
- DIF: [Deferred Instruction Field](#dif--deferred-instruction-field)
- EA_ADDR: [Effective Address (Address Portion)](#ea_addr--effective-address-address-portion)
- IB: [Interrupt Buffer](#ib--interrupt-buffer)
- IOT_TRANSFER: [IOT Transfer Pending](#iot_transfer---pending-external-iot-transfer)
- MA: [Memory Address](#ma--memory-address)
- MAPR: [Mapping Register](#mapr--mapping-register)
- MB: [Memory Buffer](#mb--memory-buffer)

---

## 5. Register Definitions (Alphabetical)

### AC – Accumulator
Width: 12 bits

Role: Primary arithmetic and logical operand/result register

Visibility: Global

Invariants:
- Holds the canonical 12-bit result of the last completed operation
- Forms a composite 13-bit value with L for arithmetic and shifts
- Stable outside EXECUTE, except at the FETCH TP3 of an OPR and when cleared by the START or CLEAR console operation while halted

Constraints:
- Modified only during EXECUTE, at the FETCH TP3 of an OPR (`OPR_PASS`), or by the START or CLEAR console operation while halted
- Must not be written during DEFER, or during FETCH except at that TP3
- All operations affecting AC must define L behavior if carry/borrow arises

Writers:
- ALU result path
- OPR pass unit (Group 1 OPR: CLA, CMA, IAC, rotates, BSW, [Group 1 Execution](../03-microarchitecture/07-opr/01-group1-execution.md); Group 2 OPR: CLA, OSR, [Group 2 Execution](../03-microarchitecture/07-opr/02-group2-execution.md); Group 3 OPR: CLA, MQA, MQL, SWP, [Group 3 Execution](../03-microarchitecture/07-opr/03-group3-execution.md))
- IOT execution: GTF (`GTF_FLAGS_TO_AC`); RDF, RIF, RIB (`DF_TO_AC`, `IF_TO_AC`, `IB_TO_AC`); an external-IOT read (`DB_READ_TO_AC`, at TP3 or TP4); an external-IOT clear request (`AC_CLEAR`, at TP2 to TP4)
- DCA (`AC_CLEAR`, EXECUTE TP4)
- System initialization (CAF, front-panel CLEAR, including the CLEAR that ends the power-on reset; AC_CLEAR micro-operation)
- Console START (AC_CLEAR micro-operation)

---

### CIFP – Change Instruction Field Pending

Width: 1 bit

Role: Records that a deferred instruction-field change is pending, awaiting the next JMP or JMS.  

Visibility: Control-visible  

Invariants:
- Set from execution of CIF, RMF, or RTF until the deferred field is applied at the next JMP/JMS
- While set, interrupt recognition is inhibited by holding `II` set across the deferred-field-change interval. There are two exceptions: after START (see the II constraints), and between TP3 and TP4 of the JMP that applies the field, which clears II at TP3 and loads IF at TP4  

Constraints:
- Set only by CIF, RMF, or RTF execution
- Cleared when JMP or JMS applies the pending field, during interrupt entry, or by Load Address
- Must not be directly modified by datapath logic  

Writers:
- IOT execution (CIF, RMF, or RTF; CIFP_SET micro-operation)
- The JMP or JMS that applies the field, at the TP given in [Interrupt Enable and Inhibit §12](../08-interrupts-and-skip/03-interrupt-enable-and-inhibit.md#12-deferred-field-application) (CIFP_CLEAR micro-operation)
- Interrupt entry (CIFP_CLEAR micro-operation)
- Console Load Address (CIFP_CLEAR micro-operation)

---

### DF – Data Field

Width: 3 bits

Role: Upper field for operand memory addressing

Visibility: Global

Invariants:
- Supplies the field for the final operand access of indirect MRI operations
- May differ from IF

Constraints:
- Modified only by the writers listed below: field-control and processor-state restoration instructions, interrupt entry, and LOAD ADDRESS
- Must remain stable during a memory access sequence  

Writers:
- IOT execution (CDF; IR_DF_TO_DF)
- IOT execution (RMF; IB_TO_DF)
- IOT execution (RTF; AC_TO_DF)
- Console Load Address (FP_DF_TO_DF)
- Interrupt entry (DF_CLEAR)

---

### DIF – Deferred Instruction Field
  
Width: 3 bits  

Role: Holds a pending instruction field value awaiting transfer to IF at the next JMP or JMS.  This register implements the deferred field-change behavior required for CIF, RMF, and RTF.  

Visibility: Internal (control-managed)  

Invariants:
- Equal to `IF` except while a deferred instruction-field change is pending
- When a deferred instruction-field change is pending, its value is applied to `IF` at the next JMP or JMS

Constraints:
- Loaded by CIF from IR, RMF from IB, RTF from AC[5:3], and Load Address from FP_IF
- Cleared at interrupt entry
- Applied to IF only at the JMP or JMS that concludes a pending deferred field change, at the TP given in [Interrupt Enable and Inhibit §12](../08-interrupts-and-skip/03-interrupt-enable-and-inhibit.md#12-deferred-field-application)
- Must not change during FETCH, DEFER, or EXECUTE except at the defined load, clear, and apply points  

Writers:
- IOT execution (CIF; IR_IF_TO_DIF)
- IOT execution (RMF; IB_TO_DIF)
- IOT execution (RTF; AC_TO_DIF)
- Console Load Address (FP_IF_TO_DIF)
- Interrupt entry (DIF_CLEAR)

---

### EA_ADDR – Effective Address (Address Portion)

Width: 12 bits

Role: Holds the 12-bit address portion of the effective address.

The full logical effective address is a composite:

EA = (EA_FIELD, EA_ADDR)

Where:
- EA_ADDR is the 12-bit value stored in this register
- EA_FIELD is IF or DF, selected via MFB_SRC, and is not stored here

No register stores the combined value; EA is a composite concept, not a register.

Visibility: Internal

Invariants:
- Fully resolved before operand access
- Stable prior to EXECUTE

Constraints:
- Computed during FETCH/DEFER only
- Resolution may include indirect and auto-increment effects
- Must not change during EXECUTE

Writers:
- Address calculation logic: IR[6:0], with the page from MA[11:7] or zero (FETCH TP3)
- Indirect resolution path

---

### FP_SR – Switch Register
Width: 12 bits

Role: External input register from front panel

Visibility: External (read-only to CPU)

Invariants:
- Captured with the other panel inputs at every TP while running, and when a console command is accepted while halted ([External Inputs §2](../04-control/10-control-input-definitions/04-external-inputs.md#2-timing-model))
- Stable from one capture to the next

Constraints:
- Cannot be written by CPU
- Used only by OSR and by the LOAD ADDRESS and DEPOSIT console operations

Writers:
- External hardware only

---

### HLT_REQ – Halt Request

Width: 1 bit

Role: Records that a halt has been requested and is pending consumption at an instruction-completion boundary.

Visibility: Control-visible

Invariants:
- Set when a halt is requested (STOP switch or HLT instruction)
- Remains set until the pending halt is consumed at an instruction-completion boundary
- Changes only at a TP: a HLT is captured at FETCH TP3, STOP at any TP before instruction completion, and the request is consumed at instruction completion

Constraints:
- Updated only from HLT_REQ_NEXT (sequencing control), committed at TP
- Set by the STOP command and by the HLT instruction
- Cleared when the pending halt is consumed (RUN transitions to 0)
- Cleared by the power-on reset
- Must not be directly modified by datapath logic or μops

Writers:
- Sequencing control (HLT_REQ_NEXT)

---

### IB – Interrupt Buffer

Width: 6 bits

Role: Holds the instruction and data fields (IF, DF) saved at interrupt entry, the save field.  Serves as the source for RIB (read into AC), GTF (AC[5:0] of the processor flags word), and RMF (restore to IF/DF).

Bit layout:
- IB[5:3] = saved IF
- IB[2:0] = saved DF

Visibility: Internal (control-managed)

Invariants:
- Captures IF and DF at interrupt entry
- Stable from interrupt entry until the next interrupt entry

Constraints:
- Written only at interrupt entry; not initialized at power-on or by system initialization, so undefined until the first interrupt entry
- Read only by RIB, GTF, and RMF

Writers:
- Interrupt entry control (IF_DF_TO_IB)

---

### IE – Interrupt Enable
Width: 1 bit

Role: Global interrupt gating flag

Visibility: Global

Invariants:
- Determines whether interrupts are recognized
- Changes only at a TP, by the writers listed below; it is not constant across every instruction

Constraints:
- Set only by ION or RTF
- Cleared by IOF, SKON, interrupt entry, system initialization (CAF, front-panel CLEAR, and the CLEAR that ends the power-on reset), or console START
- Changes only at defined TP events

Writers:
- IOT execution (ION or RTF; IE_SET micro-operation)
- IOT execution (IOF or SKON; IE_CLEAR micro-operation)
- Interrupt entry (IE_CLEAR micro-operation)
- System initialization (CAF, front-panel CLEAR, including the CLEAR that ends the power-on reset; IE_CLEAR micro-operation)
- Console START (IE_CLEAR micro-operation)

---

### IF – Instruction Field
Width: 3 bits

Role: Upper field for instruction fetch addressing

Visibility: Global

Invariants:
- Supplies high-order bits of instruction fetch address
- Supplies high-order bits for direct MRI access and indirect pointer access
- Constant for the duration of an instruction cycle, except that a JMP or JMS applies a pending deferred field change, at the TP given in [Interrupt Enable and Inhibit §12](../08-interrupts-and-skip/03-interrupt-enable-and-inhibit.md#12-deferred-field-application)
- Also changed outside an instruction: cleared at interrupt entry, and loaded by the LOAD ADDRESS console operation

Constraints:
- Modified only by the writers listed below: a JMP or JMS applying a deferred field change, interrupt entry, and LOAD ADDRESS
- Must not change except where a JMP or JMS applies a pending deferred field change, at interrupt entry, or at LOAD ADDRESS

Writers:
- Field instruction control logic (DIF_TO_IF)
- Interrupt entry (IF_CLEAR)
- Console LOAD ADDRESS (FP_IF_TO_IF)

---

### II – Interrupt Inhibit
Width: 1 bit

Role: Interrupt recognition gating flag

Visibility: Control-visible

Invariants:  
- Prevents interrupt recognition when set  
- Used in conjunction with IE to determine interrupt eligibility  
- Changes only at the set and clear points listed below

Constraints:
- Set only by ION, CIF, RMF, and RTF instructions
- Cleared during FETCH when no deferred instruction-field change is pending (CIFP = 0), by a JMP or JMS that applies a pending field change (at FETCH TP3 of a direct JMP, DEFER TP3 of a JMP I, or EXECUTE TP1 of a JMS), and by the START console operation
- START clears II and leaves CIFP set. This is harmless: START also clears IE, and ION sets II again before interrupts can be enabled, after which FETCH TS1 does not clear it while CIFP is set. The pending field is still applied by the next JMP or JMS, as on the PDP-8/E, whose next JMP or JMS loads IF from its instruction buffer.
- Must not be directly modified by datapath logic  

Writers:
- IOT execution (ION, CIF, RMF, or RTF; II_SET micro-operation)
- FETCH execution (II_CLEAR micro-operation)
- JMP or JMS applying a pending field change (II_CLEAR micro-operation)
- Console START (II_CLEAR micro-operation)

---

### IOT_TRANSFER - Pending External-IOT Transfer

Width: 2 bits  
Role: Preserves an accepted external-IOT DB transfer request for execution during the immediately following TS.  
Visibility: Internal

Encoding:

```text
00 = no pending DB transfer
01 = pending device-to-CPU read
10 = pending CPU-to-device write
11 = invalid
```

Invariants:

- `IOT_TRANSFER` is loaded at TP2 or TP3 when an external-IOT transfer request is accepted.
- An accepted `IO_READ_REQ` loads `01`.
- An accepted `IO_WRITE_REQ` loads `10`.
- No accepted transfer request loads `00`.
- Encoding `11` must never be loaded.
- The value remains stable throughout the following transfer TS.
- A transfer accepted at TP2 executes during TS3 and commits at TP3.
- A transfer accepted at TP3 executes during TS4 and commits at TP4.
- The completed transfer is cleared or replaced at its commit TP.

Constraints:

- `IOT_TRANSFER` records transfer direction only.
- It does not contain DB data.
- It does not identify the selected controller.
- It does not drive DB. `/DB_READ` and `/DB_WRITE` are decoded from it and presented within `DB_VALID` ([Architectural Control Signals §3.2](../04-control/20-control-output-definitions/02-architectural-control-signals.md#32-timing-model)).
- It must not persist beyond the external-IOT EXECUTE major state.
- Set to `00` by the power-on reset.

Writers:

- external-IOT request-acceptance control at TP2 or TP3
- external-IOT completion control at TP3 or TP4

Consumers:

- `/DB_READ` generation during the transfer TS
- `/DB_WRITE` generation during the transfer TS
- `DB_READ_TO_AC` selection at the transfer commit TP
- the CPU's drive of AC onto DB during the transfer TS

---

### IR – Instruction Register
Width: 12 bits

Role: Holds the current instruction being executed

Visibility: Control-visible

Invariants:
- Contains the instruction for decode and execution
- Valid from FETCH TP2; stable from FETCH TP2 through the instruction's last major state

Constraints:
- Loaded only at FETCH TP2
- Must not change after decode begins

Writers:
- Memory data bus (MDB), at FETCH TP2, in parallel with MB

---

### L – Link
Width: 1 bit

Role: Carry/extend bit for AC; participates in shifts, arithmetic, and explicit bit ops

Visibility: Global

Invariants:
- Represents the 13th bit of AC:L during arithmetic
- Always defined after any instruction that targets it
- Stable outside EXECUTE, except at the FETCH TP3 of a Group 1 OPR (a Group 2 or Group 3 OPR reloads L unchanged at its FETCH TP3) and when cleared by the START or CLEAR console operation while halted

Constraints:
- Modified only during EXECUTE, at the FETCH TP3 of a Group 1 OPR (`OPR_PASS`), or by the START or CLEAR console operation while halted
- May be updated by:
  - ALU carry (a carry out of the most significant AC bit complements L)
  - Rotate operations
  - Explicit OPR instructions (CLL, CML, STL)
  - RTF processor-state restoration
  - System initialization (CAF, front-panel CLEAR, including the CLEAR that ends the power-on reset; L_CLEAR micro-operation)
  - Console START (L_CLEAR micro-operation)
- Multiple updates must follow defined micro-op ordering

Writers:
- ALU link output (ADD; [ALU Evaluation](../04-control/20-control-output-definitions/01-microarchitectural-control-signals.md#731-alu-evaluation))
- OPR pass unit link output (Group 1 OPR: CLL, CML, IAC carry, rotates)
- IOT execution (RTF; AC_TO_L)
- System initialization (CAF, front-panel CLEAR, including the CLEAR that ends the power-on reset; L_CLEAR micro-operation)
- Console START (L_CLEAR micro-operation)

---

### MA – Memory Address
Width: 12 bits

Role: Address presented to memory

Visibility: Internal

Invariants:
- Holds valid address before memory access
- Reflects either PC-derived or EA-derived address

Constraints:
- Loaded only during address generation phases
- Must remain stable during memory cycle
- MA is the CPU's source of memory addresses, except for EXAMINE and DEPOSIT, which address memory from PC (`AB_SRC` = PC); during DMA the selected controller drives AB

Writers:
- PC path (instruction fetch, FETCH TP1; `PC_TO_MA`)
- EA path (operand or pointer access, TP1 of DEFER or EXECUTE; `EA_ADDR_TO_MA`)
- Interrupt entry (`MA_CLEAR`, INTERRUPT TP1)
- Console EXAMINE and DEPOSIT (`PC_TO_MA`)

Consumers:
- AB (the memory address)
- The EA formation unit: MA[11:7] supplies the current page. MA holds the instruction's address (IA) from FETCH TP1 until the TP1 of DEFER or EXECUTE reloads it; an IOT's EXECUTE does not reload it

---

### MAPR – Mapping Register
Width: 8 bits

Role: Holds the mapping ROM entry for the current TS of EXECUTE, so that the mapping ROM is evaluated one TS ahead and lies outside the control-store timing path ([Control Store Organization §5.4](../04-control/08-control-store-organization.md#54-mapping-register-and-execute-selection))

Visibility: Internal (control store)

Encoding:

```text
MAPR[4:0] = variant
MAPR[6:5] = overlay group
MAPR[7]   = sequencer decode
```

Invariants:
- During TS n, holds the mapping ROM entry for EXECUTE TS n of the current IR
- Holds the TS1 entry of the held instruction while halted
- Used only while MS_EFF_IS_EXECUTE = 1

Constraints:
- Loaded at every main-sequence TP (TP1 to TP4)
- Not loaded at TP_FP
- Not loaded by any micro-operation; it is not a control-word target
- Power-on value undefined; not used before the first EXECUTE, which follows a FETCH TP4 because the power-on reset leaves the processor halted in FETCH

Writers:
- Mapping ROM output, addressed by IR and the current TS

Consumers:
- EXECUTE selection forming VARIANT, DP_OVL_SEL, and IR_SEQ

---

### MB – Memory Buffer
Width: 12 bits

Role: Data interface register between CPU datapath and memory system

Visibility: Internal

Invariants:
- Holds the value to be written to memory during write cycles
- Holds the value returned from memory during read cycles
- Represents the only architecturally visible staging point for memory data, except IR, which also loads the instruction word from MDB at FETCH TP2
- Stable whenever either CPU or memory is actively consuming its value

Constraints:
- Must be stable:
  - During memory read data return (memory → MB)
  - During memory write (MB → memory)
  - During CPU consumption (MB → internal datapath)
- Loaded by:
  - Memory read operations
  - CPU datapath prior to memory write
- Must not change while:
  - Memory strobe is active
- Cannot be bypassed for architecturally visible memory transfers, except by IR's instruction load (MDB_TO_IR) and the console DEPOSIT write (`MEM_WRITE_FROM_FP_SR`)
- A DMA transfer does not use MB: the selected controller drives AB, MFB, and MDB itself ([DMA Execution §2](../03-microarchitecture/10-dma-execution.md))

Writers:
- Memory data return path
- CPU internal bus (store operations)
- Console DEPOSIT (`FP_SR_TO_MB`, directly from FP_SR)

Consumers:
- CPU datapath (operand use)
- Memory system (write cycles)

Note: during instruction fetch, IR captures MDB at the same TP as MB, and MB still holds the instruction word.

---

### MS – Major State
Width: 3 bits

Role: Encodes processor phase (FETCH, DEFER, EXECUTE, INTERRUPT, DMA)

Visibility: Control

Invariants:
- Exactly one state active at a time
- Transitions follow defined state machine

Constraints:
- Changes only at TP4 while running; while halted, at the console TP of START, EXAMINE, or DEPOSIT; and set to FETCH by the power-on reset
- Loaded from MS_NEXT at a TP only when MS_LOAD = 1; held otherwise. While halted, only START, EXAMINE, and DEPOSIT load it, with FETCH
- Not directly influenced by datapath combinational logic
- Codes 0 to 4 are used; 5 to 7 are reserved (`MS_EFF` uses 7 for HALTED)

Writers:
- Control state machine (MS_NEXT, enabled by MS_LOAD)

---

### MQ – Multiplier Quotient
Width: 12 bits

Role: Multiplier Quotient register. With no EAE implemented, it is used only by the Group 3 OPR instructions (MQA, MQL, SWP)

Visibility: Global

Invariants:
- Holds the value last loaded by MQL or SWP
- Remains unchanged when not explicitly used; a Group 3 OPR without MQL reloads it unchanged at its FETCH TP3

Constraints:
- Modified only by defined instructions, or by the START console operation while halted
- Must not be altered by general ALU operations

Writers:
- OPR pass unit MQ output (Group 3 OPR at FETCH TP3: MQL, SWP; OPR_PASS_TO_MQ micro-operation)
- Console START (MQ_CLEAR micro-operation)

---

### PC – Program Counter
Width: 12 bits

Role: Holds the address of the next instruction to be fetched

Visibility: Global

Invariants:
- Forms the instruction fetch address when combined with IF
- Represents the next sequential instruction unless modified by control flow
- Incremented at FETCH TP1. From then on it holds the address of the next sequential instruction
- Always contains a valid address within the current instruction field

Constraints:
- Incremented at FETCH TP1; MA loads the pre-increment PC at the same TP
- After FETCH TP1, modified only by:
  - Conditional skip (increment: Group 2 OPR at FETCH TP4; ISZ and skip IOTs in EXECUTE)
  - Direct JMP (load, FETCH TP3)
  - JMP I (load, DEFER TP4)
  - JMS (EXECUTE: store return address, then load)
  - Interrupt entry (load 0001, PC_SET_1)
  - Console operations while halted: LOAD ADDRESS (FP_SR_TO_PC), and EXAMINE and DEPOSIT (PC_INC)
- Must not change during DEFER except at the TP4 of a JMP I
- Update must complete before next FETCH TS1

Writers:
- PC + 1 increment path (ALU_RESULT loaded directly when PC_INC = 1; [PC_INC](../04-control/20-control-output-definitions/01-microarchitectural-control-signals.md#pc_inc))
- Control flow load paths: the EA formation unit (direct JMP); the IDB, from MB (JMP I) or EA_ADDR (JMS)

---

### RUN – Run State

Width: 1 bit

Role: Indicates whether normal instruction sequencing is active.

Visibility: Control-visible

Invariants:
- When RUN = 1, the processor executes the normal major-state sequence
- When RUN = 0, normal instruction sequencing is inactive and console operations may be performed
- Preserves all other architectural state while halted
- Changes only at a TP4, where a halt commits, or at the console TP of START or CONTINUE

Constraints:
- Updated only from RUN_NEXT (sequencing control), committed at TP
- Set to 1 by START and CONTINUE
- Set to 0 when a pending halt is consumed at an instruction-completion boundary, and at the completion boundary defined by Single Instruction and Single Step modes
- Set to 0 by the power-on reset ([Timing Terminology §3.4](../09-timing/01-terminology.md#34-power-on-reset))
- Must not be directly modified by datapath logic or μops

Writers:
- Sequencing control (RUN_NEXT)

---

### SKIP – Skip

Width: 1 bit

Role: Holds a Group 2 OPR's skip decision from FETCH TP3, where it is made, to FETCH TP4, where it increments PC.

Visibility: Control-visible

Invariants:
- Meaningful only in FETCH TS4 of the Group 2 OPR that loaded it; its value at any other time has no effect
- Power-on value undefined; it is not read before it is loaded

Constraints:
- Loads `OPR_SKIP_REQ` at every main-sequence TP (TP1 to TP4), as `MAPR` does; it does not load at the console TP (`TP_FP`). No control-word field enables it.
- `OPR_SKIP_REQ` is 0 except in a Group 2 OPR, and only the value loaded at that instruction's FETCH TP3 is used. The PDP-8/E's SKIP flip-flop likewise has no microcode control: gating sets it at TP3 when a skip condition holds, and TP1 of every FETCH resets it (PDP-8/E Maintenance Manual, volume 1, §3.38, p. 3-140).
- `OPR_SKIP_REQ` is formed from the AC and L held before that TP, so a CLA committed at the same TP does not affect it
- Must not be modified by any other μop

Writers:
- Group 2 skip logic (`OPR_SKIP_REQ`; [Group 2 Execution](../03-microarchitecture/07-opr/02-group2-execution.md))

