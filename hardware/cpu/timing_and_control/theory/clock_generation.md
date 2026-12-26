# Clock Generation

## 1. Purpose

There are three main functions defined on this sheet:

1. MCLK generation
2. TCLK mode selection
3. TCLK generation

Additionally, on SW1, switches 2 & 3 are used to control AC/DC coupling and termination on the external input.  Those are discussed in more detail in the [theory for that sheet](./external_oscillator_single_cycle_button_input.md).

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|PWR_ON_RST|In|Power-on reset, active high; forces full speed while asserted when SW1 switch 1 is open|
|M1_TCLK_EN|In|Enable signal for variable clock speed|
|M2_TCLK_EN|In|One-cycle pulse for each rising edge of the external input; mode 2 input of the mode multiplexer|
|M3_TCLK_EN|In|One-cycle pulse for each press of the button; mode 3 input of the mode multiplexer|
|MCLK_C_Y1|Out|MCLK (U25 Y1); clocks U21, U24 and U8A|
|MCLK_C_Y2|Out|MCLK (U25 Y2); clocks both synchronizers (U15, U16)|
|M2_DC_CPL_EN_A, M2_DC_CPL_EN_B|Passive|Either side of C11; SW1 switch 2 bridges them for DC coupling|
|M2_TERM_EN|Passive|External input side of SW1 switch 3; closing the switch connects the 50 Ω termination (R3)|
|TCLK|Out|System clock for the rest of the timing system|

## 3. Theory of Operation

### 3.1 MCLK Generation

The master clock is sourced from a 20MHz oscillator (Y1).  Some versions of this oscillator have a tri-state control on pin 1; Y1 does not, so the pin is left unconnected.

The oscillator has a max load of 15pF, so it is run through a three level buffer tree in U25 (74ACT541 - octal buffer).  Buffer 7 takes the input from the oscillator and feeds buffers 5 and 6 through MCLK_C_Y7.  Buffer 5 feeds buffers 0 through 2 through MCLK_C_Y5, and buffer 6 feeds buffers 3 and 4 through MCLK_C_Y6.  The goal is to keep the load on every output under 50pF.  The five outputs (MCLK_C_Y0 through MCLK_C_Y4) each have downstream chip loads of 20-30pF, which leaves headroom for trace length and other parasitics.

All five outputs sit at the same depth in the tree, so the skew between them is only the gate-to-gate variation within one package.  The flip-flops and the AND gate that produce TCLK (U8B, U3A and U1C) all share one output, MCLK_C_Y0, so the TCLK pulse stays aligned with the enable that produced it.

### 3.2 TCLK Mode Selection

There are four modes that the clock can operate in:

