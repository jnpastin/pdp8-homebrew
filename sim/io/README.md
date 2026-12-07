# I/O Controller Models

## 1. Purpose

Models of I/O controllers at the external-IOT interface, at the same timing-state level as the CPU simulator: each controller sees `IOT_ACTIVE`, `IOA`, `IOP`, and the TS, drives its response inputs (`IO_READ_REQ`, `IO_WRITE_REQ`, `IO_SKIP_REQ`, `IO_CLEAR_AC_REQ`, DB, and its interrupt contribution), and commits its state at the TP its contract names ([External IOT Interface](../../docs/07-io/02-external-iot-interface.md), [Controller Contract](../../docs/07-io/04-controller-contract.md)).

## 2. Interface

A controller provides:

| Method | Called |
|---|---|
| `present(bus) -> Response` | at the start of every TS and console transaction, before the control store is addressed |
| `commit(bus, tp, db_write, initialize)` | at every TP (`tp` = 1–4) and `TP_FP` (`tp` = "C"); `initialize` is true when `/INITIALIZE` is asserted |
| `initialize()` | at power-on |
| `at_boundary()` (optional) | after each TP4 that completes an instruction (`INSTR_END`) and after INTERRUPT TP4 (not DMA) |

The CPU combines the responses of every controller with any test stimulus: `/INT_REQ` is asserted if any controller requests, and two controllers driving DB at once is a `SpecViolation`.

## 3. KL8E

`pdp8_io.KL8E` implements [KL8E-Compatible UART Controller](../../docs/07-io/10-controllers/01-kl8e-uart.md): device 03 (KCF, KSF, KCC, KRS, KIE, KRB) and device 04 (TFL, TSF, TCF, TPC, TSK, TLS), the shared interrupt enable (set at initialization, §8), and the request and commit point of each IOT.

How output completes is outside the controller contract (§17.4). The model completes an accepted character after `output_delay` instruction boundaries (default 3), counted by `at_boundary()`, so the instruction-level KL8E in the reference model completes it at the same instruction. Completed characters are appended to `printed`, and counted with a running CRC-32 in `printed_digest`, which lock-step compares. `type_character(c)` presents a keyboard character at once, as if it had arrived at an earlier TP. `arrive_at_next_tp(c)` presents it at the next TP, after that TP's IOT clears, so a character arriving at the TP of a KCF or KCC sets the flag ([Controller Contract §5.1](../../docs/07-io/04-controller-contract.md#51-event-and-clear-at-the-same-tp)). `reader_run` is the reader-run output to an attached paper-tape reader ([KL8E §9.4](../../docs/07-io/10-controllers/01-kl8e-uart.md#94-reader-run)): KCC sets it at TP2, KRB at TP3, and /INITIALIZE clears it. Test equipment standing in for the reader calls `reception_started()` when it starts to send a character, which clears it.

## 4. DMA

`pdp8_io.DmaArbiter` is the DMA arbiter of [DMA Arbitration](../../docs/07-io/06-dma-arbitration.md), a system component outside the CPU. It provides fixed priority (lowest number first), non-preemptive bursts bounded by a per-channel limit, `DMA_ENABLE` (the TS4 in which `INSTR_END` is asserted, then the retained burst-enabled state), the aggregate `/DMA_REQ`, `DMA_GRANT_ID` (15 when nothing is selected), and initialization. The CPU passes it the major-state context, reads its aggregate request, and, while `/DMA_GRANT` is asserted, performs the selected controller's memory transfer at DMA TP2 ([DMA Interface](../../docs/07-io/05-dma-interface.md) §6). A DMA controller provides `dma_priority`, `dma_request()`, `dma_operation()`, `dma_transferred(value)` (TP2), `dma_advance()` (TP3), and `initialize()`.

`pdp8_io.DmaTestMaster` is test equipment, not a device model. It performs a queue of prepared single-word transfers, loaded by `load()` or at an instruction boundary by `schedule`, and follows the DMA controller contract: it requests only while its next transfer is prepared, completes one word per selection, and deasserts after its last word before the TP3 update. It has no IOTs or interrupt. The DMA logic is validated against real devices later, with the RK8E diagnostics and the DECX8 RK8 exerciser.

## 5. Loop-Back Jumper

`pdp8_io.LoopbackJumper(kl8e)` is test equipment, not a device model: the jumper from the KL8-E's EIA output to its input that MAINDEC-8E-D2AB PRG1 needs (write-up §4.3, §7.3). It follows its KL8E in the device list and has no IOTs or interrupt. At each instruction boundary it notices a character the KL8E has started on the line, and delivers it with `type_character()` at the first boundary at or after `receive_bits` bit times from the start bit. A character that arrives while the keyboard flag is set is discarded (KL8E §9.3).

`receive_bits` defaults to the KL8E's `flag_bits`, so the character reaches the receive register at the boundary where the teleprinter flag sets. D2AB requires no later: PRG1 routine 12 waits on TSF and then reads with KRB, without a KSF. The write-up does not give the KL8-E's receive timing, so this point is inferred from the program. Lock-step gives the reference model its own jumper, wired to the reference model's KL8E.

