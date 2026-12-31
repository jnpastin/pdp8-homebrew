# Datapath ROM

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|DP_ADDR_[0..14]|In||
|DP_RAM_ADDR_I_[0..14]|In|From DP ROM - B, Datapath Buffering|
|DP_ROM_CPY_A[0..14]|In||
|DP_ROM_CPY_H_A[0..14]|In|From DP ROM - A, Datapath Buffering|
|/PWR_ON_RST_B_Y3|In||
|/PWR_ON_RST_B_Y4|In||
|/PWR_ON_RST_B_Y6|In||
|/RAM_OE_F_Y3|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y5|In||
|/RAM_WE_F_Y6|In||
|ROM_CPY_G_A[0..14]|In||
|/ROM_OE_F_Y1|In||
|/ROM_OE_F_Y2|In||
|DP_RAM_ADDR_[0..14]|Out|To DP ROM - A, Datapath Buffering|
|DP_D[0..39]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Datapath Buffering](26_datapath_buffering.md)
- [DP ROM - A](27_dp_rom_a.md)
- [DP ROM - B](28_dp_rom_b.md)

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT157](../../../common/datasheets/cd74act157.pdf)|Quadruple 2-Line to 1-Line Data Selector/Multiplexer|U75, U76, U77, U78|
