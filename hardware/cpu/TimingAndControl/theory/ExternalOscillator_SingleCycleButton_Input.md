# External Oscillator & Single Cycle Button Inputs

## 1.0 Purpose

This sheet contains two independent blocks.  Both implementations provide the interface and input signal conditioning for TCLK modes, specifically the Single Cycle button, and the External Oscillator inputs.  

## 2.0 Theory of Operation

### 2.1 Single Cycle Push Button

The goal of this input is to allow one oscillator clock cycle for each press of the button.  An SPDT pushbutton is the physical input, with both the NO and NC contacts pulled up to Vcc.  U4B is an SR latch that is used to debounce the signal from the button.  By having the NC contact connected to the reset line and the NO contact connected to the set line, the latch will set on push and reset on release.  

The signal is then passed through a series of four D flip-flops provided by U15.  This allows the signal to be edge detected and synchronized to the 20MHz oscillator, the flip-flops are all clocked by the 20MHz oscillator.

|FF|D Input|Purpose|
|---|---|---|
|0|Debounced button signal|First synchronizer stage, it may go metastable|
|1|FF0-Q|Second stage, at this point the signal is "clean"|
|2|FF1-Q|Second stage delayed by one cycle, used for edge detection|
|3|FF1-Q AND FF2-$\overline{\text{Q}}$|High for exactly one cycle after each rising edge|

The AND of FF1-Q AND FF2-$\overline{\text{Q}}$ is what does the edge detection and limits to one pulse:

|T|Input Signal|D0|Q0|D1|Q1|D2|$\overline{\text{Q2}}$|D3|Q3|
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

The result is that the rising edge of the button press propagates through the flip-flops and at T=4 a single 50ns pulse will be generated on the mode 3 enable line (M3_TCLK_EN).

### 2.2 External Oscillator Input

This input takes an external signal and uses that to allow one oscillator clock cycle per external clock cycle.  The input can be configured with or without 50Ω termination, it can also be AC or DC coupled. These functions are controlled by switches 3 & 4 in SW1 on the Oscillators sheet.  Closing switch 3 adds in the 50Ω termination resistor.  This must be physically close to the connector on the board and a relatively short path.

AC/DC coupling is controlled by switch 4.  AC coupling is provided by C16, with R13 & R16 providing a DC bias of 1.47V to ensure that an AC coupled signal is centered within the hysteresis provided by the Schmitt trigger in U6.  When switch 4 is closed, the input signal bypasses C16, yielding DC coupling.  The bias resistors yield ~106kΩ, which will add negligible load to any given source.  

R15 provides overcurrent protection to U6.  D1 & D2 provide clamps to handle over voltage on the input, they limit the signal to between -0.3V and +5.3V.  The size of R15 is the limiting factor, at 1/4W it can pass 15.8mA yielding absolute min/max input values to -16V/+21V of sustained DC.  The DC bias of AC coupled input signals greater than ~3.5V p-p will shift to being dominated by the diode clamps rather than the resistor divider as the amplitude increases.

The first inverter (U6A) provides hysteresis, allowing the input waveform to be other than a square wave.  There are two inverters in order to maintain the polarity of the input signal.

The input signal is then passed to a similar flip-flop network as described in section 2.1

The limits of the input frequency depend on the waveform and coupling.  The upper design limit is around 2MHz while the lower limits are:

|Coupling|Waveform|Lower Frequency Limit|
|---|---|---|
|DC|Any|0.1Hz<sup>1</sup>|
|AC<sup>2</sup>|Sine|0.1Hz|
|AC|Square|1Hz|

1. The DC signal must still cross U6A's input threshold voltage levels
2. Assuming a 50% duty cycle, uneven duty cycles will impact the lower limit.
