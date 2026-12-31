# Timing Generator

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|AUTO_INDEX_REQUIRED|In||
|FP_CMD_CAPT|In||
|MS_EFF_[0..2]|In||
|PWR_ON_RST_A_Y6|In||
|/PWR_ON_RST_B_Y1|In||
|/PWR_ON_RST_B_Y4|In||
|/RAM_OE_F_Y4|In||
|/RAM_WE_F_Y6|In||
|ROM_CPY_G_A[0..14]|In||
|/ROM_OE_F_Y2|In||
|RUN|In||
|TCLK_A_Y4|In||
|TCLK_A_Y5|In||
|TIMING_MODE|In|From TS & TP Generator, Timing ROM|
|TS_CODE_[0..1]|In|From TS & TP Generator, Timing ROM|
|CW_VALID|Out||
|DB_VALID|Out||
|FP_CMD_DONE|Out||
|TP|Out||
|TS[1..4]|Out||
|/WR_PULSE|Out||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

Sub-sheets:

- [Timing ROM](07_timing_rom.md)
- [TS & TP Generator](08_ts_tp_generator.md)

## 4. Parts

None.
