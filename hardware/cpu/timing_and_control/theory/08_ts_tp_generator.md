# TS & TP Generator

## 1. Purpose

This sheet holds the glue logic that turns the TSTEP counts into the timing signals. Its functional blocks are:

* CW_VALID window generation
* /WR_PULSE generation
* Front panel command completion
* TP generation and the TS counter clock
* Last-step detection and fanout buffering

The counters themselves are on the two sub-sheets: the [TS & TP Sequencer](09_ts_tp_sequencer.md) for runtime TSs and the [Console Transaction Timer](10_console_transaction_timer.md) for console transactions.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|FP_CMD_CAPT|In|Front panel command captured|
|/FP_SEQ_CNT3|In|Console transaction is at step 3 - From Console Transaction Timer|
|FP_TS_SETTLED|In|Console transaction is at step 7, ready for TP_FP - From Console Transaction Timer|
|PWR_ON_RST_A_Y6|In|Buffered power on reset|
|RUN|In|CPU run/halt state|
|TCLK_A_Y4|In|Buffered TCLK|
|TCLK_A_Y5|In|Buffered TCLK|
|/TS_RESET|In|Inverted power on reset; resets the TS logic - From TS & TP Sequencer|
|/TS_SETTLED|In|TSTEP equals the setup length; the TS is ready for TP - From TS & TP Sequencer|
|/TSEQ_CNT3|In|TS is at step 3 - From TS & TP Sequencer|
|CW_VALID|Out|Control word valid|
|DB_VALID|Out|Data bus valid - From TS & TP Sequencer|
|FP_CMD_DONE|Out|Front panel command complete|
|TIMING_MODE|Out|Timing mode jumper - From TS & TP Sequencer|
|TP|Out|Timing pulse|
|/TP_LAST_STEP_D_Y2|Out|Buffered last TSTEP of TP - To Console Transaction Timer, TS & TP Sequencer|
|TS[1..4]|Out|Timing state - From TS & TP Sequencer|
|TS_CODE_[0..1]|Out|Timing state, binary coded - From TS & TP Sequencer|
|TS_COUNT_CLK|Out|Clock of the TS counter - To TS & TP Sequencer|
|/TS_RESET_D_Y1|Out|Buffered /TS_RESET - To Console Transaction Timer, TS & TP Sequencer|
|/WR_PULSE|Out|Memory write pulse|
|TIMING_D[0..7]|Bidirectional|Timing ROM/RAM data bus|

## 3. Theory of Operation

Sub-sheets:

- [TS & TP Sequencer](09_ts_tp_sequencer.md)
- [Console Transaction Timer](10_console_transaction_timer.md)

