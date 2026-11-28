# IR-Derived Fields

## 1. Purpose

Defines all control input signals derived from the Instruction Register (IR).

These signals:

- provide a complete, explicit decode surface
- are purely combinational functions of IR
- expose instruction semantics at bit-level resolution

They are used by:

- control evaluation
- condition logic
- micro-operation selection

They do not:

- perform control flow
- execute behavior
- depend on FLAGS or EXT

Related:
- [Control Model](../01-control-model.md)
- [Micro-Operations](../../03-microarchitecture/02-micro-operations.md)

### 1.1 Derivation Notation

Each `**Derivation:**` block defines its signal as a combinational function of IR, in this notation:

| Form | Meaning |
|---|---|
| `IR[n]` | IR bit `n`; bit 11 is the most significant |
| `IR[h:l]` | IR bits `h` down to `l`, as a binary value |
| `NAME` | another IR-derived signal defined in this document |
| `x == b`, `x = b` | `x` equals the binary literal `b`, which has the width of `x` |
| `IR[n]`, `NAME` used as a condition | the value is 1 |
| `AND`, `OR`, `NOT`, `( )` | logic; `NOT` binds tightest, then `AND`, then `OR` |
| `{e2, e1, e0}` | a multi-bit value whose bits are the listed 1-bit conditions or binary literals `0` or `1`, most significant first |
| `NAME = expression` | defines `NAME`; a field-extraction signal is defined as `IR[h:l]` |
| `//` | begins a comment; the rest of the line is ignored |

Derivations are machine-read by the ROM-generation tools. Anything that is not part of the function, such as an octal instruction code, must be written as a comment.

---

## 2. Signal Classes

### 2.1 Instruction Classes

Divide the instruction space based on opcode field `IR[11:9]`.

Encodings:

- 000–101 → MRI (Memory Reference Instructions)
- 110     → IOT (I/O Transfer)
- 111     → OPR (Operate)

Properties:

- exactly one flag must be asserted
  - `EXACTLY_ONE(IR_IS_MRI, IR_IS_IOT, IR_IS_OPR)`
- mutually exclusive and exhaustive

---

### 2.2 Addressing Mode Flags

Define addressing interpretation for MRI instructions.

Encodings:

- IR[8] → direct / indirect  
- IR[7] → current page / zero page  

Possible addressing modes:

- direct + current page  
- direct + zero page  
- indirect + current page  
- indirect + zero page  

Valid only when `IR_IS_MRI = 1`.

---

### 2.3 OPR Class Flags

Partition OPR instructions into groups:

- Group 1 → IR[8] = 0  
- Group 2 → IR[8] = 1 AND IR[0] = 0  
- Group 3 → IR[8] = 1 AND IR[0] = 1  

Properties:

- mutually exclusive
  - `AT_MOST_ONE(IR_OPR_GROUP1, IR_OPR_GROUP2, IR_OPR_GROUP3)`
- define interpretation of remaining bits

---

### 2.4 OPR Bit Flags

Represent individual operations encoded in IR bits.

Group 1:

- CLA, CLL, CMA, CML, IAC, rotate

Group 2:

- CLA, SMA, SZA, SNL, OSR, HLT
- skip mode

Group 3:

- CLA, MQA, MQL (MQA and MQL together: SWP)

---

### 2.5 Memory Management

Represent evaluation of IOT instructions for specific memory management instructions

Matches:
- CDF
- CIF
- RDF
- RIF
- RIB
- RMF

---

### 2.6 Processor IOT Detection
  
Represents evaluation of device-0 processor IOT instructions.

Matches:
- GTF
- RTF
- SRQ
- CAF

---

### 2.7 IOT Device Classes

Divide IOT instructions by device address:

- IR_IS_MEMEXT_IOT → devices 20–27, memory extension control (internal)
- IR_IS_EXTERNAL_IOT → every device other than 00 and 20–27 (external controller)

Device 00 (processor control) has no class flag of its own; it is `IR_IS_IOT AND (IR_IOA == 000000)`.

Properties:

- mutually exclusive
  - `AT_MOST_ONE(IR_IS_MEMEXT_IOT, IR_IS_EXTERNAL_IOT)`

---

### 2.8 Field Extraction Signals

Expose raw IR fields:

- IR_ADDR → IR[6:0]
- IR_DF → IR[5:3]
- IR_IOA → IR[8:3]
- IR_IOT_OP → IR[2:0]
- IR_IF → IR[5:3]

### 2.9 Instruction Class Signals

Predecode the instruction's path through the major states. They are decoded by gates from the live IR and reach the control store outside EXECUTE, where the mapping register does not apply ([Control Store Organization §5.4.2](../08-control-store-organization.md#542-execute-selection), §5.6):

- IR_CLASS → the datapath slice's VARIANT outside EXECUTE
- IR_NO_EXECUTE → the sequencer slice's A2 input

