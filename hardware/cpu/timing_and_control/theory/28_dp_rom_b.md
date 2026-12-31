# DP ROM - B

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|DP_RAM_ADDR_I_[0..14]|In||
|DP_ROM_CPY_A[0..14]|In||
|/PWR_ON_RST_B_Y3|In||
|/PWR_ON_RST_B_Y4|In||
|/RAM_OE_F_Y3|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y5|In||
|/RAM_WE_F_Y6|In||
|/ROM_OE_F_Y1|In||
|/ROM_OE_F_Y2|In||
|DP_D[0..39]|Bidirectional||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[28C256](../../../common/datasheets/at28c256.pdf)|256K (32K x 8) Paged Parallel EEPROM|U91, U92|
|[AS7C256-15PCN](../../../common/datasheets/as7c256c-15pcn.pdf)|32K x 8 Bit High Speed CMOS SRAM|U89, U90|
