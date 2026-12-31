# Control

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|DP_ADDR_[0..14]|In||
|DP_ROM_CPY_A[0..14]|In||
|MAPPING_ADDR_[0..14]|In||
|/PWR_ON_RST_B_Y2|In||
|/PWR_ON_RST_B_Y3|In||
|/PWR_ON_RST_B_Y4|In||
|/PWR_ON_RST_B_Y5|In||
|/PWR_ON_RST_B_Y6|In||
|/RAM_OE_F_Y3|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y5|In||
|/RAM_WE_F_Y6|In||
|ROM_CPY_G_A[0..14]|In||
|/ROM_OE_F_Y1|In||
|/ROM_OE_F_Y2|In||
|SEQUENCER_ADDR_[0..14]|In||
|DP_D[0..39]|Bidirectional||
|MAPPING_D[0..7]|Bidirectional||
|SEQUENCER_D[0..7]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Mapping ROM](23_mapping_rom.md)
- [Sequencer ROM](24_sequencer_rom.md)
- [Datapath ROM](25_datapath_rom.md)

## 4. Parts

None.
