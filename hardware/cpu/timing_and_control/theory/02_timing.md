# Timing

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|AUTO_INDEX_REQUIRED|In||
|FP_CMD_CAPT|In||
|MS_EFF_[0..2]|In||
|PWR_ON_RST|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y6|In||
|ROM_CPY_G_A[0..14]|In||
|/ROM_OE_F_Y2|In||
|RUN|In||
|TCLK|In|From Clock Generation|
|CW_VALID|Out||
|DB_VALID|Out||
|FP_CMD_DONE|Out||
|PWR_ON_RST_A_Y6|Out||
|/PWR_ON_RST_B_Y1|Out|To Timing Generator|
|/PWR_ON_RST_B_Y2|Out||
|/PWR_ON_RST_B_Y3|Out||
|/PWR_ON_RST_B_Y4|Out||
|/PWR_ON_RST_B_Y5|Out||
|/PWR_ON_RST_B_Y6|Out||
|TCLK_A_Y0|Out||
|TCLK_A_Y1|Out||
|TCLK_A_Y2|Out||
|TCLK_A_Y4|Out||
|TCLK_A_Y5|Out||
|TP|Out||
|TS[1..4]|Out||
|/WR_PULSE|Out||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Clock Generation](03_clock_generation.md)
- [Timing Generator](06_timing_generator.md)

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT14](../../../common/datasheets/cd74act14.pdf)|Hex Schmitt-Trigger Inverter|U2E|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U1, U3|
