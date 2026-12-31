# Power On Reset

## 1. Purpose

This sheet holds the machine in reset while the +5V rail is unhealthy, and for long enough after it recovers for the rest of the system to start reliably. Only the +5V rail is monitored at this point. Other rails may be added as they become critical to the operation of the system.

It has three blocks:

1. **Supply supervisor:** detects the rail rising above 4.875V on power-up, and falling below 4.753V in a sag or brown-out. After the rail recovers, a delay of ~230ms gives the MCLK oscillator (Y1) time to start. The oscillator's datasheet does not specify a startup time; the manufacturer gave 10ms as the maximum when asked. Only the minimum delay matters, so it is set generously, which also gives other components time to stabilize.
2. **Power on reset:** sets PWR_ON_RST as soon as the rail falls below the threshold, without waiting for the delay, and holds it until the ROM shadow copy is complete. It is released on a clock edge.
3. **Reset synchronizer:** raises SUPV_RST_SYNC, synchronized to TCLK, once the delay has expired.

## 2. Interface

|Signal|Direction|Description|
|---|---|---|
|TCLK_A_Y1|In|TCLK; clocks the reset synchronizer, and, inverted, the power on reset flip-flop|
|SUPV_RST_SYNC|Out|Goes high, synchronized to TCLK, once the rail is healthy and the delay has expired|
|PWR_ON_RST|Out|High from the moment the rail fails until the ROM shadow copy is complete; released on a clock edge|
|ROM_CPY_DONE|In|High when the ROM shadow copy has completed|

## 3. Theory of Operation

### 3.1 Supply Supervisor

The supervisor has two parts:

1. Power supply level detection (3.1.1)
2. Time delay (3.1.2)

#### 3.1.1 Power Supply Level Detection

This circuit is designed around U49A (LM393 comparator). The inverting input is connected to the cathode of U50 (TLV431B shunt regulator). This part was chosen over the typical TL431 for two reasons. First, the TLV431 begins to operate at a lower voltage, providing input to the comparator earlier in power-up. Second, the 'B' variant has a 0.5% tolerance, which allows precise tuning of the rising and falling thresholds.

The reference pin of U50 is connected to the cathode in order to provide an output voltage of 1.24V. R29 provides the cathode current required by the device. The datasheet recommends a minimum of 0.1mA and a maximum of 15mA. R29 carries the difference between the rail and the 1.24V reference, (5 − 1.24) / 1kΩ = 3.76mA at 5V. The current reaches the 0.1mA minimum once the rail exceeds ~1.34V, so U50 is in spec from early in power-up, and stays well under the maximum.

A trimmable divider made up of R20, R21, and RV1 allows the non-inverting input to be tuned to match the 1.24V at the target rail voltage. The non-inverting input of U49A is connected between R20 and R21. R26 provides hysteresis through positive feedback.

C26 filters noise on the non-inverting input. With the ~25.6kΩ Thevenin resistance of the divider it forms a time constant of ~26µs, which removes the nanosecond switching spikes on the rail. It is kept small because R26's feedback must also charge it: a larger value would delay the hysteresis taking effect after U49A switches, allowing U49A to chatter while the rail moves slowly through a threshold, and would add to the time taken to detect a droop.

##### 3.1.1.1 Thresholds

The target is for the supervisor to report the rail as healthy when it rises above 4.875V, and as unhealthy when it falls below 4.75V. To achieve this, RV1 is tuned to ~1.415kΩ, as follows.

**Rising threshold.** While the rail is low, U49A pulls its output to ground. This puts R26 in parallel with R21 + RV1, so the bottom of the divider becomes ~34.11kΩ, while the top remains R20, 100kΩ. The standard voltage divider equation gives the rail voltage at which the divider output reaches 1.24V: 4.875V. While the rail is low, the comparator reports it as low until it recovers above 4.875V.

**Falling threshold.** While the rail is high, U49A no longer pulls its output to ground, and the output is pulled up through R28 + R22. The bottom of the divider is R21 + RV1, 34.415kΩ. The top is now R20 in parallel with R26 + R28 + R22, 97.506kΩ. The voltage divider equation gives a rail voltage of 4.753V. While the rail is high, the comparator reports it as high until it falls below 4.753V.

