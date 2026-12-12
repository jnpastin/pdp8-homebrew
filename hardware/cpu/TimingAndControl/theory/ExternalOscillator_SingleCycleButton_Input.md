# External Oscillator & Single Cycle Button Inputs

Schematic: [TimingAndControl.pdf](../TimingAndControl.pdf), sheet "External Oscillator & Single Cycle Button Inputs". Requirements: [Packaging §5](../../../../docs/10-physical-design/01-packaging.md#5-clock-source).

## 1. Purpose

This sheet contains two independent blocks.  Both provide the interface and input signal conditioning for TCLK modes: the Single Cycle button (mode 3) and the External Oscillator input (mode 2).

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|20MHz_OSC|In|MCLK; clocks both synchronizers (U15, U16)|
|M2_TERM_EN|In|To SW1 switch 3 and the 50 Ω termination (R4) on the Oscillators sheet|
|M2_DC_CPL_EN_A, M2_DC_CPL_EN_B|In|Either side of C16; SW1 switch 4 bridges them for DC coupling|
|M2_TCLK_EN|Out|One-cycle pulse for each rising edge of the external input; mode 2 input of the mode multiplexer|
|M3_TCLK_EN|Out|One-cycle pulse for each press of the button; mode 3 input of the mode multiplexer|

## 3. Theory of Operation

### 3.1 Single Cycle Push Button

The goal of this input is to allow one oscillator clock cycle for each press of the button.  An SPDT pushbutton is the physical input, with its common contact grounded and both the NO and NC contacts pulled up to Vcc.  U4B is an SR latch that is used to debounce the signal from the button.  By having the NC contact connected to the reset line and the NO contact connected to the set line, the latch will set on push and reset on release.

The contact that is breaking may chatter, and the contact that is making will bounce.  Each bounce only repeats the set or reset that the latch already holds, and while the button is between contacts both inputs are high and the latch holds its state.  The latch output therefore changes exactly once per press and once per release:

![Switch debounce](../../../../diagrams/timing/single-cycle-debounce/export/single-cycle-debounce.png)

The signal is then passed through a series of four D flip-flops provided by U15.  These synchronize the signal to the 20 MHz oscillator and detect its rising edge.  All four flip-flops are clocked by the 20 MHz oscillator.

|FF|D Input|Purpose|
|---|---|---|
|0|Debounced button signal|First synchronizer stage, it may go metastable|
|1|FF0-Q|Second stage, at this point the signal is "clean"|
|2|FF1-Q|Second stage delayed by one cycle, used for edge detection|
|3|FF1-Q AND FF2-/Q|High for exactly one cycle after each rising edge|

The AND of FF1-Q and FF2-/Q is what does the edge detection and limits the output to one pulse:

|T|Input Signal|D0|Q0|D1|Q1|D2|/Q2|D3|Q3|
|---|---|---|---|---|---|---|---|---|---|
|0|L|L|L|L|L|L|H|L|L|
|1|H|H|L|L|L|L|H|L|L|
|2|H|H|H|H|L|L|H|L|L|
|3|H|H|H|H|H|H|H|H|L|
|4|H|H|H|H|H|H|L|L|H|
|5|H|H|H|H|H|H|L|L|L|
|n|L|L|H|H|H|H|L|L|L|
|n+1|L|L|L|L|H|H|L|L|L|
|n+2|L|L|L|L|L|L|L|L|L|
|n+3|L|L|L|L|L|L|H|L|L|

The result is that the rising edge of the button press propagates through the flip-flops, and at T=4 a single 50 ns pulse is generated on the mode 3 enable line (M3_TCLK_EN):

![Edge detection](../../../../diagrams/timing/m2_m3-edge-detection/export/m2_m3-edge-detection.png)

### 3.2 External Oscillator Input

This input takes an external signal and uses it to allow one oscillator clock cycle per external clock cycle.  The input can be configured with or without 50 Ω termination, and it can be AC or DC coupled.  These functions are controlled by switches 3 & 4 in SW1 on the Oscillators sheet.  Closing switch 3 adds in the 50 Ω termination resistor.  This must be physically close to the connector on the board, with a relatively short path.

AC/DC coupling is controlled by switch 4.  AC coupling is provided by C16, with R13 & R16 providing a DC bias of 1.47 V to ensure that an AC coupled signal is centered within the hysteresis provided by the Schmitt trigger in U6.  When switch 4 is closed, the input signal bypasses C16, yielding DC coupling.  The bias resistors yield ~106 kΩ, which adds negligible load to any given source.

R15 provides overcurrent protection to U6.  D1 & D2 clamp overvoltage on the input, limiting the signal to between -0.3 V and +5.3 V.  The size of R15 is the limiting factor: at 1/4 W it can pass 15.8 mA, giving absolute min/max input values of -16 V/+21 V of sustained DC.  For AC coupled input signals greater than ~3.5 V p-p, the DC bias shifts from being set by the resistor divider to being set by the diode clamps as the amplitude increases.

The first inverter (U6A) provides hysteresis, allowing the input waveform to be other than a square wave.  There are two inverters in order to maintain the polarity of the input signal.

The input signal is then passed to a flip-flop network (U16) identical to the one described in section 3.1, which generates M2_TCLK_EN.

The limits of the input frequency depend on the waveform and coupling.  The upper design limit is around 2 MHz, while the lower limits are:

|Coupling|Waveform|Lower Frequency Limit|
|---|---|---|
|DC|Any|0.1 Hz<sup>1</sup>|
|AC<sup>2</sup>|Sine|0.1 Hz|
|AC|Square|1 Hz|

1. The DC signal must still cross U6A's input threshold voltage levels.
2. Assuming a 50% duty cycle; uneven duty cycles will impact the lower limit.