0. Full speed - 20MHz
1. Variable speed - see the [Variable Frequency Oscillator](./variable_frequency_oscillator.md) doc
2. External input - see the [External Oscillator Input](./external_oscillator_single_cycle_button_input.md#32-external-oscillator-input) section of the linked doc
3. Single cycle - see the [Single Cycle Push Button](./external_oscillator_single_cycle_button_input.md#31-single-cycle-push-button) section of the linked doc

Additionally, the clock can be configured to run at full speed during the power-on reset regardless of the clock mode, or it can be configured to respect the mode determined by the switch position.  The purpose of this is to allow the ROM shadow copy to occur at full speed while still allowing the other inputs to be used for troubleshooting during bring-up.

#### 3.2.1 Mode Evaluation

Switches 4 & 5 on SW1 determine the mode that will be used to generate TCLK.  They form a two-bit value, with switch 4 being the MSB.

|Switch 4 (S1)|Switch 5 (S0)|Mode|
|---|---|---|
|Open|Open|0 - Full speed (20MHz)|
|Open|Closed|1 - Variable speed clock|
|Closed|Open|2 - External input|
|Closed|Closed|3 - Single cycle push button|

The switches are pulled down via R2 & R4 when open, closing them pulls the signals up to Vcc.  Those signals then pass through U5A & U5C (74HCT08 - Quad AND gates) where they are combined with the power-on reset signal (see section 3.2.2).

Those signals then pass through two D flip-flops each.  U12B & U12A (74ACT74 - Dual D Flip-Flops) handle the low bit signal, while U13B & U13A handle the high bit signal.  All four are clocked by MCLK.  The switches are asynchronous to MCLK, so a switch can change state right at a clock edge.  When that happens, the first flip-flop in each chain (U12B, U13B) can go metastable: its output may hover between logic levels or settle late.  The second flip-flop (U12A, U13A) gives the first a full MCLK period to settle before the value reaches the mux select lines of U11 (74ACT153 - Dual 4:1 Multiplexer).

A change on the select lines does not disturb a TCLK pulse that is already under way.  The mux output only feeds the D input of U8B, which samples it on the next rising edge of MCLK (see section 3.3).

![TCLK Mode Select Evaluation](../../../../diagrams/timing/tclk_enable_evaluation/export/tclk_enable_evaluation.png)

The two bits are synchronized separately, so a change to both switches can pass through an intermediate mode for one MCLK cycle (mode 2 on the way from mode 0 to mode 3 in the diagram above).  This is harmless: every TCLK pulse is still one whole MCLK pulse, so the worst case is one extra or one missing TCLK pulse while the switches are changed.

The mode 0 input of the mux (I0a) is tied to Vcc, so in full speed mode the enable is always high and TCLK is MCLK.  Note that the output enable for the A unit of the mux is tied low, so it is always outputting data.  Additionally, the B unit is not used, and is fully tied low.

#### 3.2.2 Power-on Reset Behavior

SW1 switch 1 selects this behavior.  When the switch is open, R1 pulls one input of U14A (74HCT00 - Quad NAND gate) up to Vcc; the other input is the PWR_ON_RST signal.  When both are high, U14A's output goes low, so U5A & U5C each see a low input and force the mode bits to 00 (full speed).  However, when the switch is closed, it pulls down the input to U14A, causing the output to go high.  That causes U5A & U5C to follow the mode defined on the mode select switches.

The forcing is applied before the synchronizing flip-flops, so both the assertion and the release of PWR_ON_RST reach the mux select lines through the same two flip-flops as a switch change.  The mode changes cleanly, in sync with MCLK, even though PWR_ON_RST is not synchronized to MCLK.

![Power-On Reset Mode Selection Behavior](../../../../diagrams/timing/power_on_reset_tclk_mode/export/power_on_reset_tclk_mode.png)

### 3.3 TCLK Generation

The mux selects one of the enable lines from their respective generation circuits linked above.  Each enable is a one-MCLK-cycle pulse for every TCLK pulse wanted.  Every enable is already registered on MCLK at its source (U8A for mode 1, U16 and U15 for modes 2 and 3), or tied high for mode 0.

The selected enable is then processed through two flip-flops.  The first is U8B (74F74 - Dual D Flip-Flops), which re-registers the mux output on the rising edge of MCLK.  This gives the mux a full MCLK cycle of propagation time.  It also means that any glitch the mux produces while its select lines change never reaches the TCLK gate.  In this document, a glitch is any pulse shorter than intended: an enable pulse terminated early, or a brief spurious pulse on a line that should have stayed low.

The second is U3A (74F112 - Dual Negative Edge Triggered JK Flip-Flops).  With J driven by Q and K driven by /Q of U8B, it behaves as a D flip-flop triggered on the falling edge of MCLK.  Its output therefore only changes while MCLK is low, and is stable for the whole of every MCLK high period.  That means the AND gate can never pass a glitch: each TCLK pulse is either a whole MCLK pulse or nothing.

The output of U3A is then ANDed with MCLK in U1C (74ACT08 - Quad AND gate).  This results in one MCLK pulse being generated and available to the system for every enable pulse.  Every TCLK high time is one MCLK high time (25ns); the low time depends on the mode.  TCLK therefore has a 50% duty cycle only at full speed; all other speeds have an asymmetrical duty cycle.  In every mode, each TCLK pulse begins two MCLK cycles after the corresponding enable appears at the mux output.

![TCLK Generation](../../../../diagrams/timing/tclk_generation/export/tclk_generation.png)
