# Copy Control

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|/CTRL_CPY_VAL_EN|In||
|ROM_CPY_ADDR_CLK|In||
|ROM_CPY_ADDR_HI|In||
|/ROM_CPY_STROBE_E_Y5|In||
|SUPV_RST_SYNC_E_Y3|In||
|/RAM_OE_F_Y3|Out||
|/RAM_OE_F_Y4|Out||
|/RAM_WE_F_Y5|Out||
|/RAM_WE_F_Y6|Out||
|ROM_CPY_DONE|Out||
|/ROM_OE_F_Y1|Out||
|/ROM_OE_F_Y2|Out||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U17C, U17D|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U30A, U30D|
|[74ACT32](../../../common/datasheets/sn74act32.pdf)|Quadruple 2-Input Positive-OR Gates|U15B, U15C, U15D|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U62|
|[74HCT00](../../../common/datasheets/sn74hct00.pdf)|Quadruple 2-Input Positive-NAND Gates|U12C|
|[74HCT74](../../../common/datasheets/74hc_hct74.pdf)|Dual D-Type Flip-Flop With Set and Reset; Positive Edge-Trigger|U61A, U61B|
