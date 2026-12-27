# Power Supply Supervisor

## 1. Purpose

The supply supervisor is responsible for monitoring the state of the power supply rail(s).  At this point, only the +5V rail is monitored.  In the future, other rails may be added as they become critical to the operation of the system.  

This circuit detects when the +5V rail has come up to operating voltage on initial power-up.  It also can detect and respond to sags in the rail from heavy loading or brown-out conditions.  After the rail reaches critical voltage, there is a delay circuit that provides sufficient time for the MCLK oscillator (Y1) to begin to operate properly.  While the datasheet for the oscillator does not specify a startup time, an inquiry to the manufacturer provided a 10ms maximum time.  Given the lack of criticality on the upper bound of the delay, a generous margin was designed for.  This provides for an opportunity for other components to stabilize as well.

## 2. Interface

|Signal|Direction|Description|
|---|---|---
|/SUPV_RST|Out|Indicates that the power supply is stable|

## 3. Theory of Operation

This circuit has two main blocks:

1. Power supply level detection
2. Power on delay

### 3.1 Power Supply Level Detection

This circuit is designed around comparator U49A (LM393 - Dual comparator).  The inverting input is connected to the cathode of U50 (TLV431B - Low Voltage Shunt Regulator).  The specific part was chosen over the typical TL431 for two reasons.  First, the TLV431 begins to operate at a lower voltage, providing input to the comparator earlier in power-up.  Second, the 'B' variant has a 0.5% tolerance, this allows for precise tuning of rise and fall thresholds.

The reference pin of U50 is connected to the cathode in order to provide an output voltage of 1.24V.  R29 provides cathode current required by the device.  The data sheet provides a recommendation of a minimum of 0.1mA and a maximum of 15mA.  R29 is sized to provide 1.24mA at the minimum reference voltage and 5mA at full voltage, both well within the spec.

A trimmable divider network comprised of R20, R21, and RV1 allow the non-inverting input to be tuned to match the 1.24V at the target rail voltage.  The non-inverting input to U49A is connected between R20 and R21.  R26 provides hysteresis via positive feedback.

C26 filters noise on the non-inverting input.  With the ~25.6kΩ Thevenin resistance of the divider it forms a time constant of ~26µs, which removes the nanosecond switching spikes on the rail.  It is kept small because R26's feedback must also charge it: a larger value would delay the hysteresis taking effect after U49A switches, allowing U49A to chatter while the rail moves slowly through a threshold, and would add to the time taken to detect a droop.

#### 3.1.1 Derivation

The target is for the supervisor to indicate when the +5V goes above 4.875V as healthy, and when it dips below 4.75V as unhealthy.  In order to achieve this, RV1 should be tuned to ~1.415kΩ based on the logic below.

##### 3.1.1.1 Low Voltage Recovery

When the +5V rail is low, the U49A pulls the output node down to ground.  This has the effect of putting R26 in parallel with R21+RV1 for the voltage divider calculation.  The bottom of the divider then becomes ~34.11KΩ, while the top of the divider remains at 100kΩ.  At that point, the standard voltage divider equation can be used to determine the input voltage that results in an output of 1.24V.  The result of the calculations is 4.875V.  

In plain words, when the voltage is low, the comparator will indicate such until it recovers to above 4.875V

##### 3.1.1.2 Voltage Droop

When the +5V rail is high, U49A no longer pulls the output to ground.  Instead the output is pulled up via R28+R22.  This means that the bottom of the divider is R21+RV1 or 34.415kΩ.  However, the top of the divider now has R20 in parallel with the series combination of R26+R28+R22, yielding an equivalent resistance of 97.506KΩ.  Using the voltage divider equation again, the input voltage that results in an output voltage of 1.24V is 4.753V.

When the voltage is high, the comparator will indicate such until it falls below 4.753V

### 3.2 Time Delay

The circuit provides a delay after the voltage levels recover that is long enough for components to begin operating normally.  This is of particular concern for Y1, it takes ~10ms after receiving Vcc before it is oscillating in the expected manner.  The design is such that there is a significantly larger delay when responding to a power recovery event than when responding to a power loss event.  U2C (74ACT14 - Hex Smitt Trigger Inverter) is used to drive the output sufficiently for downstream circuitry.

