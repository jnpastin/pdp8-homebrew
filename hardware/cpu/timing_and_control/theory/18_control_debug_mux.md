# Control Debug Mux

## 1. Purpose

TBD.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|/DP_0_EN|In||
|/DP_1_EN|In||
|/DP_2_EN|In||
|/DP_3_EN|In||
|/DP_4_EN|In||
|/MAPPING_EN|In||
|/SEQUENCER_EN|In||
|/TIMING_EN|In||
|CTRL_DBG_D[0..7]|Bidirectional||
|DP_D[0..39]|Bidirectional||
|MAPPING_D[0..7]|Bidirectional||
|SEQUENCER_D[0..7]|Bidirectional||
|TIMING_D[0..7]|Bidirectional||

## 3. Theory of Operation

TBD.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U96, U97, U98, U99, U100, U101, U102, U103|
