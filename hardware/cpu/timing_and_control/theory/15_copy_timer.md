# Copy Timer

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|ROM_CPY_DONE|In||
|SUPV_RST_SYNC|In||
|TCLK_A_Y0|In||
|ROM_CPY_ADDR_CLK|Out||
|ROM_CPY_ADDR_CLK_E_Y4|Out||
|/ROM_CPY_STROBE_E_Y5|Out||
|SUPV_RST_SYNC_E_Y1|Out||
|SUPV_RST_SYNC_E_Y2|Out||
|SUPV_RST_SYNC_E_Y3|Out||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U17E|
|[74ACT11](../../../common/datasheets/sn74act11.pdf)|Triple 3-Input AND Gates|U57B, U57C|
|[74ACT14](../../../common/datasheets/cd74act14.pdf)|Hex Schmitt-Trigger Inverter|U2F|
|[74ACT161](../../../common/datasheets/cd74act161.pdf)|4-Bit Synchronous Binary Counters|U60|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U59|
|[74ACT74](../../../common/datasheets/sn74act74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops|U58A, U58B|
