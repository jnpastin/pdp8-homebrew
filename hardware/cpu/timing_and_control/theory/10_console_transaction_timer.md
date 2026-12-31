# Console Transaction Timer

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|FP_CMD_CAPT|In||
|RUN|In||
|TCLK_A_Y4|In||
|/TP_LAST_STEP_D_Y2|In||
|/TS_RESET_D_Y1|In||
|/FP_SEQ_CNT3|Out||
|FP_TS_SETTLED|Out||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U32A, U32B|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U33B|
|[74ACT11](../../../common/datasheets/sn74act11.pdf)|Triple 3-Input AND Gates|U46B|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U47|
|[74F10](../../../common/datasheets/sn74f10.pdf)|Triple 3-Input Positive-NAND Gates|U36C|
