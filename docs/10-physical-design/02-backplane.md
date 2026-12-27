# Backplane

## 1. Purpose

This document defines the backplane: its slots, connector, loading, termination, clock distribution, and power.

Which signals the backplane carries, and who may drive them, are defined in [Signal Classes](../05-buses-and-signals/00-signal-classes.md).

---

## 2. Overview

- Every slot is wired identically. Any card works in any slot, and moving a card changes nothing about how it behaves.
- Cards plug into card-edge connectors. Each slot has two: the system connector, and the CPU bridge connector, which only the CPU uses ([Packaging §4](./01-packaging.md#4-cpu-bridge)).
- Each card presents one load on each backplane line.
- Terminations, pull-ups, and the power feed are on the backplane, not on a card.
- The backplane has no headers. For bring-up, a breakout card in any slot brings every line out ([Bring-Up §3](./04-bring-up.md#3-breakout-card)).

---

## 3. Slots

### 3.1 Equal Slots

No slot is dedicated to a card type. The design already depends on nothing positional:

- I/O device addresses are set on each card ([Device Address Map](../07-io/08-device-address-map.md)).
- DMA priority is set on each card, and each priority has its own request line ([DMA Arbitration](../07-io/06-dma-arbitration.md)).
- Interrupt requests are wired-OR.

No signal is daisy-chained from slot to slot, so an empty slot between cards breaks nothing.

### 3.2 Slot Count

The slot count is limited by the 200 pF allowed on an open-collector line ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget)). Each card adds its receiver, its connector, and its own trace, and the backplane trace adds the rest. That allows roughly ten to twelve slots.

The machine needs seven cards (three CPU, memory, console serial, paper tape, disk), so a backplane at that limit leaves room for more.

### 3.3 Slot Pitch

The slot pitch is set by the tallest assembly on any card that can sit between two others: a socketed adapter or a ZIF socket ([Card Construction §4](./03-card-construction.md#4-components-and-sockets)).

The end slot that the component sides face has no card in front of it, so a card there may be taller. A card with taller parts, such as a timing and control card with ZIF sockets for the control-store EEPROMs, goes in that slot without widening the pitch. The slot is wired like every other; only its clearance differs.

---

## 4. Connector

- Each slot is a 164-position PCIe x16 card-edge connector, through-hole.
- Each card's edge follows the PCIe card-edge dimensions: a 1.6 mm board with beveled gold fingers and the key notch.
- The pinout is this machine's own. The backplane is not PCI Express electrically, and a PC expansion card must never be inserted.
- Every slot has the same pinout.
- Grounds alternate with signals. Each clock line has a ground on both sides.
- 5 V pins are spread along the connector, not grouped, and there are enough of them that no contact exceeds its current rating.
- The connector carries +12 V and −12 V as well as 5 V.
- The connector's key is off-center, so a card cannot be inserted reversed.

The backplane signals ([Signal Classes](../05-buses-and-signals/00-signal-classes.md)) number about 95. With grounds and power they need about 140 contacts, which leaves spares among the 164.

### 4.1 CPU Bridge Connector

- Each slot has a second 164-position PCIe x16 card-edge connector, in line with the system connector, for the CPU bridge ([Packaging §4](./01-packaging.md#4-cpu-bridge)).
- Its lines are bussed across every slot, so every slot stays identical.
- It carries only the CPU's internal signals ([Class E](../05-buses-and-signals/05-class-e-internal.md)) and their grounds. No system signal is on it, and no Class E signal is on the system connector.
- Only the CPU, and cards that serve it, connect to it. Every other card has no contacts there.
- Grounds alternate with signals, as on the system connector.

---

## 5. Loading

- Every card buffers its backplane signals. A card presents one receiver and at most one driver on each line, whatever it contains.
- A card that combines several controllers shares one set of buffers among them, so it still presents one load.
- The timing budget models every backplane crossing this way: driver, wire, and receiver ([Timing Budget](../../tools/timing-budget/README.md)).

---

## 6. Termination and Clock Distribution

- The clock and write-pulse lines are terminated on the backplane ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget)).
- The pull-ups of the open-collector lines are on the backplane: 220 Ω, or a termination at least as strong.
- The clock lines that leave the CPU are TP and `/WR_PULSE` ([Class C §3.2](../05-buses-and-signals/03-class-c-timing.md#32-architecturally-distributed-timing-signals)). Each card receives them with a Schmitt-trigger input. TCLK does not reach the backplane ([Packaging §5](./01-packaging.md#5-clock-source)).

Placing terminations and pull-ups on the backplane keeps every slot equal: no card has to be at the end of the bus.

---

## 7. Power

- The rails are 5 V, +12 V, and −12 V.
- The supply is a Mean Well RT-125B enclosed switching supply: 5 V at 12 A, +12 V, and −12 V, with 132 W total. A pessimistic estimate of the machine's 5 V load is about 7 A, and a realistic one 3–5 A.
- The ±12 V rails are within their rated tolerance only while the 5 V rail carries at least 15% of its rating (1.8 A). The backplane carries a power resistor of about 2.2–2.7 Ω across 5 V, drawing about 2 A, so that ±12 V stays in tolerance with only a few cards installed. A jumper disconnects it once the cards alone exceed the minimum load.
- The memory card makes the 3.3 V for its MRAMs from 5 V on the card. No 3.3 V rail is carried on the backplane for it.
- Power enters the backplane at more than one point, and the backplane carries it on planes.
- Cards are inserted and removed only with power off.
- The supply supervisor holds the power-on reset until 5 V is within limits. The shadow copy of the control store runs only after that ([Shadow Copy](../04-control/09-shadow-copy.md)).

---

## 8. Not Yet Defined

- The pinout of each connector
- How the CPU bridge lines are terminated, given that they run the length of the backplane
- The slot count and slot pitch
- Rails another card needs beyond 5 V and ±12 V, and where they are generated
- How the memory card learns that power is not good, so that it blocks writes while power rises and falls: `/SUPV_RST` carried on the backplane, or a voltage detector on the memory card
- Whether the supply starts reliably into the machine's total bulk capacitance ([Card Construction §5.1](./03-card-construction.md#51-bulk-capacitance)). Its overload protection is hiccup mode at 110–150% of rating, and the datasheet gives no capacitive load limit. If it does not, an active soft-start where power enters the backplane limits the charging current.