A TSTEP is one TCLK period, 50ns ([Terminology §3.1](../../../../docs/09-timing/01-terminology.md#31-timing-step-tstep)). Every flip-flop on this sheet is clocked by a buffered TCLK (TCLK_A_Y4 or TCLK_A_Y5), so each output changes only on a TCLK rising edge and cannot glitch. In the truth tables below, an output column gives the value the flip-flop takes on the edge that ends the step in that row.

The diagram below shows one runtime TS with each TP width. Both use a setup length of 5. They are identical through step 5 and differ only in the TP. DB_VALID is generated on the [TS & TP Sequencer](09_ts_tp_sequencer.md#33-step-decode) and is shown for comparison with CW_VALID.

![TS & TP generation, runtime](../../../../diagrams/timing/ts_tp_generation/export/ts_tp_generation.png)

### 3.1 CW_VALID Window Generation

CW_VALID must open at least `T_CS` after a TS or console transaction begins, and close as its TP ends ([Terminology §5.6](../../../../docs/09-timing/01-terminology.md#56-control-word-valid-cw_valid), [Timing Architecture §11.3](../../../../docs/09-timing/02-timing-architecture.md#113-validity-windows)).

/TSEQ_CNT3 is low during step 3 of a TS, and /FP_SEQ_CNT3 is low during step 3 of a console transaction. Both go to U38D (74F00 NAND). Its output, the J input of U39A, is high when either is low.

U39A (74ACT109 J-/K flip-flop) is the CW_VALID register. Its /K input is /TP_LAST_STEP, which is low during the last TSTEP of a TP ([§3.5](#35-last-step-detection-and-fanout)).

* **Opening:** J is high during step 3, so Q goes high on the edge that ends step 3. CW_VALID therefore opens 150ns (three TSTEPs) into the TS.
* **Closing:** J and /K are both low during the last TP step, so Q goes low on the edge that ends it.

|TSTEP<sup>1</sup>|FP_TSTEP|/TP_LAST_STEP|J|/K|Q|
|---|---|---|---|---|---|
|1-2<sup>2</sup>|X|1|0|1|Q[n-1]|
|3|X|1|1|1|1|
|4-9|X|1|0|1|Q[n-1]|
|4-9|X|0|0|0|0|
|X|1-2|1|0|1|Q[n-1]|
|X|3|1|1|1|1|
|X|4-8|1|0|1|Q[n-1]|
|X|9|0|0|0|0|

<sup>1</sup> TSTEP only counts while the system is running, and FP_TSTEP only counts while it is halted. The idle counter stays at 1, so it never decodes as 3.

<sup>2</sup> Both counters are reloaded to 1 at the last step of every TS and console transaction.

The /R input of U39A is /TS_RESET_D_Y0, which holds CW_VALID low during the power on reset. U39A is clocked by TCLK_A_Y5. Q is CW_VALID, and /Q is /CW_VALID, which feeds U35A (74F32 OR) in [§3.4](#34-tp-generation-and-the-ts-counter-clock).

### 3.2 /WR_PULSE Generation

A TP is one or two TSTEPs long. While running, bit 3 of the timing ROM/RAM data word (TIMING_D3) selects the width: '0' for one step, '1' for two ([Terminology §3.5](../../../../docs/09-timing/01-terminology.md#35-timing-rom), [Timing ROM §3.3](07_timing_rom.md#33-data-outputs)). While halted, the console TP (TP_FP) is always two steps. /WR_PULSE is asserted for the first step of every two-step TP. It carries no operation of its own: memory writes only when /WR is also asserted ([Terminology §5.7](../../../../docs/09-timing/01-terminology.md#57-write-pulse-wr_pulse), [Memory Timing §4](../../../../docs/06-memory/04-memory-timing.md#4-active-write-window)).

U32E (74ACT04 inverter) inverts RUN, giving a signal that is high while halted. U35B ORs it with TIMING_D3, so its output is high when a two-step TP is required.

The runtime path:

1. U38B NANDs the U35B output with CW_VALID. It is low when a two-step TP is required and the control word is valid.
2. U35C ORs the U38B output with /TS_SETTLED. It is low only when:
   * a two-step TP is required
   * the control word is valid
   * TSTEP equals the setup length (the last setup step)

The console path is one gate. U36B (74F10 3-input NAND) is low only when:

* a two-step TP is required (always true while halted)
* the control word is valid
* the console transaction is at step 7, its last setup step (FP_TS_SETTLED is high)

The console path needs only one gate because FP_TS_SETTLED is active high, so all three conditions are active high and one NAND covers them. /TS_SETTLED is active low, so the runtime path needs U35C's OR to combine it.

U38C NANDs the outputs of U35C and U36B. If either is low, a write pulse is needed and U38C drives the D input of U37A (74F74 D flip-flop) high. U37A is clocked by TCLK_A_Y5 and cleared by /TS_RESET_D_Y0. Its Q output is unused, and its /Q output is /WR_PULSE.

/WR_PULSE goes low on the edge that ends the last setup step, the same edge that starts TP ([§3.4](#34-tp-generation-and-the-ts-counter-clock)). One step later the count has moved past the setup length, so /TS_SETTLED (or FP_TS_SETTLED) is no longer true, D is low, and /WR_PULSE goes high. The pulse therefore covers exactly the first step of the TP.

### 3.3 Front Panel Command Completion

U32C inverts /TP_LAST_STEP, and U33A (74ACT08 AND) ANDs the result with FP_CMD_CAPT. The AND is high during the last TP step of a console transaction ([Terminology §3.3](../../../../docs/09-timing/01-terminology.md#33-console-transaction-timer), [Major State Timing §8.2](../../../../docs/09-timing/03-major-state-timing.md#82-console-transaction)). U34A (74ACT74 D flip-flop) registers it as FP_CMD_DONE.

U34A is clocked by TCLK_A_Y4. Its D input is high for only one step, so FP_CMD_DONE is a pulse one TCLK long that starts on the edge ending the transaction. Its /R input is /TS_RESET_D_Y0, which holds it low during the power on reset only.

U33A is not gated by RUN, so it relies on FP_CMD_CAPT being high only while a console transaction is pending.

The console command latch, on another board, must meet two requirements:

* FP_CMD_CAPT must clear asynchronously on FP_CMD_DONE, before the edge that ends the step after TP_FP. The console transaction counter counts whenever FP_CMD_CAPT is high and RUN is low. If FP_CMD_CAPT is still high at that edge, the counter advances from 1 to 2, and the next console transaction starts one step short.
* FP_CMD_CAPT must not rise until at least one TCLK after the power on reset releases ([Terminology §3.4](../../../../docs/09-timing/01-terminology.md#34-power-on-reset)). During the reset, /TP_LAST_STEP is forced low, and the /R of U34A releases before that forcing ends. If FP_CMD_CAPT were already high, a TCLK edge in that gap could give a false FP_CMD_DONE and lose the latched CLEAR.

### 3.4 TP Generation and the TS Counter Clock

TPs come from two sources: runtime TSs and console transactions.

* **Runtime:** U35A ORs /TS_SETTLED and /CW_VALID. It is low only when TSTEP equals the setup length and the control word is valid.
* **Console:** U38A NANDs FP_TS_SETTLED and CW_VALID. Because FP_TS_SETTLED is active high, it uses CW_VALID and a NAND. It is high unless both inputs are high.

Only one of these can be low at a time, because the idle counter stays at 1.

U36A NANDs both outputs with /WR_PULSE. Its output is the D input of U37B, whose Q output is TP:

|U35A|U38A|/WR_PULSE|U36A (D)|Step|
|---|---|---|---|---|
|1|1|1|0|A setup step before the last, or the last TP step. TP is low after the edge, which is how TP ends.|
|0|1|1|1|Last setup step of a runtime TS. TP starts.|
|1|0|1|1|Console step 7. TP_FP starts.|
|1|1|0|1|First step of a two-step TP. TP is held.|

A single settled step starts TP. /WR_PULSE then holds it for a second step when the TP is two steps wide. A one-step TP ends on the next edge, because nothing holds D high.

U37B is clocked by TCLK_A_Y5 and cleared by /TS_RESET_D_Y0, which holds TP low during the power on reset. U37A and U37B are the two halves of one 74F74 on the same clock, so TP and /WR_PULSE start on the same edge with little skew.

The /Q output of U37B is TS_COUNT_CLK, the clock of the TS code counter on the [TS & TP Sequencer](09_ts_tp_sequencer.md). Its rising edge comes as TP falls, so the TS advances at the end of each TP ([Terminology §5.2](../../../../docs/09-timing/01-terminology.md#52-implementation), [Terminology §4.4](../../../../docs/09-timing/01-terminology.md#44-generation)). During the reset TS_COUNT_CLK is held high, so the release of the reset does not clock the counter.

#### 3.4.1 Gating /TS_SETTLED with CW_VALID

/TS_SETTLED compares TSTEP with the setup length from the timing RAM. The comparison is only meaningful once that output has settled. A TS can start with a new TS code, and at a TP4 with a new MS_EFF, so the timing RAM address changes at the start of the TS. Until the address muxes and the RAM have settled, TIMING_D2–D0 can take any value, including the current TSTEP.

A glitch on /TS_SETTLED between clock edges does no harm. Its only path to a register is through U35A and U36A to the D input of U37B, which samples it only at a TCLK rising edge. The risk is a wrong value present at a sampling edge.

Without the gate, a false match could occur:

1. A TP ends. On that edge TSTEP reloads to 1 through the counter's /PE input. TP falls, and TS_COUNT_CLK rises and advances the TS code. At the end of TP4, the MS register's output rank also changes, and MS_EFF with it ([Timing Architecture §7.6](../../../../docs/09-timing/02-timing-architecture.md#76-rule-6--two-ranks)).
2. The new address ripples through a chain of stages:
   * the TS code counter (clocked by TS_COUNT_CLK, which is itself one flip-flop delay after the edge)
   * the runtime side of the timing ROM address muxes ([Timing ROM §3.1.2](07_timing_rom.md#312-runtime-address-composition))
   * the timing SRAM access (15ns)
   * the 74F521 comparator on the [TS & TP Sequencer](09_ts_tp_sequencer.md)
   * U35A and U36A on this sheet

   If the chain takes longer than one TSTEP (50ns), TIMING_D2–D0 may still be changing at the edge that ends step 1. While the SRAM's address changes, its output is not guaranteed and can briefly show any value.
3. If the comparator sees 001 at that edge, /TS_SETTLED is low and TP starts at step 1, with the control word not yet stable. The TS would be cut short and would commit with an unsettled control word.

A settled timing RAM can never cause this. The setup lengths are 4 to 7 ([Terminology §3.5](../../../../docs/09-timing/01-terminology.md#35-timing-rom)), while TSTEP is 1 to 3 during the window in which the output settles. CW_VALID is low for steps 1 to 3, so it masks whatever the comparator shows in that window. The design therefore does not depend on the timing RAM path settling within one TSTEP.

The gate also sets a lower limit. CW_VALID opens at step 4, so a setup length below 4 would never match, and the TS would not end. The ROM's minimum setup length of 4 meets this limit.

### 3.5 Last-Step Detection and Fanout

U30C ANDs TP and /WR_PULSE. Its output is high only when TP is active and /WR_PULSE is not. A one-step TP never has a write pulse, and a two-step TP has one only in its first step, so this marks the last step of every TP.

U31A (74ACT02 NOR) NORs the U30C output with PWR_ON_RST_A_Y6. Its output, /TP_LAST_STEP, is low during the last step of a TP and throughout the power on reset ([Power On Reset §3.2](12_power_on_reset.md#32-power-on-reset)). The reset term matters because the /MR inputs of the TSTEP counters, on the [TS & TP Sequencer](09_ts_tp_sequencer.md) and the [Console Transaction Timer](10_console_transaction_timer.md), are tied high. /TP_LAST_STEP drives their synchronous /PE inputs, so holding it low during the reset loads both counters to 1 on every TCLK edge.

U40 (74ACT541 buffer) buffers signals for fanout. G1 and G2 are tied low, so it is always enabled. It drives two copies of /TS_RESET (/TS_RESET_D_Y0 on this sheet, /TS_RESET_D_Y1 to the sub-sheets) and one of /TP_LAST_STEP (/TP_LAST_STEP_D_Y2). Inputs A3–A7 are tied low and Y3–Y7 are unused.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT02](../../../common/datasheets/cd74act02.pdf)|Quadruple 2-Input Positive-NOR Gates|U31A|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U32C, U32E|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U30C, U33A|
|[74ACT74](../../../common/datasheets/sn74act74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops|U34A|
|[74ACT109](../../../common/datasheets/cd74act109.pdf)|Dual J-K Positive-Edge-Triggered Flip-Flops With Clear and Preset|U39A|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U40|
|[74F00](../../../common/datasheets/sn74f00.pdf)|Quadruple 2-Input Positive-NAND Gates|U38A, U38B, U38C, U38D|
|[74F10](../../../common/datasheets/sn74f10.pdf)|Triple 3-Input Positive-NAND Gates|U36A, U36B|
|[74F32](../../../common/datasheets/sn74f32.pdf)|Quadruple 2-Input Positive-OR Gates|U35A, U35B, U35C|
|[74F74](../../../common/datasheets/sn74f74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops With Clear and Preset|U37A, U37B|
