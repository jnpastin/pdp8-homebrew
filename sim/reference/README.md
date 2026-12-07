# Reference Model

## 1. Purpose

An instruction-level model of the ISA, used to check the control-store simulator. It is written only from the ISA documentation ([docs/02-isa](../../docs/02-isa/README.md)) and the architectural interrupt rules ([docs/08-interrupts-and-skip](../../docs/08-interrupts-and-skip/README.md)). It knows nothing of timing states, micro-operations, or the control store, so agreement between the two checks the microarchitecture and control layers against the ISA layer.

It does not check the ISA documentation against DEC. That is the role of the occasional SIMH comparison.

## 2. Model

`pdp8_reference.Reference` holds AC, L, MQ, PC, IF, DF, IE, the interrupt-saved fields (IB), a staged instruction field (set by CIF, RMF, or RTF and applied by the next JMP or JMS), the switch register, the interrupt request, and 32K words of memory.

`step()` executes one instruction, or one interrupt entry, and returns a `StepResult`: the instruction's address and field, the instruction word, the memory words written, whether it halted, and whether an interrupt is recognized at its completion.

`elapsed_ns` advances by the duration of each major state the step runs, from Timing Architecture §5.1, mode 0 (`timing`): 1.2 µs for FETCH and a DEFER without auto-indexing, 1.4 µs for every other state. The major states an instruction runs are the model's own, and lock-step keeps its table, so comparing elapsed time checks the simulator's timing ROM image.

| Behavior | Source |
|---|---|
| Memory-reference instructions, effective address, autoindex | Encoding Model §4, Addressing Model §7–§13, EA Generation §6–§8 |
| JMP and JMS targets in IF, after any staged field change | Addressing Model §7, IOT §4.1 |
| Operate groups 1–3 | Group 1, Group 2, Group 3 |
| Processor IOTs and memory extension | IOT §3–§4, §6 |
| Recognition at instruction completion; ION, CIF, RMF, RTF and a pending field change inhibit it; never at CAF's completion | Interrupt Recognition and Sequencing §6; Interrupt Enable and Inhibit §16; IOT §3.2 |
| Interrupt entry | Interrupt Entry and Return §4–§6 |

Controllers in `devices` respond to their external-device IOTs; an IOT that selects no controller has no effect. `pdp8_reference.KL8E` is the instruction-level counterpart of the timing-state [KL8E](../io/README.md): effects its contract commits at TP2 or TP3 are visible to the interrupt decision at that instruction's completion, effects at TP4 are not. It holds the same `reader_run` bit, set by KCC and KRB and cleared by initialization and `reception_started()`. Its `type_character(c)` presents a keyboard character at an instruction boundary, ignored while the keyboard flag is set, as in the timing-state model; test equipment such as the loop-back jumper uses it. `pdp8_reference.PC8E` is the instruction-level counterpart of the timing-state [PC8E](../io/README.md#8-pc8e), on the same rule: its IOTs all commit by TP3, so none has a late action. Its reader and punch complete at the same boundaries or simulated times as the timing-state model's. `pdp8_reference.RK8E` is the counterpart of the timing-state [RK8E](../io/README.md#9-rk8e): DCLR and DLDC commit at TP3 and apply at once, and DLCA and DLAG commit at TP4 and are late actions. The model serves its DMA words, one per step, and its drives' delays end at the same boundaries as the timing-state model's. Reading an undefined memory word, or reading the interrupt buffer before any interrupt entry, raises `ReferenceError`.

`disassemble(ir)` gives a mnemonic for reports.

## 3. Testing

```text
python -m unittest discover -s sim/reference/tests -p "test_*.py"
```

The tests check the model against the values derived by hand for the M1 suite, so the model and the simulator are each checked against an independent expectation. `tests/test_pc8e.py` runs small reader, punch, and interrupt programs on the model with its PC8E. `tests/test_rk8e.py` runs the bootstrap, a sector write, an absent drive, and DCLS while busy on the model with its RK8E.
