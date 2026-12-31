# TS & TP Sequencer

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|PWR_ON_RST_A_Y6|In||
|RUN|In||
|TCLK_A_Y4|In||
|/TP_LAST_STEP_D_Y2|In||
|/TS_RESET_D_Y1|In||
|DB_VALID|Out||
|TIMING_MODE|Out||
|TS[1..4]|Out||
|TS_CODE_[0..1]|Out||
|TS_COUNT_CLK|Out||
|/TS_RESET|Out||
|/TS_SETTLED|Out||
|/TSEQ_CNT3|Out||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U32D, U32F|
|[74ACT109](../../../common/datasheets/cd74act109.pdf)|Dual J-K Positive-Edge-Triggered Flip-Flops With Clear and Preset|U39B|
|[74ACT138](../../../common/datasheets/cd74act138.pdf)|3-Line to 8-Line Decoders/Demultiplexers|U44|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U41|
|[74ACT238](../../../common/datasheets/cd74act238.pdf)|3-Line to 8-Line Decoder/Demultiplexer|U43|
|[74F161](../../../common/datasheets/sn74f161a.pdf)|Synchronous 4-Bit Binary Counter|U42|
|[74F521](../../../common/datasheets/sn74f521.pdf)|8-Bit Identity Comparators|U45|
