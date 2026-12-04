# Simulation

## 1. Purpose

Simulates the machine from its generated control-store images, to validate the documentation, the ROM-generation tools, and the images before hardware is built. Every modelled behavior cites the document that defines it.

---

## 2. Structure

| Package | Contents |
|---|---|
| [`cpu`](./cpu/README.md) | the CPU, one timing state at a time, from the packed control-store and timing ROM images |
| [`memory`](./memory/README.md) | main memory (32K words, undefined until written) |
| [`io`](./io/README.md) | I/O controller models (KL8E, PC8E, RK8E) and the DMA arbiter |
| [`reference`](./reference/README.md) | an instruction-level reference model written from `docs/02-isa`, independent of the control store |
| [`system`](./system/README.md) | the assembled machine: console helpers, paper-tape loading, lock-step comparison, MAINDEC runs |
| [`test_programs`](./test_programs/README.md) | DEC MAINDEC diagnostics and an OS/8 pack, with their provenance |

The CPU and the reference model are compared in lock-step at every instruction boundary, interrupt entry, and DMA cycle: registers, fields, and memory writes must agree. The KL8E, PC8E, and RK8E controllers are modelled.

[`cpu/src/pdp8_cpu/design.py`](./cpu/src/pdp8_cpu/design.py) gives the paths of the control-store images and the time base.

---

## 3. Running the Tests

```text
python sim/run_all_tests.py                    # every suite
python sim/run_all_tests.py --quick            # without the system suite
```

The system suite is much faster under PyPy. Long runs are opt-in:

| Variable | Adds |
|---|---|
| `PDP8_LONG_TESTS=1` | the MAINDEC-8E-D2AB timing routines, the PRG12 tape check, PRG10 and PRG5 with a wrong character on the tape, and a whole MAINDEC-08-DHRKC accept-mode pass, on the reference model |
| `PDP8_FULL_PASSES=short` | complete passes of D0CC to D0JC and D1EC, D2AB PRG2 routine 5, PRG4 routine 4, and PRG6 routine 1, DHPCA PRG2, PRG3, PRG4, PRG10, PRG11, and PRG15 for set times, DHRKC for 10 s, and OS/8 booted from its RK05 pack with DIR SYS: (`test_os8.py`), in lock-step (about 15 minutes) |
| `PDP8_FULL_PASSES=long` | also D1HA, D1FB, D1BC, D1AA, D2AB PRG0, PRG1, PRG2, PRG5, PRG6, PRG10, and PRG11, routines of D2AB PRG4 and PRG7, DHPCA PRG0, PRG1, PRG3, PRG5, PRG6, PRG7, PRG12, PRG13, and PRG14, and DHRKC for 120 s (about 4.5 hours) |
| `PDP8_FULL_PASSES=all` | also D2AB PRG3, PRG4, and PRG7 (about a day) |

Any other value of `PDP8_FULL_PASSES` fails the system suite instead of skipping the full passes.
