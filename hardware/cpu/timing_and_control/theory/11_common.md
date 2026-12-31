# Common

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|ROM_CPY_DONE|In|From Power On Reset, Shadow Copy|
|TCLK_A_Y0|In||
|TCLK_A_Y1|In||
|TCLK_A_Y2|In||
|/CTRL_CPY_VAL_EN|Out|To Debug, Shadow Copy|
|DP_ROM_CPY_A[0..14]|Out||
|PWR_ON_RST|Out||
|/RAM_OE_F_Y3|Out||
|/RAM_OE_F_Y4|Out||
|/RAM_WE_F_Y5|Out||
|/RAM_WE_F_Y6|Out||
|ROM_CPY_G_A[0..14]|Out||
|/ROM_OE_F_Y1|Out||
|/ROM_OE_F_Y2|Out||
|SUPV_RST_SYNC|Out|To Debug, Power On Reset, Shadow Copy|
|DP_D[0..39]|Bidirectional||
|MAPPING_D[0..7]|Bidirectional||
|SEQUENCER_D[0..7]|Bidirectional||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Power On Reset](12_power_on_reset.md)
- [Shadow Copy](13_shadow_copy.md)
- [Debug](17_debug.md)
- [External Interfaces](19_external_interfaces.md)

## 4. Parts

None.
