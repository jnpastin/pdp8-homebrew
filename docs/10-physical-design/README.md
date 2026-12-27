# Physical Design

## 1. Purpose

This section defines how the machine is built: the cards, how the CPU is divided among them, the backplane, and the rules every card follows.

---

## 2. Scope

Section 10 defines:

- the cards and what each holds
- the CPU bridge between the CPU cards
- the clock source
- the backplane: slots, connector, loading, termination, and power
- card construction: boards, components, sockets, decoupling, observability, configuration, and design conventions
- bring-up: procedures for bringing up and debugging the hardware

Section 10 does not define:

- which signals cross the backplane, or who drives them ([Buses and Signals](../05-buses-and-signals/README.md))
- the timing limits the physical design must meet ([Timing Architecture §11.4](../09-timing/02-timing-architecture.md#114-timing-budget))
- controller behavior ([I/O](../07-io/README.md))
- schematics and layouts ([`hardware/`](../../hardware/README.md))
- the front panel

---

## 3. Summary

- The machine is a set of cards in a card-edge backplane. Every slot is wired identically, so any card works in any slot.
- The CPU is three cards, joined by the CPU bridge: a second backplane connector, in every slot, that carries the CPU's internal signals and is for CPU use only.
- Each peripheral function has its own card. Sparsely populated controller cards may later be combined.
- Components are through-hole where available and are hand soldered. Every DIP is socketed.

---

## 4. Related Documents

- [01-packaging.md](01-packaging.md): the cards, the CPU bridge, and the clock source
- [02-backplane.md](02-backplane.md): slots, connector, loading, termination, and power
- [03-card-construction.md](03-card-construction.md): the rules every card follows
- [04-bring-up.md](04-bring-up.md): bring-up and debugging procedures