## 6. Paper-Tape Reader

`pdp8_io.PaperTapeReader(kl8e, tape, loop)` is test equipment, not a device model: the Teletype's low-speed paper-tape reader on the KL8E's reader-run output, which MAINDEC-8E-D2AB PRG2, PRG3, and PRG10 read (write-up §4.4, §4.5, §4.10). It follows its KL8E in the device list and has no IOTs or interrupt. At each instruction boundary, while `reader_run` is set and the line is free, it starts the next tape character and calls `reception_started()`. The character reaches the receive register at the loop-back jumper's receive point, and the line stays busy for a whole frame, so the reader runs at most at the line's character rate (10 per second at 110 baud). Starting at the first boundary after reader run sets is inferred; the Teletype's delay is not documented, and D2AB PRG2 routine 5 requires the flag within 103 ms of KCC.

`pdp8_io.BINARY_COUNT_PATTERN` is D2AB's binary count pattern test tape (§7.2), which is not in the archive: 000 to 377 in order, as D2AB PRG12 punches it. The reader loops it by default, as §7.2 directs.

`pdp8_io.PunchedTapeLoop(kl8e, leader)` is the same reader with the ASR33's punched tape fed back into it, as D2AB PRG5 and PRG7 run (§4.7, §4.9: blank leader "about 6 inches long", "leaving very little slack between punch and reader"). The punch punches every character the teleprinter prints, and the reader reads the tape in order: `leader` blank characters (60 by default, six inches at ten an inch), then what has been punched, never a character not yet punched. The leader's length and the punch punching all that prints are inferred; with 200 blank characters PRG5 does not find its sync character in time.

## 7. Keyboard

