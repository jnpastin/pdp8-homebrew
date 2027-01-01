# TS & TP Sequencer

## 1. Purpose

This sheet holds the counters and decoders behind runtime TS and TP generation. Its blocks are:

* Timing Mode Select
* Step Counter
* Step Decode
* Setup Time End
* TS Code Generation & TS Signaling

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|PWR_ON_RST_A_Y6|In|Buffered power on reset|
|RUN|In|Run/halt state|
|TCLK_A_Y4|In|Buffered clock|
|/TP_LAST_STEP_D_Y2|In|Buffered TP last step|
|TS_COUNT_CLK|In|TS counter clock|
|/TS_RESET_D_Y1|In|Buffered TS reset|
|DB_VALID|Out|Data bus valid signal|
|TIMING_MODE|Out|Timing mode|
|TS[1..4]|Out|Per timing state signaling|
|TS_CODE_[0..1]|Out|Binary encoded timing state|
|/TS_RESET|Out|Inverted power on reset|
|/TS_SETTLED|Out|Timing state setup complete|
|/TSEQ_CNT3|Out|Low during TSTEP 3|
|TIMING_D[0..7]|Bidirectional|Timing ROM/RAM data bus|

## 3. Theory of Operation

### 3.1 Timing Mode Select

The timing mode selects between two sets of TS lengths ([Timing Architecture §5.1](../../../../docs/09-timing/02-timing-architecture.md#51-structure)):

* **Mode 0 (optimized):** the normal mode. FETCH, and DEFER without auto-indexing, use shorter TSs.
* **Mode 1 (uniform slow):** every major state uses the slow lengths. This mode is for hardware bring-up.

The mode is a timing ROM address bit, so the ROM holds both sets of lengths ([Terminology §3.5](../../../../docs/09-timing/01-terminology.md#35-timing-rom)).

This is implemented as a simple jumper, JP1, that is pulled down via R18. When the jumper is open, TIMING_MODE is low and the system runs in mode 0. When the jumper is installed, the signal is pulled high, forcing mode 1. This polarity was intentionally chosen so that a lost jumper does not negatively impact system performance. TIMING_MODE drives address bit A0 of the timing ROM through U28 ([Timing ROM §3.1.2](07_timing_rom.md#312-runtime-address-composition)).

### 3.2 Step Counter

U41 (74ACT161 counter) is the runtime step counter, TSEQ ([Terminology §3.2](../../../../docs/09-timing/01-terminology.md#32-timing-sequence-tseq)). It is clocked by TCLK_A_Y4, so it advances one TSTEP per TCLK rising edge ([Terminology §3.1](../../../../docs/09-timing/01-terminology.md#31-timing-step-tstep)).

Its two count enables are RUN (CEP) and /TS_RESET (CET), so it counts only while the system is running and not in reset. /TS_RESET is PWR_ON_RST_A_Y6 inverted by U32D (74ACT04 inverter).

The parallel load input (/PE) is driven by /TP_LAST_STEP_D_Y2, which is low during the last step of a TP. The load is synchronous, so the counter is loaded on the TCLK edge that ends that step. It loads 1, since input 0 is tied high and the other three are tied low, so the next TS starts at step 1. /MR is tied high and unused.

/PE takes priority over the count enables, so the counter is loaded even when it is not counting:

* **During the power on reset:** /TP_LAST_STEP is forced low ([TS & TP Generator §3.5](08_ts_tp_generator.md#35-last-step-detection-and-fanout)), so the counter is loaded to 1 on every TCLK edge.
* **While halted:** the counter was loaded to 1 at the end of the last TP, and RUN then holds it there.

Since only the setup cycles are relevant, only 3 bits are required to accommodate all possible TSEQ lengths. The counter does keep counting through the TP: after a setup length of 7, the two TP steps are counts 8 and 9 (1000 and 1001). Q3 is left unconnected, so the decode and the comparator see these as 0 and 1, which match nothing they look for. TC is also unconnected. The length of the TP is determined separately, by the TP flip-flop and /WR_PULSE on the [TS & TP Generator](08_ts_tp_generator.md#34-tp-generation-and-the-ts-counter-clock).

### 3.3 Step Decode

Two TSTEPs have signals of their own, 2 and 3. U44 (74ACT138 decoder) decodes the step counter's Q0–Q2, with its selected output going low. All three of its enables are tied active, so it is always enabled. The outputs for the other steps are unconnected.

DB_VALID comes from U39B (74ACT109 J-/K flip-flop), clocked by TCLK_A_Y4. Its J input is the step 2 decode, inverted by U32F, and its /K input is /TP_LAST_STEP_D_Y2.

* **Opening:** J is high during step 2, so DB_VALID goes high on the edge that ends step 2.
* **Closing:** J and /K are both low during the last TP step, so DB_VALID goes low on the edge that ends it.

The data bus is therefore valid from TSTEP 3, 100ns into the TS, through the end of the TP, opening one step before CW_VALID ([Terminology §5.8](../../../../docs/09-timing/01-terminology.md#58-db-transfer-window-db_valid)). /TS_RESET_D_Y1 holds the flip-flop low during the power on reset.

Only the runtime step counter drives J, so DB_VALID never opens during a console transaction. This matches Terminology §5.8, which defines the window for TSs. The console transaction's last step still drives /K low, which has no effect because Q is already low.

/TSEQ_CNT3, the step 3 decode, goes low during step 3. It opens the CW_VALID window on the [TS & TP Generator](08_ts_tp_generator.md#31-cw_valid-window-generation).

### 3.4 Setup Time End

A TS can have a variable length, depending on the major state (MS_EFF), AUTO_INDEX_REQUIRED, the timing mode, and which TS (1 through 4) is currently active ([Timing ROM §3.1.2](07_timing_rom.md#312-runtime-address-composition)). The timing ROM/RAM hold a 3 bit binary coded value, 4 to 7, that represents the length of the setup period ([Terminology §3.5](../../../../docs/09-timing/01-terminology.md#35-timing-rom), [Timing Architecture §5.1](../../../../docs/09-timing/02-timing-architecture.md#51-structure)).

This value, TIMING_D0–D2, is read from the timing RAM into the Q inputs of U45 (74F521 comparator), while the current count is read by the P inputs ([Timing ROM §3.3](07_timing_rom.md#33-data-outputs)). The count is only 3 bits, so inputs 3–7 on both sides are tied low. TIMING_D3, the TP width, is not compared; it goes to the [TS & TP Generator](08_ts_tp_generator.md#32-wr_pulse-generation). The /OE pin is also tied low, so the chip is always enabled. When the P inputs match the Q inputs the output goes low; this is the /TS_SETTLED signal.

/TS_SETTLED is only meaningful once the timing RAM output has settled after the start of the TS. The TS & TP Generator gates it with CW_VALID for this reason ([TS & TP Generator §3.4.1](08_ts_tp_generator.md#341-gating-ts_settled-with-cw_valid)).

### 3.5 TS Code Generation & TS Signaling

Two representations of the current TS are available ([Terminology §5.2](../../../../docs/09-timing/01-terminology.md#52-implementation)). U42 (74F161 counter) provides a 2-bit binary coded value, while U43 (74ACT238 decoder) provides a series of four one-hot signals that represent each unique TS.

Unlike the step counter, U42 never loads: its active-low load enable is tied high, and its data inputs are tied low. Its clock is TS_COUNT_CLK, generated on the [TS & TP Generator](08_ts_tp_generator.md#34-tp-generation-and-the-ts-counter-clock), which rises as each TP ends. Both count enables are tied to RUN, so the counter advances once at the end of each TP while the system is running. It does not count while halted. During the power on reset, /TS_RESET_D_Y1 holds its asynchronous reset (/MR), so it is held at 00 (TS1) and comes out of the reset in a known state.

Only Q0 and Q1 are used; the rest are unconnected. The upper bits keep counting, but the low two wrap from 11 to 00, taking TS4 back to TS1. TS_CODE_0 and TS_CODE_1 also form address bits A3 and A4 of the timing ROM ([Timing ROM §3.1.2](07_timing_rom.md#312-runtime-address-composition)).

U43, the non-inverting counterpart of the '138, decodes the code into the one-hot signals. All its enables are tied active. Inputs A0 and A1 take the code and A2 is tied low, so outputs 0–3 are TS1–TS4 and the rest are unconnected. A decoded TS line can glitch while the code changes at a TS boundary, so none of them may be used as a clock or an edge ([Terminology §5.3](../../../../docs/09-timing/01-terminology.md#53-properties)).

#### 3.5.1 Sampling RUN at the End of TP

RUN changes only at the end of TP4, or at the end of the console TP (TP_FP). Its output rank is clocked by the falling edge of TP, the same edge that raises TS_COUNT_CLK and clocks U42. U42 therefore samples RUN on the edge that changes it, and must see the value from before the edge:

* **HALT:** RUN falls as TP4 ends. U42 must still see RUN high, so the TS wraps from TS4 to TS1.
* **START:** RUN rises as TP_FP ends. U42 must still see RUN low, so the first TS is TS1.

Together these keep the TS at TS1 whenever the processor is halted ([Terminology §3.2](../../../../docs/09-timing/01-terminology.md#32-timing-sequence-tseq)).

This is an ordinary transfer between two registers on a shared clock, so it is a race only in the usual sense: it works if RUN changes after U42's hold time has passed. The 74F161's hold time for ENP and ENT is 0ns. RUN's change comes after the output rank's clock-to-output delay, and RUN drives many loads, so it will be slower still. The margin is reduced only if the output rank is clocked earlier than U42, so its clock must be derived from TP no earlier than TS_COUNT_CLK.

RUN is not registered again for U42. An extra register would be clocked by an edge of its own, and its output would have the same relationship to that edge, so it would only move the race, at the cost of another package and another clock load. U42 needs the pre-edge value of RUN, which is exactly what the output rank holds until the edge.

This depends on the RUN register, which is not yet drawn. Check the margin when it is.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U32D, U32F|
|[74ACT109](../../../common/datasheets/cd74act109.pdf)|Dual J-K Positive-Edge-Triggered Flip-Flops With Clear and Preset|U39B|
|[74ACT138](../../../common/datasheets/cd74act138.pdf)<sup>1</sup>|3-Line to 8-Line Decoders/Demultiplexers|U44|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U41|
|[74ACT238](../../../common/datasheets/cd74act238.pdf)<sup>1</sup>|3-Line to 8-Line Decoder/Demultiplexer|U43|
|[74F161](../../../common/datasheets/sn74f161a.pdf)|Synchronous 4-Bit Binary Counter|U42|
|[74F521](../../../common/datasheets/sn74f521.pdf)|8-Bit Identity Comparators|U45|

<sup>1</sup> The 74ACT138 is the inverting decoder: the selected output goes low. The 74ACT238 is the non-inverting decoder: the selected output goes high.