---

## 3. Table of Contents

### IR Class Flags
- [IR_IS_IOT](#ir_is_iot)
- [IR_IS_MRI](#ir_is_mri)
- [IR_IS_OPR](#ir_is_opr)

### MRI Opcode
- [IR_MRI_OPCODE](#ir_mri_opcode)

### Addressing Mode
- [IR_INDIRECT](#ir_indirect)
- [IR_ZERO_PAGE](#ir_zero_page)

### OPR Classes
- [IR_OPR_GROUP1](#ir_opr_group1)
- [IR_OPR_GROUP2](#ir_opr_group2)
- [IR_OPR_GROUP3](#ir_opr_group3)

### OPR Bits
- [IR_OPR_BSW](#ir_opr_bsw)
- [IR_OPR_CLA](#ir_opr_cla)
- [IR_OPR_CLL](#ir_opr_cll)
- [IR_OPR_CMA](#ir_opr_cma)
- [IR_OPR_CML](#ir_opr_cml)
- [IR_OPR_HLT](#ir_opr_hlt)
- [IR_OPR_IAC](#ir_opr_iac)
- [IR_OPR_MQA](#ir_opr_mqa)
- [IR_OPR_MQL](#ir_opr_mql)
- [IR_OPR_OSR](#ir_opr_osr)
- [IR_OPR_RAL](#ir_opr_ral)
- [IR_OPR_RAR](#ir_opr_rar)
- [IR_OPR_SKIP_MODE](#ir_opr_skip_mode)
- [IR_OPR_SMA](#ir_opr_sma)
- [IR_OPR_SNL](#ir_opr_snl)
- [IR_OPR_SZA](#ir_opr_sza)

### Memory Management
- [IR_READS_DF](#ir_reads_df)
- [IR_READS_IB](#ir_reads_ib)
- [IR_READS_IF](#ir_reads_if)
- [IR_RESTORES_IB](#ir_restores_ib)
- [IR_WRITES_DF](#ir_writes_df)
- [IR_WRITES_IF](#ir_writes_if)

### Processor IOT Detection
- [IR_IS_GTF](#ir_is_gtf)
- [IR_IS_RTF](#ir_is_rtf)
- [IR_IS_SRQ](#ir_is_srq)
- [IR_IS_CAF](#ir_is_caf)

### IOT Device Classes
- [IR_IS_EXTERNAL_IOT](#ir_is_external_iot)
- [IR_IS_MEMEXT_IOT](#ir_is_memext_iot)

### Instruction Classes
- [IR_CLASS](#ir_class)
- [IR_NO_EXECUTE](#ir_no_execute)

### Fields
- [IR_ADDR](#ir_addr)
- [IR_DF](#ir_df)
- [IR_IOA](#ir_ioa)
- [IR_IOT_OP](#ir_iot_op)
- [IR_IF](#ir_if)

---

## 4. IR Flag Definitions

---

### IR_ADDR

**Mnemonic:** IR_ADDR  
**Name:** Memory Address Field  
**Type:** Field Extraction  
**Bit Width:** 7  

**Purpose:** Extracts the address field used by memory reference instructions.

**Derivation:**
```text
IR_ADDR = IR[6:0]
```

**Value Encoding:**
- 0000000–1111111 → address field

**Consumed By:**
- [IR_ADDR_TO_EA_ADDR](../../03-microarchitecture/02-micro-operations.md#ir_addr_to_ea_addr)
- [IR_ADDR_TO_PC](../../03-microarchitecture/02-micro-operations.md#ir_addr_to_pc)

---

### IR_CLASS

**Mnemonic:** IR_CLASS  
**Name:** Instruction Class  
**Type:** Instruction Class  
**Bit Width:** 3  

**Purpose:** Classifies the instruction by the major states it completes in, so that FETCH and DEFER can select instruction-dependent datapath words outside EXECUTE.

**Derivation:**

```text
IR_CLASS = {IR_OPR_GROUP2 OR IR_OPR_GROUP3,
            (IR[11:9] = 101 AND IR[8]) OR IR_OPR_GROUP1,
            (IR[11:9] = 101 AND NOT IR[8]) OR IR_OPR_GROUP1 OR IR_OPR_GROUP3}
```

**Value Encoding:**

- `000` → neither JMP nor OPR: completes in EXECUTE
- `001` → direct JMP: completes in FETCH
- `010` → JMP I: completes in DEFER
- `011` → Group 1 OPR: completes in FETCH
- `100` → Group 2 OPR: completes in FETCH
- `101` → Group 3 OPR: completes in FETCH
- `110` → reserved
- `111` → reserved

**Consumed By:**

- [FETCH and DEFER Execution](../../03-microarchitecture/04-fetch-defer.md): FETCH TS3 (including `OPR_PASS`) and TS4, DEFER TS3 and TS4

**Realization:** Decoded by predecode gates from the live IR, valid from FETCH TP2. The three lines of the derivation are bits 2, 1, and 0 of the code. Bit 2 is set for Groups 2 and 3, bit 1 for JMP I and Group 1, and bit 0 for direct JMP, Group 1, and Group 3. Whenever `MS_EFF_IS_EXECUTE = 0` it drives the datapath slice's `VARIANT[2:0]`, with `VARIANT[4:3] = 0` ([Control Store Organization §5.4.2](../08-control-store-organization.md#542-execute-selection)).

---

### IR_DF

**Mnemonic:** IR_DF
**Name:** Data Field
**Type:** Field Extraction  
**Bit Width:** 3  

**Purpose:** Extracts the field used by the CDF instruction

**Derivation:**
```text
IR_DF = IR[5:3]
```

**Value Encoding:**
- 000–111 → data field

**Constraint:**
IR_DF and IR_IF share the same bit positions but are interpreted
in different instruction contexts (CDF vs CIF)

**Consumed By:**
- [IR_DF_TO_DF](../../03-microarchitecture/02-micro-operations.md#ir_df_to_df)

---

### IR_IF

**Mnemonic:** IR_IF
**Name:** Instruction Field
**Type:** Field Extraction  
**Bit Width:** 3  

**Purpose:** Extracts the field used by the CIF instruction

**Derivation:**
```text
IR_IF = IR[5:3]
```

**Value Encoding:**
- 000–111 → instruction field

**Constraint:**
IR_DF and IR_IF share the same bit positions but are interpreted
in different instruction contexts (CDF vs CIF)

**Consumed By:**
- [IR_IF_TO_DIF](../../03-microarchitecture/02-micro-operations.md#ir_if_to_dif)

---

### IR_INDIRECT

**Mnemonic:** IR_INDIRECT  
**Name:** Indirect Addressing Flag  
**Type:** Addressing Mode  
**Bit Width:** 1  

**Purpose:** Indicates whether MRI uses indirect addressing.

**Derivation:**
```text
IR_INDIRECT = IR_IS_MRI AND IR[8]
```

**Value Encoding:**
- 0 → direct addressing  
- 1 → indirect addressing  

**Consumed By:**
- Sequencing, for instruction completion and FETCH TS4's choice of DEFER or EXECUTE:
  - [Instruction Completion](../30-direct-control-definitions/01-sequencing-and-internal-control.md#311-instruction-completion)
  - [Next Major State](../30-direct-control-definitions/01-sequencing-and-internal-control.md#32-next-major-state)
- Decoded output:
  - [INSTR_END](../20-control-output-definitions/02-architectural-control-signals.md#410-instruction-end-instr_end)
- Derived flag:
  - [AUTO_INDEX_REQUIRED](./03-derived-flags.md#auto_index_required)

**Realization:** Like `IR_CLASS`, `IR_NO_EXECUTE`, and `IR_OPR_HLT`, `IR_INDIRECT` is decoded by predecode gates from the live IR. It drives the sequencer slice's `IR_SEQ` input directly whenever `MS_EFF_IS_EXECUTE = 0`. FETCH TS4 selects DEFER or EXECUTE from it; outside EXECUTE, the mapping register holds EXECUTE entries, which carry no indirect decode ([Control Store Organization §5.4.2](../08-control-store-organization.md#542-execute-selection)).

---

### IR_IOA

**Mnemonic:** IR_IOA  
**Name:** I/O Address Field  
**Type:** Field Extraction  
**Bit Width:** 6  

**Purpose:** Specifies the I/O device address for IOT instructions.

**Derivation:**
```text
IR_IOA = IR[8:3]
```

**Value Encoding:**

- 000000–111111 → device address  

**Consumed By:**
- [Architectural Control Signals](../20-control-output-definitions/02-architectural-control-signals.md)

---

### IR_IOT_OP

**Mnemonic:** IR_IOT_OP  
**Name:** IOT Operation Field  
**Type:** IOT Operation Field  
**Bit Width:** 3  

**Purpose:** Provides `IR[2:0]` for IOT operation selection.

**Derivation:**

```text
IR_IOT_OP = IR[2:0]
```

**Value Encoding:**

- 000–111 → IOT operation

**Constraint:**

`IR_IOT_OP` is used for instruction selection only when `IR_IS_IOT = 1`.

**Consumed By:**

- IOT execution selection

---

### IR_IS_CAF
  
**Mnemonic:** IR_IS_CAF  
**Name:** Clear All Flags Instruction Flag  
**Type:** Processor IOT Detection  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is CAF.  

**Derivation:**

```text
IR_IS_CAF =
    IR_IS_IOT
AND (IR_IOA == 000000)
AND (IR[2:0] == 111)
```

**Value Encoding:**
- 0 -> not CAF
- 1 -> CAF

**Consumed By:**
- [System Initialization](../20-control-output-definitions/02-architectural-control-signals.md#49-system-initialization-initialize)

---

### IR_IS_EXTERNAL_IOT

**Mnemonic:** IR_IS_EXTERNAL_IOT  
**Name:** External-Device IOT Flag  
**Type:** IOT Device Class  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is an IOT addressed to an external controller: any device other than 00 (processor control) and 20–27 (memory extension control).

**Derivation:**
```text
IR_IS_EXTERNAL_IOT =
    IR_IS_IOT
AND NOT (IR_IOA == 000000)    // device 00: processor control
AND NOT IR_IS_MEMEXT_IOT      // devices 20-27: memory extension control
```

**Value Encoding:**

- 0 → not an external-device IOT  
- 1 → external-device IOT  

**Consumed By:**

- [External-Device IOT](../30-direct-control-definitions/02-interface-and-ownership-control.md#72-external-device-iot)
- [EXECUTE: External IOT](../../09-timing/03-major-state-timing.md#52-execute-external-iot)

---

### IR_IS_GTF
  
**Mnemonic:** IR_IS_GTF  
**Name:** Get Flags Instruction Flag  
**Type:** Processor IOT Detection  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is GTF.  

**Derivation:**
```text
IR_IS_GTF =
    IR_IS_IOT
AND (IR_IOA == 000000)
AND (IR[2:0] == 100)
```

**Value Encoding:**
- 0 → not GTF
- 1 → GTF

**Consumed By:**
- [AC_CLEAR](../../03-microarchitecture/02-micro-operations.md#ac_clear)
- [GTF_FLAGS_TO_AC](../../03-microarchitecture/02-micro-operations.md#gtf_flags_to_ac)

---

### IR_IS_IOT

**Mnemonic:** IR_IS_IOT  
**Name:** IOT Instruction Flag  
**Type:** IR Class  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is an I/O transfer instruction.

**Derivation:**
```text
IR_IS_IOT = (IR[11:9] == 110)
```

**Value Encoding:**

- 0 → not IOT  
- 1 → IOT  

**Consumed By:**
- [IR_IS_CAF](#ir_is_caf)
- [IR_IS_EXTERNAL_IOT](#ir_is_external_iot)
- [IR_IS_GTF](#ir_is_gtf)
- [IR_IS_MEMEXT_IOT](#ir_is_memext_iot)
- [IR_IS_RTF](#ir_is_rtf)
- the `/RD` and CPU `MDB` drive gate, `MS_EFF_IS_EXECUTE AND IR_IS_IOT` ([Architectural Control Signals §3.2](../20-control-output-definitions/02-architectural-control-signals.md#32-timing-model))

---

### IR_IS_MEMEXT_IOT

**Mnemonic:** IR_IS_MEMEXT_IOT  
**Name:** Memory Extension IOT Flag  
**Type:** IOT Device Class  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is a memory extension control IOT (devices 20–27). These IOTs execute internally and do not qualify external controllers.

**Derivation:**
```text
IR_IS_MEMEXT_IOT = IR_IS_IOT AND (IR[8:6] == 010)   // devices 20-27
```

**Value Encoding:**

- 0 → not a memory extension IOT  
- 1 → memory extension IOT  

**Consumed By:**

- [IR_IS_EXTERNAL_IOT](#ir_is_external_iot)
- [Memory Extension Control](../../03-microarchitecture/06-iot-execution.md#10-instruction-definitions-memory-extension-control---devices-20-27)

---

### IR_IS_MRI

**Mnemonic:** IR_IS_MRI  
**Name:** Memory Reference Instruction Flag  
**Type:** IR Class  
**Bit Width:** 1  

**Purpose:** Indicates that the instruction is a memory reference instruction.

**Derivation:**
```text
IR_IS_MRI =
    (IR[11:9] == 000) OR  // AND
    (IR[11:9] == 001) OR  // TAD
    (IR[11:9] == 010) OR  // ISZ
    (IR[11:9] == 011) OR  // DCA
    (IR[11:9] == 100) OR  // JMS
    (IR[11:9] == 101)     // JMP
```

**Value Encoding:**

- 0 → not MRI  
- 1 → MRI  

**Consumed By:**

- [AC_AND_MB](../../03-microarchitecture/02-micro-operations.md#ac_and_mb)
- [ADD_AC_MB](../../03-microarchitecture/02-micro-operations.md#add_ac_mb)
- [AC_TO_MB](../../03-microarchitecture/02-micro-operations.md#ac_to_mb)
- [MEM_READ_TO_MB](../../03-microarchitecture/02-micro-operations.md#mem_read_to_mb)
- [MEM_WRITE_FROM_MB](../../03-microarchitecture/02-micro-operations.md#mem_write_from_mb)
- [MB_INC](../../03-microarchitecture/02-micro-operations.md#mb_inc)
- [IR_ADDR_TO_EA_ADDR](../../03-microarchitecture/02-micro-operations.md#ir_addr_to_ea_addr)
- [MB_TO_EA_ADDR](../../03-microarchitecture/02-micro-operations.md#mb_to_ea_addr)
- [EA_ADDR_TO_MA](../../03-microarchitecture/02-micro-operations.md#ea_addr_to_ma)
- [PC_LOAD_EA_ADDR](../../03-microarchitecture/02-micro-operations.md#pc_load_ea_addr)


---

### IR_IS_OPR

**Mnemonic:** IR_IS_OPR  
**Name:** Operate Instruction Flag  
**Type:** IR Class  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is an OPR instruction.

**Derivation:**
```text
IR_IS_OPR = (IR[11:9] == 111)
```

**Value Encoding:**

- 0 → not OPR  
- 1 → OPR  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)
- [IR_NO_EXECUTE](#ir_no_execute)

---

### IR_IS_RTF
  
**Mnemonic:** IR_IS_RTF  
**Name:** Restore Flags Instruction Flag  
**Type:** Processor IOT Detection  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is RTF.  
**Derivation:**

```text
IR_IS_RTF =
    IR_IS_IOT
AND (IR_IOA == 000000)
AND (IR[2:0] == 101)
```

**Value Encoding:**
- 0 → not RTF
- 1 → RTF

**Consumed By:**
- [AC_TO_DF](../../03-microarchitecture/02-micro-operations.md#ac_to_df)
- [AC_TO_DIF](../../03-microarchitecture/02-micro-operations.md#ac_to_dif)
- [AC_TO_L](../../03-microarchitecture/02-micro-operations.md#ac_to_l)
- [CIFP_SET](../../03-microarchitecture/02-micro-operations.md#cifp_set)
- [IE_SET](../../03-microarchitecture/02-micro-operations.md#ie_set)
- [II_SET](../../03-microarchitecture/02-micro-operations.md#ii_set)

---

### IR_IS_SRQ
  
**Mnemonic:** IR_IS_SRQ  
**Name:** Skip on Interrupt Request Instruction Flag  
**Type:** Processor IOT Detection  
**Bit Width:** 1  

**Purpose:** Indicates that the current instruction is SRQ (`6003`).  

**Derivation:**

```text
IR_IS_SRQ =
    IR_IS_IOT
AND (IR_IOA == 000000)
AND (IR[2:0] == 011)
```

**Value Encoding:**
- 0 -> not SRQ
- 1 -> SRQ

**Realization:** Decoded by a gate from IR. It qualifies `/INT_REQ` before overlay group 2: that group's `DP_OVL[0]` input is `/INT_REQ OR NOT IR_IS_SRQ`, so every instruction other than SRQ sees `/INT_REQ` deasserted (1). A late change on that shared line therefore cannot disturb another external IOT's TS4 control word ([Control Store Organization §6.2](../08-control-store-organization.md#62-multiplexer-inputs)). It selects no control word.

**Consumed By:**
- [Control Store Organization §6.2](../08-control-store-organization.md#62-multiplexer-inputs)

---

### IR_MRI_OPCODE

**Mnemonic:** IR_MRI_OPCODE  
**Name:** Memory Reference Instruction Opcode  
**Type:** MRI Opcode Field  
**Bit Width:** 3  

**Purpose:** Provides the MRI opcode used to select the applicable memory-reference instruction behavior.

**Derivation:**

```text
IR_MRI_OPCODE = IR[11:9]
```

**Value Encoding:**

- `000` → AND
- `001` → TAD
- `010` → ISZ
- `011` → DCA
- `100` → JMS
- `101` → JMP
- `110` → not MRI
- `111` → not MRI

**Constraint:**

`IR_MRI_OPCODE` selects MRI behavior only when `IR_IS_MRI = 1`.

**Consumed By:**

- MRI execution selection
- `ISZ_SKIP_REQ`

---

### IR_NO_EXECUTE

**Mnemonic:** IR_NO_EXECUTE  
**Name:** No EXECUTE State  
**Type:** Instruction Class  
**Bit Width:** 1  

**Purpose:** Indicates that the instruction never enters EXECUTE: a JMP completes at FETCH TP4 when direct, or at DEFER TP4 when indirect; an OPR completes at FETCH TP4.

**Derivation:**

```text
IR_NO_EXECUTE = IR[11:9] = 101 OR IR_IS_OPR   // JMP; OPR
```

**Value Encoding:**

- 0 → the instruction completes in EXECUTE
- 1 → the instruction completes in FETCH (`IR_INDIRECT = 0`) or DEFER (`IR_INDIRECT = 1`)

**Consumed By:**

- Sequencing at FETCH TS4 and DEFER TS4 ([Sequencing and Internal Direct Control §3](../30-direct-control-definitions/01-sequencing-and-internal-control.md#3-sequencing-control))

**Realization:** Decoded by predecode gates from the live IR. It drives the sequencer slice's A2 input whenever `MS_EFF_IS_EXECUTE = 0`; together with `IR_INDIRECT` on A3 it tells FETCH TS4 whether the instruction completes there or continues to DEFER ([Control Store Organization §5.6](../08-control-store-organization.md)).

---

### IR_OPR_BSW

**Mnemonic:** IR_OPR_BSW  
**Name:** Byte Swap / Rotate Modifier  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Modifier bit used in Group 1 OPR operations.

Alone it selects a byte swap; with RAR or RAL it makes the rotation double (RTR, RTL); with both, no rotate or swap ([OPR Pass Unit §4](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)).

**Derivation:**
```text
IR_OPR_BSW = IR_OPR_GROUP1 AND IR[1]
```

**Value Encoding:**

- 0 → modifier inactive  
- 1 → modifier active  

**Consumed By:**
- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)


---

### IR_OPR_CLA

**Mnemonic:** IR_OPR_CLA  
**Name:** Clear Accumulator  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Clears the accumulator (AC).

**Derivation:**
```text
IR_OPR_CLA = IR_IS_OPR AND IR[7]
```

**Value Encoding:**

- 0 → inactive  
- 1 → clear AC  

**Consumed By:**
- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection) (stage A)

---

### IR_OPR_CLL

**Mnemonic:** IR_OPR_CLL  
**Name:** Clear Link  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Clears the Link (L).

**Derivation:**
```text
IR_OPR_CLL = IR_OPR_GROUP1 AND IR[6]
```

**Value Encoding:**

- 0 → inactive  
- 1 → clear Link  

**Consumed By:**
- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection) (stage A)

---

### IR_OPR_CMA

**Mnemonic:** IR_OPR_CMA  
**Name:** Complement Accumulator  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Performs bitwise complement of the accumulator.

**Derivation:**
```text
IR_OPR_CMA = IR_OPR_GROUP1 AND IR[5]
```

**Value Encoding:**

- 0 → inactive  
- 1 → complement AC  

**Consumed By:**
- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)

---

### IR_OPR_CML

**Mnemonic:** IR_OPR_CML  
**Name:** Complement Link  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Performs bitwise complement of the Link register.

**Derivation:**
```text
IR_OPR_CML = IR_OPR_GROUP1 AND IR[4]
```

**Value Encoding:**

- 0 → inactive  
- 1 → complement Link  

**Consumed By:**
- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)

---

### IR_OPR_GROUP1

**Mnemonic:** IR_OPR_GROUP1  
**Name:** OPR Group 1 Selection  
**Type:** OPR Class  
**Bit Width:** 1  

**Purpose:** Selects Group 1 OPR instruction format.

**Derivation:**
```text
IR_OPR_GROUP1 = IR_IS_OPR AND (IR[8] == 0)
```

**Value Encoding:**

- 0 → not Group 1  
- 1 → Group 1  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)
- [IR_CLASS](#ir_class)


---

### IR_OPR_GROUP2

**Mnemonic:** IR_OPR_GROUP2  
**Name:** OPR Group 2 Selection  
**Type:** OPR Class  
**Bit Width:** 1  

**Purpose:** Selects Group 2 OPR instruction format.

**Derivation:**
```text
IR_OPR_GROUP2 = IR_IS_OPR AND IR[8] AND (IR[0] == 0)
```

**Value Encoding:**

- 0 → not Group 2  
- 1 → Group 2  

**Consumed By:**

- [IR_CLASS](#ir_class)
- the Group 2 bit decodes (`IR_OPR_HLT`, `IR_OPR_OSR`, `IR_OPR_SKIP_MODE`, `IR_OPR_SMA`, `IR_OPR_SNL`, `IR_OPR_SZA`)


---

### IR_OPR_GROUP3

**Mnemonic:** IR_OPR_GROUP3  
**Name:** OPR Group 3 Selection  
**Type:** OPR Class  
**Bit Width:** 1  

**Purpose:** Selects Group 3 OPR instruction format.

**Derivation:**
```text
IR_OPR_GROUP3 = IR_IS_OPR AND IR[8] AND IR[0]
```

**Value Encoding:**

- 0 → not Group 3  
- 1 → Group 3  

**Consumed By:**

- [IR_CLASS](#ir_class)
- the Group 3 bit decodes (`IR_OPR_MQA`, `IR_OPR_MQL`)


---

### IR_OPR_HLT

**Mnemonic:** IR_OPR_HLT  
**Name:** Halt  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Halts CPU execution.

**Derivation:**
```text
IR_OPR_HLT = IR_OPR_GROUP2 AND IR[1]
```

**Value Encoding:**

- 0 → inactive  
- 1 → halt  

**Consumed By:**
- Halt-request capture at FETCH TS3 ([Sequencing and Internal Direct Control §3.4.4](../30-direct-control-definitions/01-sequencing-and-internal-control.md#344-hlt-instruction-request-capture))

**Realization:** Decoded by predecode gates from the live IR. It drives the sequencer slice's A1 input ([Control Store Organization §5.6](../08-control-store-organization.md#56-sequencer-slice-address)).

---

### IR_OPR_IAC

**Mnemonic:** IR_OPR_IAC  
**Name:** Increment Accumulator  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Increments the accumulator (AC).

**Derivation:**
```text
IR_OPR_IAC = IR_OPR_GROUP1 AND IR[0]
```

**Value Encoding:**

- 0 → inactive  
- 1 → increment AC  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)

---

### IR_OPR_MQA

**Mnemonic:** IR_OPR_MQA  
**Name:** MQ OR into AC  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** ORs MQ into AC.

**Derivation:**
```text
IR_OPR_MQA = IR_OPR_GROUP3 AND IR[6]
```

**Value Encoding:**

- 0 → inactive  
- 1 → OR MQ into AC  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/03-group3-execution.md#4-opr-pass) (stage B)

---

### IR_OPR_MQL

**Mnemonic:** IR_OPR_MQL  
**Name:** AC load to MQ  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Loads AC contents into MQ and clears AC

**Derivation:**
```text
IR_OPR_MQL = IR_OPR_GROUP3 AND IR[4]
```

**Value Encoding:**

- 0 → inactive  
- 1 → Load AC into MQ and clear AC  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/03-group3-execution.md#4-opr-pass) (stage A and the MQ output)

---

### IR_OPR_OSR

**Mnemonic:** IR_OPR_OSR  
**Name:** OR Switch Register  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Performs OR operation between switch register and accumulator.

**Derivation:**
```text
IR_OPR_OSR = IR_OPR_GROUP2 AND IR[2]
```

**Value Encoding:**

- 0 → inactive  
- 1 → OR switch register into AC  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/02-group2-execution.md#4-opr-pass) (stage B)

---

### IR_OPR_RAL

**Mnemonic:** IR_OPR_RAL  
**Name:** Rotate Accumulator Left Enable  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Enables rotate-left behavior of the accumulator.

**Derivation:**
```text
IR_OPR_RAL = IR_OPR_GROUP1 AND IR[2]
```

**Value Encoding:**

- 0 → inactive  
- 1 → rotate-left component enabled  

**Consumed By:**


- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)

---

### IR_OPR_RAR

**Mnemonic:** IR_OPR_RAR  
**Name:** Rotate Accumulator Right Enable  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Enables rotate-right behavior of the accumulator.

**Derivation:**
```text
IR_OPR_RAR = IR_OPR_GROUP1 AND IR[3]
```

**Value Encoding:**

- 0 → inactive  
- 1 → rotate-right component enabled  

**Consumed By:**

- [OPR pass unit](../../03-microarchitecture/07-opr/00-pass-unit.md#4-stage-selection)

---

### IR_OPR_SKIP_MODE

**Mnemonic:** IR_OPR_SKIP_MODE  
**Name:** Skip Mode Select  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Defines how Group 2 skip condition bits are combined.

**Derivation:**
```text
IR_OPR_SKIP_MODE = IR_OPR_GROUP2 AND IR[3]
```

**Value Encoding:**

- 0 → OR mode (any enabled condition true causes skip)  
- 1 → AND mode (all enabled conditions must be true)  

**Consumed By:**

- [OPR_SKIP_REQ](./03-derived-flags.md#opr_skip_req)

---

### IR_OPR_SMA

**Mnemonic:** IR_OPR_SMA  
**Name:** Skip on AC Negative  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Enables skip condition when accumulator is negative (AC < 0).

**Derivation:**
```text
IR_OPR_SMA = IR_OPR_GROUP2 AND IR[6]
```

**Value Encoding:**

- 0 → condition disabled  
- 1 → condition enabled  

**Consumed By:**

- [OPR_SKIP_REQ](./03-derived-flags.md#opr_skip_req)

---

### IR_OPR_SNL

**Mnemonic:** IR_OPR_SNL  
**Name:** Skip on Link Non-Zero  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Enables skip condition when Link register is non-zero.

**Derivation:**
```text
IR_OPR_SNL = IR_OPR_GROUP2 AND IR[4]
```

**Value Encoding:**

- 0 → condition disabled  
- 1 → condition enabled  

**Consumed By:**

- [OPR_SKIP_REQ](./03-derived-flags.md#opr_skip_req)

---

### IR_OPR_SZA

**Mnemonic:** IR_OPR_SZA  
**Name:** Skip on AC Zero  
**Type:** OPR Bit Flag  
**Bit Width:** 1  

**Purpose:** Enables skip condition when accumulator equals zero.

**Derivation:**
```text
IR_OPR_SZA = IR_OPR_GROUP2 AND IR[5]
```

**Value Encoding:**

- 0 → condition disabled  
- 1 → condition enabled  

**Consumed By:**

- [OPR_SKIP_REQ](./03-derived-flags.md#opr_skip_req)

---

### IR_READS_DF

**Mnemonic:** IR_READS_DF
**Name:** Data Field Read Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction reads DF

**Derivation:**
```text
IR_READS_DF = (IR[11:6] == 110010 AND IR[2:0]==100 AND IR[5:3]==001) // octal 6214
```

**Value Encoding:**

- 0 → Does not read DF
- 1 → Reads DF

**Consumed By:**
- [DF_TO_AC](../../03-microarchitecture/02-micro-operations.md#df_to_ac)

---

### IR_READS_IB

**Mnemonic:** IR_READS_IB
**Name:** Interrupt Buffer Read Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction reads the IB into AC

**Derivation:**
```text
IR_READS_IB = (IR[11:6] == 110010 AND IR[2:0]==100 AND IR[5:3]==011) // octal 6234
```

**Value Encoding:**

- 0 → Does not read IB
- 1 → Reads IB

**Consumed By:**
- [IB_TO_AC](../../03-microarchitecture/02-micro-operations.md#ib_to_ac)

---

### IR_READS_IF

**Mnemonic:** IR_READS_IF
**Name:** Instruction Field Read Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction reads IF

**Derivation:**
```text
IR_READS_IF = (IR[11:6] == 110010 AND IR[2:0]==100 AND IR[5:3]==010) // octal 6224
```

**Value Encoding:**

- 0 → Does not read IF
- 1 → Reads IF

**Consumed By:**
- [IF_TO_AC](../../03-microarchitecture/02-micro-operations.md#if_to_ac)

---

### IR_RESTORES_IB

**Mnemonic:** IR_RESTORES_IB
**Name:** Restore Memory Field From IB Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction restores DF and IF from IB

**Derivation:**
```text
IR_RESTORES_IB = (IR[11:6] == 110010 AND IR[2:0]==100 AND IR[5:3]==100) // octal 6244
```

**Value Encoding:**

- 0 → Does not restore DF/IF from IB
- 1 → Restores IF/DF from IB

**Consumed By:**
- [IB_TO_DF](../../03-microarchitecture/02-micro-operations.md#ib_to_df)
- [IB_TO_DIF](../../03-microarchitecture/02-micro-operations.md#ib_to_dif)
- [II_SET](../../03-microarchitecture/02-micro-operations.md#ii_set)
- [CIFP_SET](../../03-microarchitecture/02-micro-operations.md#cifp_set)

---

### IR_WRITES_DF

**Mnemonic:** IR_WRITES_DF
**Name:** Data Field Change Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction writes DF (either CDF or CDF+CIF)

**Derivation:**
```text
IR_WRITES_DF = (IR[11:6] == 110010 AND IR[2]==0 AND IR[0]==1)
```

**Value Encoding:**

- 0 → Does not write DF
- 1 → Writes DF

**Consumed By:**
- [IR_DF_TO_DF](../../03-microarchitecture/02-micro-operations.md#ir_df_to_df)

---

### IR_WRITES_IF

**Mnemonic:** IR_WRITES_IF
**Name:** Instruction Field Change Flag
**Type:** Memory Management
**Bit Width:** 1

**Purpose:** Indicates that the current instruction writes IF (either CIF or CDF+CIF)

**Derivation:**
```text
IR_WRITES_IF = (IR[11:6] == 110010 AND IR[2]==0 AND IR[1]==1)
```

**Value Encoding:**

- 0 → does not write IF
- 1 → writes IF: CIF, or CDF CIF

**Consumed By:**
- [IR_IF_TO_DIF](../../03-microarchitecture/02-micro-operations.md#ir_if_to_dif)
- [II_SET](../../03-microarchitecture/02-micro-operations.md#ii_set)
- [CIFP_SET](../../03-microarchitecture/02-micro-operations.md#cifp_set)

---

### IR_ZERO_PAGE

**Mnemonic:** IR_ZERO_PAGE  
**Name:** Zero Page Select  
**Type:** Addressing Mode  
**Bit Width:** 1  

**Purpose:** Selects zero page vs current page addressing for MRI instructions.

**Derivation:**
```text
IR_ZERO_PAGE = IR_IS_MRI AND NOT(IR[7])
```

**Value Encoding:**

- 0 → current page addressing  
- 1 → zero page addressing  

**Consumed By:**
- [IR_ADDR_TO_EA_ADDR](../../03-microarchitecture/02-micro-operations.md#ir_addr_to_ea_addr)
- [IR_ADDR_TO_PC](../../03-microarchitecture/02-micro-operations.md#ir_addr_to_pc)
