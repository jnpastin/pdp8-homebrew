# Debug

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|SUPV_RST_SYNC|In||
|TCLK_A_Y2|In||
|/CTRL_CPY_VAL_EN|Out||
|/DP_0_EN|Out|To Control Debug Mux|
|/DP_1_EN|Out|To Control Debug Mux|
|/DP_2_EN|Out|To Control Debug Mux|
|/DP_3_EN|Out|To Control Debug Mux|
|/DP_4_EN|Out|To Control Debug Mux|
|/MAPPING_EN|Out|To Control Debug Mux|
|/SEQUENCER_EN|Out|To Control Debug Mux|
|/TIMING_EN|Out|To Control Debug Mux|
|CTRL_DBG_D[0..7]|Bidirectional|Shared with Control Debug Mux|
|DP_D[0..39]|Bidirectional||
|MAPPING_D[0..7]|Bidirectional||
|SEQUENCER_D[0..7]|Bidirectional||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Control Debug Mux](18_control_debug_mux.md)

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT138](../../../common/datasheets/cd74act138.pdf)|3-Line to 8-Line Decoders/Demultiplexers|U95|
|[74ACT74](../../../common/datasheets/sn74act74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops|U93A, U93B, U94A, U94B|
