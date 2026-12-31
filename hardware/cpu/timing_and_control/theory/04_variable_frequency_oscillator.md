# Variable Frequency Oscillator

Schematic: [timing_and_control.pdf](../timing_and_control.pdf), sheet "Variable Frequency Oscillator". Requirements: [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

## 1. Purpose

This sheet allows fractions of the MCLK frequency to be used as TCLK, giving a variable frequency TCLK.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|MCLK_C_Y1|In|MCLK (U7 Y1); clocks U14, U20 and U4A|
|M1_TCLK_EN|Out|U4A's output|

## 3. Theory of Operation

### 3.1 Rate Selection

Switch SW2 is an 8 position DIP switch.  A user can toggle in an 8-bit binary value on it to determine the multiplier (K) that will be used to create TCLK.  Given the 20 MHz frequency of MCLK and an 8-bit value, each increment is 78.125 kHz.  The effective frequency can be calculated as:

```text
Freq = K * 78.125 kHz
```

Where `K` is the binary value from the switches, with switch 1 being the most significant bit and switch 8 being the least significant bit.

Some illustrative settings:

|K|Frequency|Pulse spacing|
|---|---|---|
|26|2.03 MHz|Uneven|
|32|2.5 MHz|Even|
|64|5 MHz|Even|
|128|10 MHz|Even|
|154|12.03 MHz|Uneven|
|205|16.02 MHz|Uneven|
|255|19.92 MHz|Uneven|
|0|20 MHz<sup>1</sup>|Even|

1. See [section 3.3](#33-k0-special-case)

### 3.2 Signal Generation and Conditioning

The 8 switches in SW2 are each tied low on one contact.  The other contact is connected to an inverter (U17A-B and U16A-F, 74ACT04 inverters), which gives the switches a more conventional orientation, where open is off and closed is on.  Each line is pulled up via resistors R5-R17.  The resultant signals are captured by U14 (74ACT574 octal register), which acts as an 8-bit register.  The register is clocked by MCLK, ensuring that values do not change mid cycle.

The latched signals are provided as one input to an 8-bit adder made up of U18 & U19 (74F283 4-bit adder).  U18 forms the low nibble and has no carry in, so its C0 is tied low.  U19 forms the high nibble: its carry in is the carry out of U18, and its carry out feeds the mode 1 enable signal (M1_TCLK_EN).  The output of the adder is captured by another register (U20) and is supplied as the second input to the adder.  For example:

Assume that K=213 (1101 0101).

|T|A|B|Carry (U19-C4)|
|---|---|---|---|
|0|213|0|0|
|1|213|213|1|
|2|213|170|1|
|3|213|127|1|
|4|213|84|1|
|5|213|41|0|
|6|213|254|1|
|7|213|211|1|
|8|213|168|1|
|9|213|125|1|
|10|213|82|1|
|11|213|39|0|
|12|213|252|1|

In that situation the carry out goes low at T=5 and T=11, yielding a frequency of ~16.64 MHz:

![Variable frequency accumulator](../../../../diagrams/timing/variable-frequency-accumulator/export/variable-frequency-accumulator.png)

### 3.3 K=0 Special Case

The system as described above will effectively halt if K=0.  To prevent this, the design calls for K=0 to run the clock at full speed, behaving exactly the same as K=256.  To accomplish this, another signal is created by NORing all 8 switch register bits via U13A (4078 8-input NOR/OR).  The register bits are evaluated rather than the switches directly, to avoid mid-cycle changes.

### 3.4 M1_TCLK_EN generation

The actual generation of the enable signal is an OR (U15A, 74ACT32 OR) of the K0 special case handler and the carry out of the adders.  If K=0 then M1_TCLK_EN is always high, otherwise it is high when there is a carry out.  This is then captured in U4A (74F74 D flip-flop), which is clocked by MCLK so that the enable changes take effect immediately after an MCLK edge.  It also has the effect of changing the enable immediately after an MCLK edge, as opposed to the adder's carry delay combined with U15A's delay, providing timing margin.  This comes at the cost of one MCLK cycle delay.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[4078](../../../common/datasheets/cd4078b.pdf)|CMOS 8-Input NOR/OR Gate|U13A|
|[74ACT04](../../../common/datasheets/cd74act04.pdf)|Hex Inverters|U16A–U16F, U17A, U17B|
|[74ACT32](../../../common/datasheets/sn74act32.pdf)|Quadruple 2-Input Positive-OR Gates|U15A|
|[74ACT574](../../../common/datasheets/cd74act574.pdf)|Octal D-Type Flip-Flop, 3-State Positive-Edge-Triggered|U14, U20|
|[74F283](../../../common/datasheets/sn74f283.pdf)|4-Bit Binary Full Adders With Fast Carry|U18, U19|
|[74F74](../../../common/datasheets/sn74f74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops With Clear and Preset|U4A|