#### 3.2.1 Time Delay Sense

The RC network formed around C27 charges and discharges by following the output of U49A.  This is fed to the inverting input to comparator U49B.  The non-inverting input is kept around 2.5V with the divider formed by R19 & R23.  Hysteresis is provided by R24.  While C27 is charging (U49B output pulled high by R25), R24 is effectively in parallel with R19, and the threshold is 2.508V.  Once U49B pulls its output low, R24 is in parallel with R23, and the threshold drops to 2.492V.  Both the threshold divider and the charging of C27 are fed from the +5V rail, so the delay is largely independent of the exact rail voltage.

#### 3.2.2 Low Voltage Recovery

When the voltage recovers enough that the comparator U49A is no longer pulling its output to ground, the output is pulled up via R22. Diode D3 is reverse biased and does not conduct.  That means that capacitor C27 charges through R27, with a time constant of τc = R27 × C27 = 330ms.  The time to charge from a starting voltage V<sub>start</sub> to the threshold is:

t<sub>hold</sub> = τc × ln((5 − V<sub>start</sub>) / (5 − 2.5))

At power-on C27 starts from 0V, which gives 330ms × ln(5 / 2.5) ≈ 230ms.

When recovering from a sag, the starting voltage depends on how long the sag lasted.  C27 discharges toward its floor of ~0.6V (see 3.2.3) with a time constant of τd = R28 × C27 = 0.27ms, so after a sag of length t<sub>sag</sub>:

V<sub>start</sub> = 0.6 + (5 − 0.6) × e<sup>−t<sub>sag</sub> / τd</sup>

|Sag length|C27 at end of sag|Delay after recovery|
|---|---|---|
|0.84 τd (0.23ms), just trips|2.5V|~2ms|
|1 τd (0.27ms)|2.22V|35ms|
|2 τd (0.54ms)|1.20V|139ms|
|3 τd (0.81ms)|0.82V|170ms|
|5 τd (1.35ms)|0.63V|184ms|
|Fully discharged|0.6V|187ms|

A sag that only just reaches the U49B threshold produces a short reset: C27 only has to climb back across the 16mV of hysteresis, which takes ~2ms.  A sag lasting longer than about 1.4ms gets close to the full recovery delay.  These times are measured from when U49A switches; they assume a typical LM393 sinking the full current R28 allows, and ignore the ~26µs added by C26 at the input of U49A and the small current R27 supplies during discharge.

#### 3.2.3 Voltage Droop

When voltage drops on the +5V rail, and U49A starts pulling the output to ground, C27 discharges through D3 and R28.  R28 limits the discharge current to (5 − 0.6) / 270 ≈ 16mA, below the LM393's 20mA absolute maximum output current.  With that resistor, and the drop from D3, the voltage of that node typically crosses the 2.5V threshold in 0.27ms × ln((5 − 0.6) / (2.5 − 0.6)) ≈ 0.23ms.

The LM393's sink current is only guaranteed to be 6mA, and above that its output limits the current on its own.  On a part that sinks only the guaranteed minimum, C27 discharges at a constant 6mA, and the threshold is crossed in 1µF × 2.5V / 6mA ≈ 0.42ms.  Adding the ~26µs of C26, the worst-case time from the rail crossing the trip point to /SUPV_RST asserting is ~0.45ms.  This sets the bulk capacitance each card carries ([Card Construction](../../../../docs/10-physical-design/03-card-construction.md)).

C27 does not discharge all the way to 0V.  Its floor is set by two things:

1. The cathode of D3 is not at ground.  With U49A's output low, R22 and R28 form a divider from +5V: 5V × 270 / (10k + 270) ≈ 0.13V.  Adding U49A's own output low voltage while sinking ~0.5mA puts the cathode at ~0.15V.
2. R27 continues to feed current into C27 from +5V, and the only path out is through D3.  At steady state that current is (5 − 0.6) / 330k ≈ 13µA.  At such a low current the forward drop of D3 is only ~0.45V, well below its drop at the milliamp currents seen early in the discharge.

Together these put the floor at ~0.15V + 0.45V ≈ 0.6V.  Near the floor the discharge is slower than τd predicts, because as the current falls, the resistance of D3 grows larger than R28.
