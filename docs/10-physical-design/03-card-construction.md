# Card Construction

## 1. Purpose

This document defines the rules every card follows: board construction, components and sockets, decoupling, mechanical standards, observability, configuration, and design conventions.

---

## 2. Overview

- Cards are hand soldered, so every part must be easy to solder by hand.
- Components are through-hole where available, and every DIP is socketed.
- Every card has headers that bring its signals out for a logic analyzer.
- Configuration is set by DIP switches.

---

## 3. Boards

- Every card and the backplane have at least four layers, with ground and 5 V planes. ACT and F edges at a 20 MHz TCLK need a continuous return path under every signal.
- Pads that connect to a plane have thermal reliefs, so they can be soldered by hand.

---

## 4. Components and Sockets

- Parts are through-hole DIP where available.
- A part not available in DIP may be surface mount, in a package that can be hand soldered easily: SOIC or SOJ (1.27 mm pitch). A part available only in a finer package needs a reason.
- The main-memory MRAMs are TSOP-II (0.8 mm pitch). No part in SOIC or SOJ both keeps its contents without power and accepts the memory write pulse ([Memory Timing §10](../06-memory/04-memory-timing.md#10-technology-timing-requirements)). They are soldered directly to the memory card: they are never removed, and a TSOP socket is tall enough to set the slot pitch.
- Every DIP is in a socket.
- A surface-mount part is soldered either directly to the card or to an adapter board whose pins fit a DIP socket.
- Unless marked otherwise on the schematic, resistor values are in ohms and resistors are rated 1/4 W.
- Unless marked otherwise on the schematic, capacitor values are in farads, non-polarized capacitors are ceramic, and polarized capacitors are aluminum electrolytic.

Sockets let any DIP be replaced or moved between cards during bring-up, and let the control-store EEPROMs be removed for reprogramming. A DIP soldered into a multilayer board is hard to remove without damage. A surface-mount part comes off with much less risk, so it needs a socket only where it must be swapped often.

---

## 5. Decoupling

- Every chip has a 0.1 µF capacitor placed tight against its power pins, unless the manufacturer's datasheet specifies a different value.
- Every card has bulk capacitance where power enters it: at least 4,800 µF per amp of the card's 5 V current, sized when the card's design is complete.

DIP packages put power and ground on corner pins with long leads, so fast outputs switching together, such as a 12-bit register or bus driver, move the chip's internal ground. Close decoupling is the first defense against this ground bounce. Small series resistors on bus-driver outputs are the second, where a card needs them.

### 5.1 Bulk Capacitance

The bulk capacitance holds the 5 V rail up long enough for the supply supervisor to assert the power-on reset before the logic leaves its operating range. When the supply stops delivering current, the rail falls at I / C. The supervisor trips at 4.75 V and the parts are specified down to 4.5 V. Allowing for voltage drop across the backplane and for trim error leaves 0.2 V. The supervisor's worst-case response is ~0.48 ms ([Power On Reset §3.1.2.2](../../hardware/cpu/timing_and_control/theory/12_power_on_reset.md#3122-response-to-a-droop)). With a margin of 2, the rail must take at least 0.96 ms to fall 0.2 V:

C / I ≥ 0.96 ms / 0.2 V ≈ 4,800 µF/A

Because every card carries capacitance in proportion to its own current, the whole machine has the same ratio whichever cards are installed. The supply's own output capacitance adds to the margin and is not counted.

This bulk capacitance does not replace the per-chip decoupling of this section; it holds the rail on the millisecond scale only.

---

## 6. Observability

- Every card brings out as many of its signals as is feasible on 0.1-inch pin headers: every bus, every register's outputs, the control-word fields, and the card's control and status signals.
- The analyzer has 16 channels, so the headers offer more signals than one capture can take, and the signals for a capture are chosen at the headers.
- Signals are grouped on the headers so that a useful capture fits in 16 channels, such as a 12-bit bus with up to four qualifying signals. Each header has its own ground pins.
- A header pin adds its trace and the analyzer probe to the net it taps. On a timed net, that load counts against the 50 pF output limit ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget)), and a series resistor at the header isolates it where it would not fit.
- Each header's signal names are printed beside it on the board.
- Each card has LEDs for its own state, such as power, selection, and DMA activity.

An optional debugging panel may bring signals to LEDs. It is driven through buffers, so it never loads a timed signal directly.

---

## 7. Configuration

- I/O device addresses and DMA priorities are set by DIP switches on each card.
- Each switch's default setting is the standard one for its controller ([Device Address Map](../07-io/08-device-address-map.md)).

---

## 8. Mechanical

- Every card has the same outline and mounting holes, and runs in card guides.
- Every card has ejectors or pull tabs.
- An extender card raises any card above the others for probing. Because every slot is wired identically, one extender works in every slot. It carries both the system connector and the CPU bridge connector.
- The case is built to fit the card cage and the supply.

---

## 9. Design Conventions

- Schematics and layouts are made in KiCad and kept in [`hardware/`](../../hardware/README.md).
- Net names are the signal names of these documents exactly, so that a netlist can be checked against the simulator.
- Footprints have pads large enough for hand soldering.

---

## 10. Not Yet Defined

- The card outline and dimensions
- The KiCad version
- The header layout within each card
- The case, cooling, and mains wiring
