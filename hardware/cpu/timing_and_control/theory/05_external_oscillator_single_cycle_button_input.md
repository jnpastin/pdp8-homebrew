# External Oscillator & Single Cycle Button Inputs

Schematic: [timing_and_control.pdf](../timing_and_control.pdf), sheet "External Oscillator & Single Cycle Button Inputs". Requirements: [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

## 1. Purpose

This sheet contains two independent blocks.  Both provide the interface and input signal conditioning for TCLK modes: the Single Cycle button (mode 3) and the External Oscillator input (mode 2).

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|MCLK_C_Y2|In|MCLK (U7 Y2); clocks both synchronizers (U22, U23)|
|M2_TERM_EN|Passive|To SW1 switch 3 and the 50 Ω termination (R2) on the Clock Generation sheet|
|M2_DC_CPL_EN_A, M2_DC_CPL_EN_B|Passive|Either side of C10; SW1 switch 2 bridges them for DC coupling|
|M2_TCLK_EN|Out|One-cycle pulse for each rising edge of the external input; mode 2 input of the mode multiplexer|
|M3_TCLK_EN|Out|One-cycle pulse for each press of the button; mode 3 input of the mode multiplexer|

## 3. Theory of Operation

### 3.1 Single Cycle Push Button

The goal of this input is to allow one MCLK cycle for each press of the button.  An SPDT pushbutton is the physical input, with its common contact grounded and both the NO and NC contacts pulled up to Vcc.  U21B (74LS279 /S-/R latch) is an SR latch that is used to debounce the signal from the button.  By having the NC contact connected to the reset line and the NO contact connected to the set line, the latch will set on push and reset on release.

The contact that is breaking may chatter, and the contact that is making will bounce.  Each bounce only repeats the set or reset that the latch already holds, and while the button is between contacts both inputs are high and the latch holds its state.  The latch output therefore changes exactly once per press and once per release:

![Switch debounce](../../../../diagrams/timing/single-cycle-debounce/export/single-cycle-debounce.png)

The signal is then passed through a series of four D flip-flops provided by U22 (74ACT175 quad D flip-flop).  These synchronize the signal to MCLK and detect its rising edge.  All four flip-flops are clocked by MCLK.

|FF|D Input|Purpose|
|---|---|---|
|0|Debounced button signal|First synchronizer stage, it may go metastable|
|1|FF0-Q|Second stage, at this point the signal is "clean"|
|2|FF1-Q|Second stage delayed by one cycle, used for edge detection|
|3|FF1-Q AND FF2-/Q|High for exactly one cycle after each rising edge|

The AND of FF1-Q and FF2-/Q (U6D, 74ACT08 AND) is what does the edge detection and limits the output to one pulse:

![Edge detection](../../../../diagrams/timing/m2_m3-edge-detection/export/m2_m3-edge-detection.png)

The result is that the rising edge of the button press propagates through the flip-flops, and at T=4 a single 50 ns pulse is generated on the mode 3 enable line (M3_TCLK_EN).

### 3.2 External Oscillator Input

This input takes an external signal and uses it to allow one MCLK cycle per external clock cycle.  The input can be configured with or without 50 Ω termination, and it can be AC or DC coupled.  These functions are controlled by switches 3 & 2 in SW1 on the Clock Generation sheet.  Closing switch 3 adds in the 50 Ω termination resistor (R2) shown on the Clock Generation sheet.  The resistor is sized to accommodate the accidental injection of logic level signals without damaging the circuit.  The resistor must be physically close to the connector on the board, with a relatively short path.

AC/DC coupling is controlled by switch 2.  AC coupling is provided by C10, with R13 & R16 providing a DC bias of 1.47 V to ensure that an AC coupled signal is centered within the hysteresis provided by the Schmitt trigger in U2 (74ACT14 Schmitt-trigger inverter).  When switch 2 is closed, the input signal bypasses C10, yielding DC coupling.  The bias resistors yield ~106 kΩ, which adds negligible load to any given source.

R15 provides overcurrent protection to U2.  D1 & D2 (BAT85 Schottky diodes) clamp overvoltage on the input, limiting the signal to between -0.3 V and +5.3 V.  The size of R15 is the limiting factor: at 1/4 W it can pass 15.8 mA, giving absolute min/max input values of -16 V/+21 V of sustained DC.  For AC coupled input signals greater than ~3.5 V p-p, the DC bias shifts from being set by the resistor divider to being set by the diode clamps as the amplitude increases, ultimately settling at 2.5V.

The first inverter (U2A) provides hysteresis, allowing the input waveform to be other than a square wave.  There are two inverters in order to maintain the polarity of the input signal.

The input signal is then passed to a flip-flop network (U23, with AND gate U6B) identical to the one described in section 3.1, which generates M2_TCLK_EN.

The limits of the input frequency depend on the waveform and coupling.  The upper design limit is around 2 MHz, while the lower limits are:

|Coupling|Waveform|Lower Frequency Limit|
|---|---|---|
|DC|Any|0.1 Hz<sup>1</sup>|
|AC<sup>2</sup>|Sine|0.1 Hz|
|AC|Square|1 Hz|

1. The DC signal must still cross U2A's input threshold voltage levels.
2. Assuming a 50% duty cycle; uneven duty cycles will impact the lower limit.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U6B, U6D|
|[74ACT14](../../../common/datasheets/cd74act14.pdf)|Hex Schmitt-Trigger Inverter|U2A, U2B|
|[74ACT175](../../../common/datasheets/cd74act175.pdf)|Quadruple D-Type Flip-Flop With Clear|U22, U23|
|[74LS279](../../../common/datasheets/sn74ls279a.pdf)|Quadruple S-R Latches|U21B|
|[BAT85](../../../common/datasheets/bat85.pdf)|Schottky Barrier Single Diode|D1, D2|
