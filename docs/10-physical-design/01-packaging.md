# Packaging

## 1. Purpose

This document defines the cards that make up the machine, how the CPU is divided among them, how the CPU cards are joined, and where the clock comes from.

---

## 2. Overview

| Card | Holds |
|---|---|
| Timing and control | the timing generator, the control store and its shadow copy, the sequencer, and the clock source |
| Datapath | every register of the 12-bit datapath, the ALU, the rotate and OPR logic, and the skip and zero detection |
| System interface | the field registers, the interrupt logic, the external-IOT interface, the DMA arbiter, the backplane drivers and receivers for the CPU, and the front-panel connector |
| Memory | main memory ([Memory](../06-memory/README.md)): two Everspin MR256A08B MRAMs, which keep their contents without power, their level translators, and a 3.3 V regulator |
| Console serial | the [KL8E-compatible UART controller](../07-io/10-controllers/01-kl8e-uart.md) |
| Paper tape | the [PC8E-equivalent paper-tape controller](../07-io/10-controllers/02-pc8e-paper-tape.md), on a high-speed serial link |
| Disk | the [RK8E-equivalent disk controller](../07-io/10-controllers/03-rk8e-storage.md), with CompactFlash storage |

The first three are the CPU cards. They are joined by the CPU bridge (section 4).

---

## 3. CPU Division

The CPU is divided by function, so that each timed loop stays on one card:

- **Timing and control** produces the control word. The control word reaching its receivers on another card is one crossing, and the [timing budget](../../tools/timing-budget/README.md) already charges it.
- **Datapath** holds the whole register-to-ALU-to-register loop. A datapath evaluation in a TS never leaves the card, so it pays no crossing.
- **System interface** holds the CPU's side of the backplane. Signals that leave the CPU already pay a backplane crossing, so placing their logic next to the backplane drivers adds none.

A new path between two CPU cards must be added to the timing budget with its crossing, as a backplane crossing is ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget)).

---

## 4. CPU Bridge

The CPU's internal signals ([Class E](../05-buses-and-signals/05-class-e-internal.md)) do not use the system lines of the backplane. They cross between the CPU cards on the CPU bridge:

- The CPU bridge is a second card-edge connector in every slot, beside the system connector, and its lines are bussed across every slot ([Backplane §4](./02-backplane.md#4-connector)).
- The bridge is for CPU use only. The CPU cards connect to it, and so may a card that serves the CPU, such as a riser or a debug card. Every other card has no contacts there.
- For bring-up, the breakout card connects to the bridge like a CPU card, which brings every bridge signal out ([Bring-Up §3](./04-bring-up.md#3-breakout-card)).
- An extender card carries both connectors, so a CPU card on an extender keeps its bridge connection.
- Each bridge crossing is held to the 5 ns crossing limit of [Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget).

Because every slot has the bridge, the CPU cards may occupy any slots. No slot is reserved for them.

---

## 5. Clock Source

MCLK ([Timing Terminology §2.1](../09-timing/01-terminology.md#21-master-clock-mclk)) is a 20 MHz oscillator on the timing and control card. TCLK is MCLK gated by a clock enable:

- The enable changes only while MCLK is low, so each TCLK pulse is one whole MCLK pulse. The clock mode may therefore change at any time, including while the machine runs, without a partial pulse.
- Every TCLK period is at least one MCLK period, and every TCLK pulse has MCLK's high time. A slower clock only lengthens setup windows, so every setup path keeps at least its margin at full speed. Paths that depend on minimum delays do not depend on the clock period.

The clock mode is set by two DIP switches:

| Mode | TCLK |
|---|---|
| Full speed | every MCLK pulse: 20 MHz |
| Variable | a phase accumulator passes K of every 256 MCLK pulses: 20 MHz × K / 256, set by eight DIP switches. K = 0 counts as 256. |
| External | one pulse for each rising edge of the external input |
| Single step | one pulse for each press of the step button: one TSTEP |

- In variable mode the pulses are spread as evenly as an integer count allows, but their spacing is uniform only when K is a power of two (10, 5, 2.5 MHz, and so on). For K above 128 some periods are still 50 ns, so a variable setting gives a marginal path more time only at K ≤ 128.
- The external input is a BNC connector for a signal generator, a 555-type timer, or another logic-level source. DIP switches select a 50 Ω termination and AC or DC coupling, and a Schmitt-trigger input receives it. The input is synchronized to MCLK, so it must stay high and low for at least two MCLK periods each: about 5 MHz at most.
- The step button is a changeover switch debounced by a latch, synchronized like the external input.
- The mode and K switches are synchronized to MCLK before they take effect, so they too may change at any time.
- The power-on reset forces full speed, so the shadow copy ([Shadow Copy](../04-control/09-shadow-copy.md)) takes its normal 13 ms. A DIP switch lets the shadow copy run in the selected mode instead, for debugging it.
- Time bases that must keep real time, such as the UART baud clocks, have their own oscillators and do not come from MCLK or TCLK. Their rates do not change when the CPU clock does.

TCLK stays on the timing and control card ([Class C §3.1](../05-buses-and-signals/03-class-c-timing.md#31-cpu-local-timing-signals)). The card buffers it to its own loads, so the gate that forms TCLK drives only the buffers.

---

## 6. Shadow-Copy Switches

Four DIP switches on the timing and control card control the shadow copy ([Shadow Copy](../04-control/09-shadow-copy.md)) and its observation:

| Switches | Function |
|---|---|
| Validate | Closed: the copy repeats, alternating a copy pass and a read-back pass, and the power-on reset never ends ([Bring-Up §2](./04-bring-up.md#2-shadow-copy-validation)). Open: the copy runs once and the reset ends. |
| Debug select (three), `CTRL_DBG_SEL[2:0]` | select which of the eight EEPROM/SRAM pairs drives the analyzer header's data pins |

- The validate switch is read once per copy, on the rising edge of the synchronized supervisor reset that starts it. Changing it while the machine runs has no effect until the next power-on reset.
- The debug select switches are synchronized to TCLK, so they may change at any time, including while the machine runs. The header then shows the selected pair's live data.
- A closed switch reads as 1. Switches 1–3 are `CTRL_DBG_SEL[0]` to `CTRL_DBG_SEL[2]`, and switch 4 is validate.

| `CTRL_DBG_SEL[2:0]` | Pair on the analyzer header |
|---|---|
| 0 | timing ROM |
| 1 | mapping ROM |
| 2 | sequencer slice |
| 3 | datapath slice, bits 0–7 |
| 4 | datapath slice, bits 8–15 |
| 5 | datapath slice, bits 16–23 |
| 6 | datapath slice, bits 24–31 |
| 7 | datapath slice, bits 32–39 |

---

## 7. Not Yet Defined

- The power-on reset circuit and its supply supervisor
- The CPU bridge's pinout
- The analyzer header's pinout
- Which controller cards, if any, are combined
- The front panel, and an optional debugging panel ([Card Construction §6](./03-card-construction.md#6-observability))
