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

This circuit is designed around comparator U18A (LM393 - Dual comparator).  The inverting input is connected to the cathode of U17 (TLV431B - Low Voltage Shunt Regulator).  The specific part was chosen over the typical TL431 for two reasons.  First, the TLV431 begins to operate at a lower voltage, providing input to the comparator earlier in power-up.  Second, the 'B' variant has a 0.5% tolerance, this allows for precise tuning of rise and fall thresholds.

The reference pin of U17 is connected to the cathode in order to provide an output voltage of 1.24V.  R20 provides cathode current required by the device.  The data sheet provides a recommendation of a minimum of 0.1mA and a maximum of 15mA.  R20 is sized to provide 1.24mA at the minimum reference voltage and 5mA at full voltage, both well within the spec.

A trimmable divider network comprised of R18, R21, and RV1 allow the non-inverting input to be tuned to match the 1.24V at the target rail voltage.  The non-inverting input to U18A is connected between R18 and R21.  R26 provides hysteresis via positive feedback.

#### 3.1.1 Derivation

The target is for the supervisor to indicate when the +5V goes above 4.875V as healthy, and when it dips below 4.75V as unhealthy.  In order to achieve this, RV1 should be tuned to ~1.415kΩ based on the logic below.

##### 3.1.1.1 Low Voltage Recovery

When the +5V rail is low, the U18A pulls the output node down to ground.  This has the effect of putting R26 in parallel with R21+RV1 for the voltage divider calculation.  The bottom of the divider then becomes ~34.11KΩ, while the top of the divider remains at 100kΩ.  At that point, the standard voltage divider equation can be used to determine the input voltage that results in an output of 1.24V.  The result of the calculations is 4.875V.  

In plain words, when the voltage is low, the comparator will indicate such until it recovers to above 4.875V

##### 3.1.1.2 Voltage Droop

When the +5V rail is high, U18A no longer pulls the output to ground.  Instead the output is pulled up via R23+R28.  This means that the bottom of the divider is R21+RV1 or 34.415kΩ.  However, the top of the divider now has R18 in parallel with the series combination of R26+R23+R28, yielding an equivalent resistance of 97.506KΩ.  Using the voltage divider equation again, the input voltage that results in an output voltage of 1.24V is 4.753V.

When the voltage is high, the comparator will indicate such until it falls below 4.753V

### 3.2 Time Delay

The circuit provides a delay after the voltage levels recover that is long enough for components to begin operating normally.  This is of particular concern for Y1, it takes ~10ms after receiving Vcc before it is oscillating in the expected manner.  The design is such that there is a significantly larger delay when responding to a power recovery event than when responding to a power loss event.  U6C (74ACT14 - Hex Smitt Trigger Inverter) is used to drive the output sufficiently for downstream circuitry.

#### 3.2.1 Time Delay Sense

The RC network formed around C25 charges and discharges by following the output of U18A.  This is fed to the inverting input to comparator U18B.  The non-inverting input is kept around 2.5V with the divider formed by R24 & R25.  Hysteresis is provided by R27

#### 3.2.2 Low Voltage Recovery

When the voltage recovers enough that the comparator U18A is no longer pulling its output to ground, the output is pulled up via R28. Diode D3 is reverse biased and does not conduct.  That means that capacitor C25 charges through R22.  At power-on, when recovering from 0V, that takes ~230ms to charge to the 2.5V threshold.  When recovering from a sagging power supply, C25 has only discharged to about 0.6V due to the drop across D3.  As a result it recovers in approximately 185ms.

#### 3.2.3 Voltage Droop

When voltage drops on the +5V rail, and U18A starts pulling the output to ground, C25 discharges through D3 and R23.  R23 is sized to keep the discharge current within the capabilities of U18.  With that resistor, and the drop from D3, the voltage of that node crosses the 2.5V threshold in ~0.15ms.  This results in a fast response to undervolt situations.