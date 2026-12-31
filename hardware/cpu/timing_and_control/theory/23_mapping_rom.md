# Mapping ROM

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|MAPPING_ADDR_[0..14]|In||
|/PWR_ON_RST_B_Y2|In||
|/PWR_ON_RST_B_Y4|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y6|In||
|ROM_CPY_G_A[0..14]|In||
|/ROM_OE_F_Y2|In||
|MAPPING_D[0..7]|Bidirectional||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[28C256](../../../common/datasheets/at28c256.pdf)|256K (32K x 8) Paged Parallel EEPROM|U66|
|[74ACT157](../../../common/datasheets/cd74act157.pdf)|Quadruple 2-Line to 1-Line Data Selector/Multiplexer|U63, U64, U67, U68|
|[AS7C256-15PCN](../../../common/datasheets/as7c256c-15pcn.pdf)|32K x 8 Bit High Speed CMOS SRAM|U65|