`pdp8_io.Keyboard(kl8e, script)` is test equipment, not a device model: the Teletype keyboard, typed by an operator who answers what the program prints, as MAINDEC-8E-D2AB PRG6 and PRG11 ask (write-up §4.8, §4.11). The script is a list of (prompt, keys) steps: a step's keys start once its prompt has printed after the previous step's last key, compared in 7 bits. Keys are sent as given; an ASR33 sends bit 8 set, so "A" is 301 (inferred: the write-up does not say, but D2AB's code tests for RUBOUT as 377). A key goes down the same line as the reader's characters, timed the same way, and its start clears reader run. The next key waits until the line is free and the program has read the last one, since a key arriving while the keyboard flag is set would be lost (KL8E §9.3). Typing at the first boundary at which a key may start is inferred; a real typist is slower. The keyboard follows its KL8E in the device list and has no IOTs or interrupt.

## 8. PC8E

`pdp8_io.PC8E(tape, loop, timed)` implements [PC8E-Compatible Paper-Tape Controller](../../docs/07-io/10-controllers/02-pc8e-paper-tape.md): device 01 (RPE, RSF, RRB, RFC, RRB RFC) and device 02 (PCE, PSF, PCF, PPC, PLS), the shared interrupt enable (set at initialization, §8), and the request and commit point of each IOT. The reader reads `tape` in order, looping if `loop` is set; past the end of a tape that does not loop, a requested character never arrives (§3: no end-of-tape detection). Completed punch characters are appended to `punched`, and counted with a running CRC-32 in `punched_digest`, which lock-step compares.

How the reader acquires a character and when the punch completes one are outside the controller contract (§9.4, §16.4). Without `timed`, a requested character arrives, and an accepted punch character completes, after `reader_delay` and `punch_delay` instruction boundaries (default 3). With `timed`, they follow the PC8-E and its PC04 reader/punch in simulated time, from the PDP-8/E Maintenance Manual, volume 3, chapter 2, and the Small Computer Handbook (1973), p. 6-11:

| | Timed behavior | Source |
|---|---|---|
| Reader from a stop | the character over the photoarray loads at once | vol. 3 §2.2, p. 2-5 |
| Reader running | the next character loads two motor steps later, a step every 1.67 ms (300 characters a second), if requested before the next step | vol. 3 §2.3, p. 2-9; §2.7, p. 2-16; Handbook p. 6-11 |
| Reader stopping | a later request finds the reader stopped at that step, and it cannot restart for 40 ms | vol. 3 §2.2, §2.4, pp. 2-5, 2-9 |
| First step after a stop | 5 ms, then 1.67 ms (inferred: the manual gives the first clock period and an adjustable ramp; the ramp is not modelled) | vol. 3 §2.3, p. 2-9 |
| Punch | an operation waits for the next PUNCH SYNC, punches the buffer as it is at that sync (inferred), and the flag sets at the end of the 10-ms PUNCH DONE that follows | vol. 3 p. 2-4, §2.8 |
| Punch cycle | a sync every 20 ms from time zero (inferred from 50 characters a second) | Handbook p. 6-11 |

Reading one character at a time, each from a stop, takes 45 ms a character, about 22 a second; the Handbook gives "25 characters/second" for start-stop reading. The real reader loads two or three characters of 377 when the tape runs out (vol. 3 p. 2-16), which the contract does not include.

PPC and PLS always load the punch buffer at TP3, and begin a punch operation if none is in progress; an operation outputs the buffer as it is when output begins (§16.3). When timed, output begins at the operation's PUNCH SYNC (inferred: the manual does not say when the punch takes the HOLE lines), taken at the first instruction boundary at or after it; otherwise as the operation completes, `punch_delay` boundaries after it began.

`pdp8_io.PC8EPunchLoop(pc8e)` is test equipment, not a device model: the PC8E's punched tape fed back into its own reader, as MAINDEC-08-DHPCA PRG7 runs (§4.8: "punch about 20 inches (maximum) of blank leader, and load reader with the blank leader"). The PC8E's reader tape is the leader, not looped; at each instruction boundary every newly punched character is added to its end, so the reader reads what has been punched, in order, and waits for a character not yet punched. It follows its PC8E in the device list.

## 9. RK8E

`pdp8_io.RK8E(drives, dma_priority, access_delay, seek_delay)` implements [RK8E-Compatible Storage Controller](../../docs/07-io/10-controllers/03-rk8e-storage.md): device 74 (DSKP, DCLR, DLAG, DLCA, DRST, DLDC, DMAN), the request and commit point of each IOT, and DMA through the controller interface of section 4. `drives` lists up to four `pdp8_io.RK05(image, write_protect)` drives, drive 0 first. A drive with no image is not ready. `write_protect` is the drive's WT PROT state: Set Write Protect also sets it, and DCLC and /INITIALIZE keep it (RK8E §8.5).

An image is an RK05 pack in SIMH's format: one little-endian 16-bit word per 12-bit word, in cylinder, surface, sector order, 256 words a sector, 3,325,952 bytes in all. `read_rk05_image(path)` reads one, padding a short file with zeros as SIMH does; `write_rk05_image(image, path)` writes one; `blank_rk05_image()` gives an empty pack. A sector written by DMA goes into the image word by word.

How long a drive takes is outside the controller contract (RK8E §2). This model is untimed. A transfer offers its first word `access_delay` instruction boundaries after DLAG (default 3), and a seek or recalibration reaches its cylinder `seek_delay` boundaries after it starts (default 3). DMA words are offered as fast as the arbiter takes them, so Data Request Late, CRC Error, and Cylinder Address Error never occur. DLAG with an unused function keeps the controller busy until Timeout Error, 280 ms of simulated time later (RK8E §8.5). A seek-only operation is acknowledged at its DLAG, and a recalibration at the boundary that ends its DCLR (RK8E §15.1).

`state()` holds the registers, the active operation, and each drive's heads, write protection, and count of sectors written. The packs are not in it: `written_digest`, a running count and CRC-32 of every word written (drive, address, and value), lets lock-step compare them at every step.

## 10. Testing

`tests/test_kl8e.py` drives the controller on its own at the external-IOT interface, with no CPU, checking each rule of the KL8E document: every IOT's requests and commits, the busy and discard rules, the interrupt contribution, initialization, and selection. The controller is also tested through the CPU, in lock-step with the reference model's KL8E: `sim/system/tests/test_kl8e.py`, and MAINDEC-8E-D0BB in `sim/system/tests/test_maindec.py`.

`tests/test_pc8e.py` drives the PC8E on its own the same way: every IOT's requests and commits, RRB RFC's old character in TS4, a punch character replaced before and after output begins, the end of the tape, the interrupt contribution, initialization, selection, the timed reader and punch, and the punch-to-reader loop. It is also tested through the CPU, in lock-step with the reference model's PC8E: `sim/system/tests/test_pc8e.py`.

`tests/test_rk8e.py` drives the RK8E on its own the same way: every IOT's requests and commits, the status bits that follow the drive, the interrupt contribution, a read through the DMA interface, the busy refusals, DCLC, initialization, and the image format. It is also tested through the CPU, in lock-step with the reference model's RK8E: `sim/system/tests/test_rk8e.py`.

`tests/test_keyboard.py` drives a KL8E and its keyboard with no CPU: no key before its prompt, a key's arrival and its clearing of reader run, the next key waiting for the keyboard flag and for the line, each step waiting for its own prompt, and a prompt printed in pieces.

`tests/test_tape_reader.py` drives a KL8E and its reader with no CPU: one character per KCC or KRB, none for KCF, the line's character rate, a request made while a character is arriving, the tape loop, and the punch-to-reader loop's leader and its wait for the punch.

`tests/test_loopback.py` drives a KL8E and its jumper with no CPU: when a character arrives, a character waiting for the line, discard while the flag is set, and the frame at 110 baud.

`tests/test_dma.py` drives the arbiter and the test master with no CPU, checking DMA Arbitration's enable, aggregation, selection, non-preemption, burst-limit and fairness, and initialization rules, and the master's request timing. DMA through the control store is tested in lock-step in `sim/system/tests/test_dma.py`.
