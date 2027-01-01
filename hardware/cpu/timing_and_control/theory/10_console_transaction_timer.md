# Console Transaction Timer

## 1. Purpose

This sheet times console transactions, the way the step counter times runtime TSs. Front panel commands are only accepted while the system is halted ([Major State Timing §8.2](../../../../docs/09-timing/03-major-state-timing.md#82-console-transaction)).

A separate counter is needed because the step counter only runs while RUN=1; while halted it is held at the first TSTEP of TS1 ([Terminology §3.2](../../../../docs/09-timing/01-terminology.md#32-timing-sequence-tseq)). A console transaction must not advance, hold, or modify TSEQ ([Terminology §3.3](../../../../docs/09-timing/01-terminology.md#33-console-transaction-timer)). No TS counter is needed, because every front panel operation completes in a single transaction.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|FP_CMD_CAPT|In|Indicates that a front panel command has been captured|
|RUN|In|Indicates that the system is running, not halted|
|TCLK_A_Y4|In|Buffered system clock|
|/TP_LAST_STEP_D_Y2|In|Buffered signal that the current step is the last in a TP|
|/TS_RESET_D_Y1|In|Buffered /TS_RESET; low during the power on reset|
|/FP_SEQ_CNT3|Out|Indicates that the counter has a value of 3|
|FP_TS_SETTLED|Out|Indicates that the counter has a value of 7|

## 3. Theory of Operation

### 3.1 Transaction Length

A console transaction always has the same shape: 9 TSTEPs, made up of a setup length of 7 followed by a two-step console TP, TP_FP ([Terminology §3.3](../../../../docs/09-timing/01-terminology.md#33-console-transaction-timer), [§4.4](../../../../docs/09-timing/01-terminology.md#44-generation)). Because the length is fixed, the counts that matter are decoded with gates. The runtime path needs the timing ROM and a comparator instead ([TS & TP Sequencer §3.4](09_ts_tp_sequencer.md#34-setup-time-end)).

The diagram below shows one transaction, from the command being captured to FP_CMD_CAPT clearing after it completes (§3.4).

![Console transaction](../../../../diagrams/timing/console_transaction/export/console_transaction.png)

### 3.2 Counter

The counter is U47 (74ACT161 counter). It is clocked by TCLK_A_Y4, which keeps running whatever the state of RUN.

The load works as on the [step counter](09_ts_tp_sequencer.md#32-step-counter): /PE is driven by /TP_LAST_STEP_D_Y2, the load is synchronous, and the inputs are tied to load 1. /MR is tied high and unused.

/TP_LAST_STEP is low during the last step of every TP, not only TP_FP, and the load takes priority over the count enables. So U47 is also reloaded to 1:

* at the end of every runtime TS, although it is not counting then
* on every TCLK edge during the power on reset, when /TP_LAST_STEP is forced low ([TS & TP Generator §3.5](08_ts_tp_generator.md#35-last-step-detection-and-fanout))

It therefore always sits at 1, ready for the next command.

The enables are where it differs from the step counter, which counts while RUN=1. This counter must count only when:

1. the system is halted
2. a command has been captured from the front panel
3. the system is not in the power on reset

U32B (74ACT04 inverter) inverts RUN, giving a signal that is high while halted, and U33B (74ACT08 AND) ANDs it with FP_CMD_CAPT. The U33B output is one enable (CEP), covering the first two conditions. /TS_RESET_D_Y1 is the other (CET), covering the third.

### 3.3 Step Decodes

The counter has two decoded outputs:

* **/FP_SEQ_CNT3, count 3:** U32A inverts bit 2, and U36C (74F10 3-input NAND) NANDs it with bits 0 and 1. It opens the CW_VALID window ([TS & TP Generator §3.1](08_ts_tp_generator.md#31-cw_valid-window-generation)).
* **FP_TS_SETTLED, count 7:** U46B (74ACT11 3-input AND) ANDs bits 0–2. Count 7 is the last setup step, so it starts TP_FP and /WR_PULSE on the next edge ([TS & TP Generator §3.2](08_ts_tp_generator.md#32-wr_pulse-generation), [§3.4](08_ts_tp_generator.md#34-tp-generation-and-the-ts-counter-clock)).

Q3 is left unconnected, and the decodes use only Q0–Q2. The two TP_FP steps are counts 8 and 9 (1000 and 1001), which the decodes see as 0 and 1, so they match neither 3 nor 7. Counts 11 and 15 would alias to 3 and 7, but the counter is reloaded at count 9 and never reaches them. TC is also unconnected.

### 3.4 Requirements on FP_CMD_CAPT

FP_CMD_CAPT comes from the console command latch, on another board. Because it enables this counter, the latch must meet two requirements ([TS & TP Generator §3.3](08_ts_tp_generator.md#33-front-panel-command-completion)):

* **It must clear before the edge that ends the step after TP_FP.** U47 is reloaded to 1 as TP_FP ends. If FP_CMD_CAPT is still high at the next edge, U47 counts from 1 to 2 and stays there, and the next console transaction starts one step short.
* **It must not rise until at least one TCLK after the power on reset releases** ([Terminology §3.4](../../../../docs/09-timing/01-terminology.md#34-power-on-reset)).

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U32A, U32B|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U33B|
|[74ACT11](../../../common/datasheets/sn74act11.pdf)|Triple 3-Input AND Gates|U46B|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U47|
|[74F10](../../../common/datasheets/sn74f10.pdf)|Triple 3-Input Positive-NAND Gates|U36C|
