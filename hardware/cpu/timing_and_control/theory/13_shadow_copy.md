# Shadow Copy

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|/CTRL_CPY_VAL_EN|In||
|ROM_CPY_ADDR_CLK_E_Y4|In|From Copy Counter, Copy Timer|
|SUPV_RST_SYNC|In||
|SUPV_RST_SYNC_E_Y1|In|From Copy Counter, Copy Timer|
|SUPV_RST_SYNC_E_Y2|In|From Copy Counter, Copy Timer|
|TCLK_A_Y0|In||
|DP_ROM_CPY_A[0..14]|Out||
|/RAM_OE_F_Y3|Out||
|/RAM_OE_F_Y4|Out||
|/RAM_WE_F_Y5|Out||
|/RAM_WE_F_Y6|Out||
|ROM_CPY_ADDR_CLK|Out|To Copy Control, Copy Timer|
|ROM_CPY_ADDR_HI|Out|To Copy Control, Copy Counter|
|ROM_CPY_DONE|Out||
|ROM_CPY_G_A[0..14]|Out||
|/ROM_CPY_STROBE_E_Y5|Out|To Copy Control, Copy Timer|
|/ROM_OE_F_Y1|Out||
|/ROM_OE_F_Y2|Out||
|SUPV_RST_SYNC_E_Y3|Out|To Copy Control, Copy Timer|

## 3. Theory of Operation

Sub-sheets:

- [Copy Counter](14_copy_counter.md)
- [Copy Timer](15_copy_timer.md)
- [Copy Control](16_copy_control.md)

## 4. Parts

None.
