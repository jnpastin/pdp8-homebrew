# Shadow Copy

## 1. Purpose

Defines how the control store and the timing ROM are loaded into their shadow SRAMs during the power-on reset, how the SRAMs are protected afterward, and the validation mode used to check the copy.

This document establishes:

- how the copy addresses the EEPROMs and SRAMs, and how the SRAMs' addresses change over to the run-time address formation
- the timing requirements of each address of the copy
- the output enables and write strobe, and the change of driver on the shared data pins
- how the copy ends and releases the power-on reset
- validation mode
- the state of the devices while the machine runs

The devices themselves are listed in [Control Store Organization §8](./08-control-store-organization.md#8-device-summary). The circuit is described in the timing and control card's theory of operation ([`hardware/cpu/timing_and_control/theory/`](../../hardware/cpu/timing_and_control/theory/README.md)).

### 1.1 Terms

| Term | Meaning |
|---|---|
| pair | one EEPROM and the shadow SRAM loaded from it. There are eight pairs: the mapping ROM, the five datapath-slice devices, the sequencer slice, and the timing ROM |
| address domain | a set of SRAMs that share one run-time address: the timing ROM, the mapping ROM, the sequencer slice, and the datapath slice (five SRAMs) |
| copy counter | the 16-bit counter that addresses the copy. Bits 14–0 are the copy address; bit 15 is the pass bit |
| address cycle | the 8 TCLK periods spent on one copy address |
| copy pass | the 32,768 address cycles in which the pass bit is 0: each EEPROM drives its SRAM's data pins and the SRAM is written |
| read-back pass | the 32,768 address cycles in which the pass bit is 1, in validation mode only: the SRAMs drive their data pins and nothing is written |
| validation mode | the mode, selected by a switch, in which the copy repeats without end so that the SRAMs' contents can be observed (section 7) |
| `ROM_CPY_DONE` | asserted when the copy is complete and the SRAMs' outputs are enabled; ends the power-on reset (section 6) |
| `/CTRL_CPY_VAL_EN` | the validate switch, captured at the start of the copy: 0 selects validation mode, 1 the normal single copy (section 7) |

---

## 2. Overview

![Shadow Copy](../../diagrams/control/shadow-copy/export/shadow-copy.png)

The diagram shows the copy counter and copy timing shared by all eight pairs (sections 3 and 4), the address multiplexer of each address domain (section 3), the enables common to all pairs (section 5), and `ROM_CPY_DONE` ending the power-on reset (section 6). The Copy Timer box is the copy timing.

- The control store and the timing ROM run from their shadow SRAMs. Each SRAM is loaded from its EEPROM during the power-on reset ([Timing Terminology §3.4](../09-timing/01-terminology.md#34-power-on-reset)).
- All eight pairs copy in parallel, from one copy counter and one set of copy timing.
- Each address takes 8 TCLK periods (400 ns at 20 MHz), so a copy of 32,768 addresses takes about 13 ms.
- The copy runs inside the power-on reset, which holds TSEQ, deasserts `CW_VALID`, and asserts `/INITIALIZE`, so no control word from a partly loaded SRAM acts. The reset ends only after the copy, and the CLEAR transaction that follows reads the loaded SRAMs.
- The copy starts when the synchronized supervisor reset releases. It runs only during the power-on reset, never at `/INITIALIZE`: CAF and front-panel CLEAR and START assert `/INITIALIZE` while the machine is running from the SRAMs.
- If the supply supervisor asserts the reset again, the copy restarts from address 0.
- The power-on reset forces full-speed TCLK unless the copy-speed switch selects otherwise ([Packaging §5](../10-physical-design/01-packaging.md#5-clock-source)).

---

## 3. Address Path

- The copy counter's bits 14–0 are the copy address. Bit 15, the pass bit, sets when the copy address returns from 32,767 to 0.
- Each address domain's SRAM address comes from a 2:1 multiplexer: the copy address during the power-on reset, the run-time address from the address formation afterward. The select changes as the power-on reset ends and does not change while the machine runs.
- Every EEPROM is addressed by the copy address, either directly or through its address domain's multiplexer, which presents the copy address for the whole power-on reset. An EEPROM on a multiplexer sees the run-time address afterward, while its `/CS` and `/OE` are deasserted (section 8).
- The copy address is driven whenever the board is powered, so no address input floats.
- Every net the copy drives stays within the 50 pF output limit ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget)).

---

## 4. Copy Timing

- The copy counter advances once per address cycle, on the copy address clock, which rises at the start of each address cycle.
- In each address cycle of a copy pass there is one write strobe. The address and the EEPROM's data are stable before the strobe begins, and stay stable for at least one TCLK period after it ends.
- The address clock and the write strobe change only on TCLK edges and cannot glitch.
- The address cycle gives a 150 ns EEPROM (address to output) time to settle before the strobe.

---

## 5. Output Enables and Write Strobe

The EEPROM and the SRAM of each pair share the data pins. Their enables are common to all eight pairs.

| Pin | Copy pass | Read-back pass, and after the copy |
|---|---|---|
| EEPROM `/OE` | asserted | deasserted |
| SRAM `/OE` | deasserted | asserted |
| SRAM `/WE` | pulsed by the write strobe | held high |
| EEPROM `/CS` | asserted while the power-on reset lasts | deasserted once the reset ends |
| EEPROM `/WE` | tied high | tied high |
| SRAM `/CE` | tied asserted | tied asserted |

### 5.1 Change of Driver

Each time the pass bit changes, the data pins change driver, during the first address cycle of the new pass:

- The device that was driving turns its outputs off at the start of that address cycle.
- The other device turns its outputs on at the end of it, after the time of that cycle's write strobe.

Neither device drives the data pins for 7 TCLK periods (350 ns at 20 MHz), in both directions. The gap must exceed the EEPROM's output float time after `/OE` (50 ns maximum) and the SRAM's (7 ns).

### 5.2 Writes

- The SRAMs are written once in every address cycle of a copy pass, except the first address cycle after the pass bit returns to 0. The EEPROM's outputs are not yet on in that cycle (section 5.1), so its data is not valid.
- The pass bit returns to 0 only in validation mode, at the start of the second and later copy passes. Address 0 is then not rewritten, but it already holds the data the first copy pass wrote.
- `/WE` cannot glitch, and no write is possible until the synchronized supervisor reset releases.

### 5.3 Power-Up State

Until the copy starts, the EEPROMs' outputs are on, the SRAMs' outputs are off, and no write is pending. The first copy pass therefore writes address 0 with valid data.

---

## 6. End of the Copy

![Shadow Copy Passes](../../diagrams/control/shadow-copy-passes/export/shadow-copy-passes.png)

The diagram shows the copy at pass level, one cell per address cycle. The upper panel is normal mode: one copy pass, the change of driver, and the end of the power-on reset (this section). The lower panel is validation mode: copy passes and read-back passes alternating, with no write in the first address cycle of each later copy pass (sections 5.2 and 7).

In normal mode (`/CTRL_CPY_VAL_EN` = 1):

1. The pass bit sets as the copy address returns to 0, and the copy counter stops there.
2. In that address cycle, the EEPROMs' outputs turn off at its start and the SRAMs' turn on at its end (section 5.1).
3. `ROM_CPY_DONE` asserts as the SRAMs' outputs turn on, and ends the power-on reset.
4. The end of the reset changes the multiplexers' select to the run-time address and deasserts the EEPROMs' `/CS`.
5. The copy timing stops.

The power-on reset therefore ends only after the SRAMs' outputs are enabled.

---

## 7. Validation Mode

Validation mode lets the SRAMs' contents be observed during bring-up ([Bring-Up §2](../10-physical-design/04-bring-up.md#2-shadow-copy-validation)). The lower panel of the diagram in section 6 shows it.

- The validate switch ([Packaging §6](../10-physical-design/01-packaging.md#6-shadow-copy-switches)) is captured as `/CTRL_CPY_VAL_EN` on the rising edge of the synchronized supervisor reset, which starts the copy. That edge occurs once per power-on reset, so changing the switch while the machine runs has no effect.
- With `/CTRL_CPY_VAL_EN` = 0, the copy counter does not stop when the pass bit sets. It counts on through a read-back pass and returns to 0, so copy passes and read-back passes alternate without end.
- `ROM_CPY_DONE` never asserts, so the power-on reset never ends and the CPU does not run. TCLK stays at full speed unless the copy-speed switch selects otherwise.
- The change of driver at each pass boundary is the same as in normal mode (section 5.1).
- Each read-back pass presents every address, starting with address 0, because the SRAMs' outputs come on at the end of its first address cycle.

---

## 8. Run-Time State

- Each SRAM has `/CE` and `/OE` asserted and `/WE` deasserted, so its address access time (15 ns) applies. The address multiplexer adds its data delay. Both are within the limits of [Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget).
- Each EEPROM has `/CS` and `/OE` deasserted.
- The copy counter holds the pass bit set, and the copy timing is stopped.

---

## 9. Write Protection

- Only the copy write strobe, qualified by the copy state, reaches an SRAM's `/WE`. No control-word field and no bus reaches it, and the control store is not in the memory address space.
- `/WE` is held high from the end of the copy pass until the next power-on reset.
- Each EEPROM's `/WE` is tied high, so it cannot be written in circuit.
