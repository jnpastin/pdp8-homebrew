# Clock Generation

## 1. Purpose

There are three main functions defined on this sheet:

1. MCLK generation
2. TCLK mode selection
3. TCLK generation

Additionally, on SW1, switches 2 & 3 are used to control AC/DC coupling and termination on the external input.  Those are discussed in more detail in the [theory for that sheet](./05_external_oscillator_single_cycle_button_input.md).

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|PWR_ON_RST|In|Power-on reset, active high; forces full speed while asserted when SW1 switch 1 is open|
|M1_TCLK_EN|In|Enable signal for variable clock speed|
|M2_TCLK_EN|In|One-cycle pulse for each rising edge of the external input; mode 2 input of the mode multiplexer|
|M3_TCLK_EN|In|One-cycle pulse for each press of the button; mode 3 input of the mode multiplexer|
|MCLK_C_Y1|Out|MCLK (U7 Y1); clocks U14, U20 and U4A|
|MCLK_C_Y2|Out|MCLK (U7 Y2); clocks both synchronizers (U22, U23)|
|M2_DC_CPL_EN_A, M2_DC_CPL_EN_B|Passive|Either side of C10; SW1 switch 2 bridges them for DC coupling|
|M2_TERM_EN|Passive|External input side of SW1 switch 3; closing the switch connects the 50 Ω termination (R2)|
|TCLK|Out|System clock for the rest of the timing system|

## 3. Theory of Operation

### 3.1 MCLK Generation

The master clock is sourced from a 20MHz oscillator, Y1 (ACO-20.000MHZ-EK crystal oscillator).  Some versions of this oscillator have a tri-state control on pin 1; Y1 does not, so the pin is left unconnected.

The oscillator has a max load of 15pF, so it is run through a three level buffer tree in U7 (74ACT541 buffer).  Buffer 7 takes the input from the oscillator and feeds buffers 5 and 6 through MCLK_C_Y7.  Buffer 5 feeds buffers 0 through 2 through MCLK_C_Y5, and buffer 6 feeds buffers 3 and 4 through MCLK_C_Y6.  The goal is to keep the load on every output under 50pF.  The five outputs (MCLK_C_Y0 through MCLK_C_Y4) each have downstream chip loads of 20-30pF, which leaves headroom for trace length and other parasitics.

All five outputs sit at the same depth in the tree, so the skew between them is only the gate-to-gate variation within one package.  The flip-flops that produce TCLK, U4B (74F74 D flip-flop) and U5A (74F112 J-K flip-flop), and its AND gate, U6C (74ACT08 AND), all share one output, MCLK_C_Y0, so the TCLK pulse stays aligned with the enable that produced it.

### 3.2 TCLK Mode Selection

There are four modes that the clock can operate in:

0. Full speed - 20MHz
1. Variable speed - see the [Variable Frequency Oscillator](./04_variable_frequency_oscillator.md) doc
2. External input - see the [External Oscillator Input](./05_external_oscillator_single_cycle_button_input.md#32-external-oscillator-input) section of the linked doc
3. Single cycle - see the [Single Cycle Push Button](./05_external_oscillator_single_cycle_button_input.md#31-single-cycle-push-button) section of the linked doc

Additionally, the clock can be configured to run at full speed during the power-on reset regardless of the clock mode, or it can be configured to respect the mode determined by the switch position.  The purpose of this is to allow the ROM shadow copy to occur at full speed while still allowing the other inputs to be used for troubleshooting during bring-up.

#### 3.2.1 Mode Evaluation

Switches 4 & 5 on SW1 determine the mode that will be used to generate TCLK.  They form a two-bit value, with switch 4 being the MSB.

|Switch 4 (S1)|Switch 5 (S0)|Mode|
|---|---|---|
|Open|Open|0 - Full speed (20MHz)|
|Open|Closed|1 - Variable speed clock|
|Closed|Open|2 - External input|
|Closed|Closed|3 - Single cycle push button|

The switches are pulled down via R1 & R4 when open, closing them pulls the signals up to Vcc.  Those signals then pass through U9A & U9C (74HCT08 AND) where they are combined with the power-on reset signal (see section 3.2.2).

Those signals then pass through two D flip-flops each.  U10B & U10A (74ACT74 D flip-flop) handle the low bit signal, while U11B & U11A handle the high bit signal.  All four are clocked by MCLK.  The switches are asynchronous to MCLK, so a switch can change state right at a clock edge.  When that happens, the first flip-flop in each chain (U10B, U11B) can go metastable: its output may hover between logic levels or settle late.  The second flip-flop (U10A, U11A) gives the first a full MCLK period to settle before the value reaches the mux select lines of U8 (74ACT153 multiplexer).

A change on the select lines does not disturb a TCLK pulse that is already under way.  The mux output only feeds the D input of U4B, which samples it on the next rising edge of MCLK (see section 3.3).

![TCLK Mode Select Evaluation](../../../../diagrams/timing/tclk_enable_evaluation/export/tclk_enable_evaluation.png)

The two bits are synchronized separately, so a change to both switches can pass through an intermediate mode for one MCLK cycle (mode 2 on the way from mode 0 to mode 3 in the diagram above).  This is harmless: every TCLK pulse is still one whole MCLK pulse, so the worst case is one extra or one missing TCLK pulse while the switches are changed.

The mode 0 input of the mux (I0a) is tied to Vcc, so in full speed mode the enable is always high and TCLK is MCLK.  Note that the output enable for the A unit of the mux is tied low, so it is always outputting data.  Additionally, the B unit is not used, and is fully tied low.

#### 3.2.2 Power-on Reset Behavior

SW1 switch 1 selects this behavior.  When the switch is open, R3 pulls one input of U12A (74HCT00 NAND) up to Vcc; the other input is the PWR_ON_RST signal.  When both are high, U12A's output goes low, so U9A & U9C each see a low input and force the mode bits to 00 (full speed).  However, when the switch is closed, it pulls down the input to U12A, causing the output to go high.  That causes U9A & U9C to follow the mode defined on the mode select switches.

The forcing is applied before the synchronizing flip-flops, so both the assertion and the release of PWR_ON_RST reach the mux select lines through the same two flip-flops as a switch change.  The mode changes cleanly, in sync with MCLK, even though PWR_ON_RST is not synchronized to MCLK.

![Power-On Reset Mode Selection Behavior](../../../../diagrams/timing/power_on_reset_tclk_mode/export/power_on_reset_tclk_mode.png)

### 3.3 TCLK Generation

The mux selects one of the enable lines from their respective generation circuits linked above.  Each enable is a one-MCLK-cycle pulse for every TCLK pulse wanted.  Every enable is already registered on MCLK at its source (U4A for mode 1, U23 and U22 for modes 2 and 3), or tied high for mode 0.

The selected enable is then processed through two flip-flops.  The first is U4B, which re-registers the mux output on the rising edge of MCLK.  This gives the mux a full MCLK cycle of propagation time.  It also means that any glitch the mux produces while its select lines change never reaches the TCLK gate.  In this document, a glitch is any pulse shorter than intended: an enable pulse terminated early, or a brief spurious pulse on a line that should have stayed low.

The second is U5A.  With J driven by Q and K driven by /Q of U4B, it behaves as a D flip-flop triggered on the falling edge of MCLK.  Its output therefore only changes while MCLK is low, and is stable for the whole of every MCLK high period.  That means the AND gate can never pass a glitch: each TCLK pulse is either a whole MCLK pulse or nothing.  U5A was selected instead of a typical D flip-flop because of its negative edge triggering behavior.  Commonly available D flip-flops are all positive edge triggered.  They would necessitate the use of an inverter which would introduce a minor propagation delay and require another package.  U5B is required as a JK flip-flop elsewhere so it was a convenient choice.

The output of U5A is then ANDed with MCLK in U6C.  (U5B and U6A, the other sections of these packages, are drawn on the Power On Reset sheet; see [Power On Reset §3.2](12_power_on_reset.md#32-power-on-reset).)  This results in one MCLK pulse being generated and available to the system for every enable pulse.  Every TCLK high time is one MCLK high time (25ns); the low time depends on the mode.  TCLK therefore has a 50% duty cycle only at full speed; all other speeds have an asymmetrical duty cycle.  In every mode, each TCLK pulse begins two MCLK cycles after the corresponding enable appears at the mux output.

![TCLK Generation](../../../../diagrams/timing/tclk_generation/export/tclk_generation.png)

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U6C|
|[74ACT153](../../../common/datasheets/sn74act153.pdf)|Dual 4-Line to 1-Line Data Selector/Multiplexer|U8|
|[74ACT541](../../../common/datasheets/cd74act541.pdf)|Octal Buffer/Line Drivers, 3-State|U7|
|[74ACT74](../../../common/datasheets/sn74act74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops|U10A, U10B, U11A, U11B|
|[74F112](../../../common/datasheets/sn74f112.pdf)|Dual Negative-Edge-Triggered J-K Flip-Flop With Clear and Preset|U5A|
|[74F74](../../../common/datasheets/sn74f74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops With Clear and Preset|U4B|
|[74HCT00](../../../common/datasheets/sn74hct00.pdf)|Quadruple 2-Input Positive-NAND Gates|U12A|
|[74HCT08](../../../common/datasheets/sn74hct08.pdf)|Quadruple 2-Input Positive-AND Gates|U9A, U9C|
|[ACO-20.000MHZ-EK](../../../common/datasheets/aco-20.000mhz-ek.pdf)|Full Size DIP Low Voltage 5.0V Crystal Clock Oscillator|Y1|