#### 3.1.2 Time Delay

The time delay holds the reset for long enough after the rail recovers for components to begin operating normally. This is of particular concern for Y1, which takes up to 10ms after receiving Vcc to oscillate as expected. The reset asserts within ~0.5ms of a droop, but releases only ~230ms after the rail recovers.

##### 3.1.2.1 Delay Comparator

The RC network formed around C27 charges and discharges by following the output of U49A. C27 feeds the inverting input of comparator U49B. The non-inverting input is held at about 2.5V by the divider formed by R19 and R23, and R24 provides hysteresis. While C27 is charging (U49B's output pulled high by R25), R24 is effectively in parallel with R19, and the threshold is 2.508V. Once U49B pulls its output low, R24 is in parallel with R23, and the threshold drops to 2.492V. Both the threshold divider and the charging of C27 are fed from the +5V rail, so the delay is largely independent of the exact rail voltage.

U2C (74ACT14 Schmitt-trigger inverter) squares up U49B's slow output edge and inverts it to produce /SUPV_RST, which is low while the reset is held. /SUPV_RST is used only by the reset synchronizer (3.3).

##### 3.1.2.2 Response to a Droop

When the +5V rail drops and U49A starts pulling its output to ground, C27 discharges through D3 (1N4148 diode) and R28, with a time constant of τd = R28 × C27 = 0.27ms. R28 limits the discharge current to (5 − 0.6) / 270 ≈ 16mA, below the LM393's 20mA absolute maximum output current. With that resistor and the drop across D3, C27 typically crosses the 2.5V threshold in 0.27ms × ln((5 − 0.6) / (2.5 − 0.6)) ≈ 0.23ms.

The LM393's sink current is only guaranteed to be 6mA, and above that its output limits the current on its own. About 0.5mA of that comes through R22, leaving ~5.5mA for C27. On a part that sinks only the guaranteed minimum, C27 discharges at that constant current, and the threshold is crossed in 1µF × 2.5V / 5.5mA ≈ 0.45ms. Adding the ~26µs of C26, the worst-case time from the rail crossing the trip point to /SUPV_RST asserting is ~0.48ms. This sets the bulk capacitance each card carries ([Card Construction](../../../../docs/10-physical-design/03-card-construction.md)).

C27 does not discharge all the way to 0V. Its floor is set by two things:

1. The cathode of D3 is not at ground. With U49A's output low, R22 and R28 form a divider from +5V: 5V × 270 / (10k + 270) ≈ 0.13V. Adding U49A's own output low voltage while sinking ~0.5mA puts the cathode at ~0.15V.
2. R27 continues to feed current into C27 from +5V, and the only path out is through D3. At steady state that current is (5 − 0.6) / 330k ≈ 13µA. At such a low current the forward drop of D3 is only ~0.45V, well below its drop at the milliamp currents seen early in the discharge.

Together these put the floor at ~0.15V + 0.45V ≈ 0.6V. Near the floor the discharge is slower than τd predicts, because as the current falls, the resistance of D3 grows larger than R28.

##### 3.1.2.3 Delay After Recovery

When the rail recovers and U49A stops pulling its output to ground, the output is pulled up through R22. D3 is reverse biased and does not conduct, so C27 charges through R27, with a time constant of τc = R27 × C27 = 330ms. The time to charge from a starting voltage V<sub>start</sub> to the ≈2.5V threshold is:

t<sub>delay</sub> = τc × ln((5 − V<sub>start</sub>) / (5 − 2.5))

At power-on C27 starts from 0V, which gives 330ms × ln(5 / 2.5) ≈ 230ms.

When recovering from a sag, the starting voltage depends on how long the sag lasted. C27 discharges toward its ~0.6V floor (3.1.2.2) with time constant τd, so after a sag of length t<sub>sag</sub>:

V<sub>start</sub> = 0.6 + (5 − 0.6) × e<sup>−t<sub>sag</sub> / τd</sup>

|Sag length|C27 at end of sag|Delay after recovery|
|---|---|---|
|0.84 τd (0.23ms), just trips|2.5V|~2ms|
|1 τd (0.27ms)|2.22V|35ms|
|2 τd (0.54ms)|1.20V|139ms|
|3 τd (0.81ms)|0.82V|170ms|
|5 τd (1.35ms)|0.63V|184ms|
|Fully discharged|0.6V|187ms|

A sag that only just reaches the U49B threshold produces a short reset: C27 only has to climb back across the 16mV of hysteresis, which takes ~2ms. A sag lasting longer than about 1.4ms gets close to the full recovery delay. These times are measured from when U49A switches. They assume a typical LM393 sinking the full current R28 allows, and ignore the ~26µs added by C26 at the input of U49A and the small current R27 supplies during discharge.

### 3.2 Power On Reset

U5B (74F112 J-K flip-flop) sets PWR_ON_RST through its asynchronous preset pin. The pin is active low, so U5B is set when U49A pulls its output to ground. PWR_ON_RST therefore asserts as soon as the rail fails, ahead of the delay, to signal that the system is not ready to run. Because the preset is asynchronous, Y1 does not need to be running.

The preset is driven by U6A (74ACT08 AND), with both inputs tied to the output of U49A, so that it acts as a non-inverting buffer. A buffer is needed because the F112's preset input sources up to 3mA when held low, while U6A's input draws ~1µA. Connected directly to U49A's output, the preset would take half of the LM393's guaranteed 6mA sink current and slow the droop response (3.1.2.2). U6A takes its input ahead of R28 and D3 to keep both edges fast: the junction beyond R28 follows C27 down through D3 during a sag, so it would cross U6A's threshold slowly, and only after /SUPV_RST had asserted. Connected to that junction directly, the preset's 3mA through R28 would also raise the pin above the 0.8V low-level limit.

The J input is tied low, and the K input is connected to ROM_CPY_DONE. Before that signal goes high, J = 0 and K = 0, so the flip-flop holds the value set by the preset. When ROM_CPY_DONE is high, J = 0 and K = 1, so the flip-flop clears on the next clock edge. This brings the system out of reset aligned with a clock edge. U5B is negative edge triggered, so its clock is TCLK inverted by U2D, and it changes on TCLK's rising edge. U2D delays the clock by up to 13.2ns.

### 3.3 Reset Synchronizer

While C27 is below the U49B threshold, U49B's output is pulled high by R25, so /SUPV_RST is low: the system is still waiting for the rail to stabilize and the delay to expire, and components cannot be relied on to operate correctly. /SUPV_RST holds both U48A and U48B (74ACT74 D flip-flops) reset through their asynchronous reset inputs. Once the rail has crossed the healthy threshold and C27 has charged past the threshold, U49B pulls its output to ground, and U2C raises /SUPV_RST, releasing both flip-flops.

U48A and U48B form a two-rank synchronizer. U48A has D tied to +5V, so its Q goes high at the first TCLK edge after /SUPV_RST goes high. That edge is asynchronous to /SUPV_RST, so U48A may go metastable; U48B samples it one TCLK period later, giving it a full period to settle. U48B's output, SUPV_RST_SYNC, indicates that operations may start. It is used by the shadow copy control, which it holds reset until it goes high, and by the debug mux. It is not used by the machine during runtime.

## 4. Parts

Each package used on this sheet, with its datasheet title. References lists only the units drawn on this sheet. The packages' other units are drawn on other sheets.

|Part|Datasheet Title|References|
|---|---|---|
|[1N4148](../../../common/datasheets/1n4148_1n4448.pdf)|High-Speed Diodes|D3|
|[74ACT08](../../../common/datasheets/cd74act08.pdf)|Quadruple 2-Input Positive-AND Gates|U6A|
|[74ACT14](../../../common/datasheets/cd74act14.pdf)|Hex Schmitt-Trigger Inverter|U2C, U2D|
|[74ACT74](../../../common/datasheets/sn74act74.pdf)|Dual Positive-Edge-Triggered D-Type Flip-Flops|U48A, U48B|
|[74F112](../../../common/datasheets/sn74f112.pdf)|Dual Negative-Edge-Triggered J-K Flip-Flop With Clear and Preset|U5B|
|[LM393](../../../common/datasheets/lm393.pdf)|Dual Comparators|U49A, U49B|
|[TLV431B](../../../common/datasheets/tlv431b.pdf)|Low-Voltage Adjustable Precision Shunt Regulator|U50|
