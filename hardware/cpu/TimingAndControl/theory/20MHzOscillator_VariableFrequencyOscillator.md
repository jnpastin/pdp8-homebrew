# 20 MHz & Variable Frequency Oscillators

Schematic: [TimingAndControl.pdf](../TimingAndControl.pdf), sheet "20 MHz & Variable Frequency Oscillators". Requirements: [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

## 1. Purpose

This sheet implements MCLK as a 20 MHz oscillator.  It also allows fractions of that frequency to be used as TCLK, giving a variable frequency TCLK.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|20MHz_OSC|Out|MCLK; clocks every register in the clock source|
|M1_TCLK_EN|Out|Carry out of the 8-bit adder; mode 1 enable, ORed with M1_K0 on the Oscillators sheet|
|M1_K0|Out|High when K = 0, so that K = 0 runs at full speed|

## 3. Theory of Operation

### 3.1 20 MHz Oscillator

The 20 MHz oscillator (Y1) serves as MCLK for the CPU.  Timing states, major states, and other timing related signals are all derived from it.  Its signal is not propagated beyond this board, so any devices or systems that rely on consistent fixed speed clocks (baud rate generators, etc...) will need to supply their own oscillator.

### 3.2 Variable Frequency Mode

#### 3.2.1 Rate Selection

Switch SW2 is an 8 position DIP switch.  A user can toggle in an 8-bit binary value on it to determine the multiplier (K) that will be used to create TCLK.  Given the 20 MHz oscillator and an 8-bit value, each increment is 78.125 kHz.  The effective frequency can be calculated as:

```text
Freq = K * 78.125 kHz
```

Where `K` is the binary value from the switches, with switch 1 being the most significant bit and switch 8 being the least significant bit.

Some useful settings:

|K|Frequency|Pulse spacing|
|---|---|---|
|26|2.03 MHz|Uneven|
|32|2.5 MHz|Even|
|64|5 MHz|Even|
|128|10 MHz|Even|
|154|12.03 MHz|Uneven|
|205|16.02 MHz|Uneven|
|255|19.92 MHz|Uneven|
|0|20 MHz (counts as 256)|Even|

#### 3.2.2 Signal Generation and Conditioning

The 8 switches in SW2 are all tied low on one contact.  The other contact is connected to an inverter (U2A-B, U9A-E), which gives the switches a more conventional orientation, where open is off and closed is on.  Each line is pulled up via resistors R5-R12.  The resultant signals are captured by the octal D flip-flop U11, which acts as an 8-bit register.  The register is clocked by the oscillator, ensuring that values do not change mid cycle.

The latched signals are provided as one input to an 8-bit adder made up of U13 & U12.  U13 forms the low nibble and has no carry in, so its C0 is tied low.  U12 forms the high nibble: its carry in is the carry out of U13, and its carry out is the mode 1 enable signal (M1_TCLK_EN).  The output of the adder is captured by another register (U14) and is supplied as the second input to the adder.  For example:

Assume that K=213 (1101 0101).

|T|A|B|M1_TCLK_EN|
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

In that situation the M1_TCLK_EN line goes low at T=5 and T=11, yielding a frequency of ~16.64 MHz:

![Variable frequency accumulator](../../../../diagrams/timing/variable-frequency-accumulator/export/variable-frequency-accumulator.png)

#### 3.2.3 K=0 Special Case

The system as described above will effectively halt if K=0.  To prevent this, the design calls for K=0 to run the clock at full speed, behaving exactly the same as K=256.  To accomplish this, another signal is created by NORing all 8 switch register bits via U7A.  The register bits are evaluated rather than the switches directly, to avoid mid-cycle changes.  When all bits are low, M1_K0 is high, and it is processed by the circuit on the [Oscillators](./Oscillators.md) sheet.
