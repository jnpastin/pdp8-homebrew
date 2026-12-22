# Bring-Up

## 1. Purpose

This document collects the procedures for bringing up and debugging the hardware. It is a living document: a procedure is added when a piece of hardware needs one, and revised as the hardware changes.

Each procedure states what it checks, what it does not check, and the settings it needs.

---

## 2. Shadow-Copy Validation

This procedure checks that every shadow SRAM holds its EEPROM's image after the copy ([Shadow Copy](../04-control/09-shadow-copy.md)).

### 2.1 Validation Mode

With the validate switch closed ([Packaging §6](./01-packaging.md#6-shadow-copy-switches)), the copy repeats without end:

- A copy pass writes every address from the EEPROM, as in a normal copy.
- A read-back pass follows, with the SRAM's outputs on and its writes and the EEPROM's outputs off.
- The copy counter's bit 15 alternates the two passes, so each pass covers all 32,768 addresses.
- The power-on reset never ends, so the CPU does not run.
- On every copy pass after the first, address 0 is not written. It already holds the data the first pass wrote.

The analyzer select switches choose which pair's data reaches the analyzer header. The two passes put the EEPROM's data and then the SRAM's data on the same pins, so one capture holds both.

### 2.2 Settings

| Setting | Value |
|---|---|
| Validate switch | closed |
| Analyzer select switches | the pair to check |
| Copy-speed switch ([Packaging §5](./01-packaging.md#5-clock-source)) | open, so the copy runs at full speed |
| Analyzer channels | the selected pair's 8 data bits, the copy counter's bit 15, and the copy address clock |

- Running at full speed tests the copy's write timing. At a slower clock a marginal write can pass.
- One address takes 400 ns at full speed, so the copy address clock runs at 2.5 MHz (TCLK/8). State capture on that clock works, and so does asynchronous sampling, with the samples taken as in section 2.3.
- Asynchronous sampling at 15 MHz or more captures every address reliably except address 0 of a read-back pass. In that address cycle the SRAM's outputs are off for 7 of the 8 TCLK periods ([Shadow Copy §5.1](../04-control/09-shadow-copy.md#51-change-of-driver)), so its data is valid for less than one TCLK period (50 ns). To capture address 0 reliably, sample at 100 MHz or more, which puts at least four samples in that window.

### 2.3 Procedure

![Shadow-Copy Validation Sampling](../../diagrams/control/shadow-copy-validation-sampling/export/shadow-copy-validation-sampling.png)

The diagram shows the data the analyzer sees at both pass boundaries, and the sample taken in each address cycle (step 4). At the copy to read-back boundary, the SRAM's data for address 0 is valid only in the last TCLK period of its address cycle (section 2.2). At the read-back to copy boundary, the address-0 sample is not valid.

1. With power off, set the switches as in section 2.2.
2. Arm the analyzer to trigger on the first rising edge of the copy address clock.
3. Apply power, and capture at least the first copy pass and the first read-back pass (about 26 ms).
4. Take one data sample per address: the last sample before each rising edge of the copy address clock. Within a pass, the sample before the *k*th rising edge after bit 15 changes belongs to address *k* − 1.
5. Compare both passes with the pair's image from the control-store packer (`tools/rom-generation/control-store-packer`), and compare the read-back pass with the copy pass.
6. Repeat for each of the eight pairs.

- Use the first passes after power-up. Before the first copy the SRAM holds power-up garbage, so only the first read-back shows whether every address was written. An SRAM that stops accepting writes after the first pass still reads back correctly on later passes.
- On copy passes after the first, the sample for address 0 is not valid: the EEPROM's outputs turn on at the end of that address cycle.

### 2.4 What It Checks

| Fault | Read-back against copy | Either pass against the image |
|---|---|---|
| SRAM cell, SRAM data pin, or SRAM address pin | caught | caught |
| Address fault common to the EEPROM and the SRAM, such as a copy counter output | missed | caught |
| EEPROM address pin, or EEPROM output | missed | caught |
| Data bit stuck or shorted on the shared data pins | missed | caught |

Compare against the image. Comparing the passes with each other misses every fault that the EEPROM and the SRAM share.

An address fault shows in the image compare only where the two aliased addresses hold different data. The packer fills unused addresses with the same word, so aliasing between two unused addresses is not seen.

### 2.5 What It Does Not Check

- The EEPROM's contents against the source. The programmer's verify does that.
- The run-time address path: the multiplexers' run-time inputs, the select change at the end of the reset, and the address formation.
- The SRAM's run-time access time. Read-back takes 8 TCLK periods per address.

---

## 3. Breakout Card

Each card is checked as it is built, starting with timing and control. The breakout card lets a microcontroller and the logic analyzer reach the signals of cards that are not yet built:

- It plugs into any backplane slot, and brings every backplane line out to 0.1-inch headers with ground pins among them.
- It has bridge headers on its top edge, like a CPU card. A four-card version of the CPU bridge joins it to the CPU cards in the adjacent slots, so it also reaches every bridge signal ([Packaging §4](./01-packaging.md#4-cpu-bridge)).
- It buffers every line, so it presents one load on each, like any other card ([Backplane §5](./02-backplane.md#5-loading)).
- An Arduino Mega, a 5 V microcontroller, connects to it and stands in for the missing cards: it drives the inputs they would drive and reads the outputs they would receive.
- The microcontroller drives only through 3-state buffers that are disabled at power-on and enabled only for the lines whose real driver is absent. Series resistors limit the current if two drivers meet.
- The microcontroller supplies TCLK through the external clock input ([Packaging §5](./01-packaging.md#5-clock-source)), so the machine advances one step at a time in lockstep with it. A slower clock only lengthens setup windows, so a function that works stepped is correct at any speed. Timing at full speed is checked with the logic analyzer once the real cards are in.

The backplane and the production bridge have no headers, so they carry no stubs after bring-up.

With only timing and control built, the microcontroller can check:

- the TS sequence and each TS's length against the timing ROM
- the shadow copy, the end of the power-on reset, and the change of the address select
- every control-store location through the run-time address path, by driving the address-formation inputs and reading the control word back for comparison with the packer's images. This covers the path that shadow-copy validation does not reach (section 2.5).

---

## 4. Not Yet Defined

- The analyzer select code of each EEPROM/SRAM pair, and the analyzer header's pinout
- Procedures for the other cards, and for the CPU without all of its cards
- The breakout card's design, and how the microcontroller's I/O reaches more lines than it has pins
