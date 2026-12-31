# Copy Counter

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|/CTRL_CPY_VAL_EN|In||
|ROM_CPY_ADDR_CLK_E_Y4|In||
|SUPV_RST_SYNC_E_Y1|In||
|SUPV_RST_SYNC_E_Y2|In||
|DP_ROM_CPY_A[0..14]|Out||
|ROM_CPY_ADDR_HI|Out||
|ROM_CPY_G_A[0..14]|Out||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U53, U54, U55, U56|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U51, U52|
|[74HCT00](../../../common/datasheets/sn74hct00.pdf)|Quadruple 2-Input Positive-NAND Gates|U12B|
