"""DEC MAINDEC diagnostics: how each is operated, and how its result is judged.

Every entry follows the program's write-up (sim/test_programs/<directory>/…-d.pdf, sections 4 to
8; for MAINDEC-08-DHPCA, the write-up at the head of its listing, …-b.lst). A run loads the tape
through the console, operates the switches as the write-up directs, and runs, normally in
lock-step with the reference model. The result is judged as the operator would: any halt is an
error halt (the write-ups list them), and any Teletype output other than the program's documented
markers and start-up characters is an error printout. A marker ends a pass in every program
except D1FB, whose "5" marks elapsed run time (its write-up §7). A program that runs until stopped
passes after a set time with no error, and what a program punches on the PC8E is checked where
its write-up says what the tape holds.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path


from .lockstep import Lockstep, disassemble, reference_from
from .machine import (BINARY_COUNT_PATTERN, KL8E, PC8E, RK05, RK8E, DmaArbiter, Keyboard, LoopbackJumper,
                      Machine, PaperTapeReader, PC8EPunchLoop, PunchedTapeLoop, blank_rk05_image, load_store)
from .papertape import load_tape, read_tape

PROGRAMS = Path(__file__).resolve().parents[3] / "test_programs"
JUMP_TO_SELF_LIMIT = 10_000           # consecutive self-jumps that count as an error loop
# Instructions with no new Teletype output after which an unfinished line of only markers and
# line breaks is judged. A program types a line's characters within a few hundred instructions,
# so a line still that short after this long is a marker (D1FB's and D1BC's "5" is followed by
# millions of silent instructions), never the start of an information line such as "5 STACKS".
QUIET_LINE_STEPS = 100_000
BEL, NUL, RUBOUT, CR, LF = 0o207, 0o000, 0o377, 0o215, 0o212
NEWLINE = frozenset({CR, LF})
# Lines D1FB and D1BC type after setup, reporting the memory they found and will test.
STACK_INFO = (r"\d STACKS IN THIS SYSTEM", r"STACKS SEL'D ARE( \d)* ?", r"PROG WILL (NOT )?RELOCATE")


def teletype(text: str) -> bytes:
    """The codes an ASR33 keyboard sends for `text`: 7-bit ASCII with bit 8 set ("A" is 301).
    Bit 8 is inferred: the write-up does not say, but D2AB's own code tests for RUBOUT as 377
    (KRB, TAD (-377), SZA at 1233 to 1235)."""
    return bytes(0o200 | ord(c) for c in text)


def d2ab_line(pattern: str) -> str:
    """A line of D2AB PRG4's or PRG11's printout: the pattern repeated across the ASR33's 72
    columns, then CR LF (observed)."""
    return (pattern * 72)[:72] + "\r\n"


# D2AB §8.5: PRG4 routines 4 to 30 each type a line of three characters at full speed, in this
# order; routine 43 types two lines of all characters (observed: the ASR33's printing characters
# from A, repeated to 72); routine 44 types 12 lines of the ASR33's worst-case pattern, "'<W/W<"
# with < the left arrow, which an ASR33 prints for 137 (_ in ASCII).
D2AB_PRG4_GROUPS = ("ABC", "DEF", "GHI", "JKL", "MNO", "PQR", "STU", "VWX", "YZ0", "123", "456",
                    "789", '!"#', "$%&", "'()", "*+,", "-./", ":;<", "=>?", "@[\\", "]^_")
D2AB_ALL_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!\"#$%&'()*+,-./:;<=>?@[\\]^_"
D2AB_ASR33_WORST_CASE = "'_W/W_"
D2AB_PRG4_R43 = (d2ab_line(D2AB_ALL_CHARACTERS),) * 2
D2AB_PRG4_R44 = ("WORST CASE PATTERN TEST",) + (d2ab_line(D2AB_ASR33_WORST_CASE),) * 12


# MAINDEC-08-DHPCA's test tapes (§8.2), not in the archive, as its own programs punch them
# (observed on the reference model). PRG3 punches 100 blank characters, "UP" in holes
# (DHPCA_UP_MARKER, the "UP" marker of §4.5 and §4.7), 100 more, and then the special binary count
# pattern, MAINDEC-00-D2G4, in blocks of 512: each character n from 001 to 377 and then 000,
# followed by its complement. A block ends RUBOUT, 0, 0, RUBOUT, "the end of a pattern" (§8.2), so
# one block spliced into a loop matches at the splice point. PRG5 punches the same leader and
# marker before its random characters. A reader loaded "with blank leader under read station,
# with UP marker to the left" (§4.5) starts after the marker; inferred: from the marker, PRG4 and
# PRG6 report an error at their first character. PRG12 punches the 1's and 0's tape, 377 and 000
# alternately with no leader; §4.1 and §4.9 name an all-0's and a 1's and 0's tape, MAINDEC-00-D2G1
# and D2G2, without saying which is which.
DHPCA_UP_MARKER = bytes((0o037, 0o040, 0o040, 0o037, 0o000, 0o077, 0o011, 0o011, 0o006))
DHPCA_LEADER = bytes(100) + DHPCA_UP_MARKER + bytes(100)
DHPCA_PATTERN = bytes(c for n in (*range(1, 256), 0) for c in (n, 255 - n))
DHPCA_D2G4 = bytes(100) + DHPCA_PATTERN * 2          # PRG3's tape, from the leader after the marker
DHPCA_ALL_ZEROS = bytes(256)
DHPCA_ONES_AND_ZEROS = bytes((0o377, 0o000)) * 128


def after_up_marker(tape: bytes) -> bytes:
    """A punched DHPCA tape as the reader is loaded with it: from the leader after the marker."""
    return tape[tape.index(DHPCA_UP_MARKER) + len(DHPCA_UP_MARKER):]


def punched_as(expected: bytes, then_any: bool = False) -> Callable:
    """A punched-tape check: what is punched is the start of `expected`, or, with `then_any`,
    starts with `expected` and may go on with anything."""
    def check(punched: bytes, completed: bool):
        for i, (got, wanted) in enumerate(zip(punched, expected)):
            if got != wanted:
                return f"character {i} punched {got:03o}, expected {wanted:03o}"
        if len(punched) > len(expected) and not then_any:
            return f"{len(punched)} characters punched, more than the {len(expected)} expected"
        return None
    return check


def dhpca_prg1_tape(punched: bytes, completed: bool):
    """§4.2: "EXCEPT FOR TWO 500 CHARACTER BLOCKS CONTAINING PUNCHES IN ALTERNATE CHANNELS, THE
    REMAINDER OF THE TAPE SHOULD BE BLANK"; RTN6 punches 125 and RTN7 252, 500 times each (§9.2).
    Judged at the end halt."""
    if not completed:
        return None
    blocks = [(c, len(list(run))) for c, run in itertools.groupby(punched) if c]
    if blocks != [(0o125, 500), (0o252, 500)]:
        return f"punched blocks {[(f'{c:03o}', n) for c, n in blocks]}, expected 500 of 125 then 500 of 252"
    return None


def dhpca_prg11_tape(punched: bytes, completed: bool):
    """§4.10: PRG11 punches "the code set in switches 4 to 11"; the run sets 252 after starting it
    with SR = 0011, so it punches 011 and then 252."""
    codes = [c for c, _ in itertools.groupby(punched)]
    if codes != [0o011, 0o252][:len(codes)] or (completed and len(codes) != 2):
        return f"punched {[f'{c:03o}' for c in codes]} in turn, expected 011 then 252"
    return None


@dataclass(frozen=True)
class Diagnostic:
    directory: str
    title: str
    switches: int = 0                  # SR for CLEAR and CONTINUE (write-up §4.1, §4.3)
    deposits: tuple = ()               # (address, value) set up before starting (§4.3, §5)
    markers: frozenset = frozenset()   # progress characters: a completed pass, or D1FB's time tick
    ignored: frozenset = frozenset()   # start-up characters and the line breaks around markers
    continue_halts: frozenset = frozenset()  # PC after a documented halt, after which CONTINUE
    continue_switches: int | None = None  # SR set before CONTINUE at a documented halt
    preamble: bool = False             # text before the first documented halt (a banner) is not judged
    info_lines: tuple = ()             # regexes for whole lines of information, not errors
    pass_halts: frozenset = frozenset()  # PC after a documented end-of-program halt: the run passed
    kl8e_baud: int | None = None       # model the Teletype line at this baud rate (KL8E timing)
    loopback: bool = False             # the KL8E's output is jumpered to its input (LoopbackJumper)
    reader_tape: bytes | None = None   # a tape loop in the Teletype reader (PaperTapeReader)
    punch_loop: int | None = None      # the punched tape fed into the reader after this many
                                       # blank characters (PunchedTapeLoop)
    pass_punched: int | None = None    # the run passes once this many characters have been
                                       # punched, for a program that runs until stopped
    running_switches: int | None = None  # SR set once the program is running (the reader has
                                       # started its first character), for options read at any time
    stop_reads: int | None = None      # after the reader has started this many characters, SR0 = 1
    count_halts: frozenset = frozenset()  # PC after the halt SR0 = 1 asks for, with the program's
                                       # accumulated error count in AC: AC = 0 is a pass
    keys: tuple = ()                   # the operator's typing (Keyboard): (prompt, keys) steps
    sr_steps: tuple = ()               # (prompt, SR): SR set once the prompt has printed, in order
    expected: tuple = ()               # texts that must print, in order: the user's check of the
                                       # printout; one missing is a failure
    expected_ends: bool = False        # the last expected text ends the run, which passed
    jump_to_self_errors: bool = False  # a JMP to its own address that keeps looping is an error (§6)
    printout_halts: bool = False       # every error printout is followed by a halt (§6), so the
                                       # halt alone is the error; other text is not judged
    pc8e_tape: bytes | Callable | None = None  # a timed PC8E, with this reader tape (b"" for none)
                                       # or a function giving it, made when the run starts
    pc8e_loop: bool = False            # the PC8E's reader tape is spliced into a loop
    pc8e_punch_loop: bool = False      # the PC8E's punched tape fed into its reader (PC8EPunchLoop)
    sr_at: tuple = ()                  # (simulated seconds from the start, SR): SR set then, in order
    pass_seconds: float | None = None  # a program that runs until stopped passes after this much
                                       # simulated time with no error
    punched_check: Callable | None = None  # (PC8E punched tape, completed) -> what is wrong, or None
    rk8e_drives: int = 0               # an RK8E (DMA priority 0) with this many drives, each a blank pack


DIAGNOSTICS = {
    "d0ab": Diagnostic("maindec-8e-d0ab", "Instruction Test 1", switches=0o7777,
                       markers=frozenset({BEL}), continue_halts=frozenset({0o0147})),
    "d0bb": Diagnostic("maindec-8e-d0bb", "Instruction Test 2", markers=frozenset({BEL})),
    # §5.1 fast test (SR03 = 1): ARG2 starts at the value in 0170 instead of 0000. The end-of-test
    # typeout is not documented; observed, it is CR LF and the test's name ("SIMAD" after 737,358
    # instructions with 0170 = 7777). Every error message ends in a halt (§6.1), so only halts count.
    "d0cc": Diagnostic("maindec-8e-d0cc", "Adder Test", switches=0o0400, deposits=((0o0170, 0o7777),),
                       printout_halts=True),
    # §8: CR LF "A" after each 4096 tests (observed every 1.16-1.23 million instructions).
    "d0db": Diagnostic("maindec-8e-d0db", "Random AND Test", markers=frozenset({ord("A") | 0o200}),
                       ignored=NEWLINE),
    # §8: CR LF "T" after each 4096 tests (observed every 2.84 million instructions).
    "d0eb": Diagnostic("maindec-8e-d0eb", "Random TAD Test", markers=frozenset({ord("T") | 0o200}),
                       ignored=NEWLINE),
    # §9: "FC" after each 32,000 tests (observed as CR LF "FC" RUBOUT every 3.26 million
    # instructions). §6.2: an error printout starts "F", then a space, which is error text.
    "d0fc": Diagnostic("maindec-8e-d0fc", "Random ISZ Test", markers=frozenset({ord("C") | 0o200}),
                       ignored=NEWLINE | {ord("F") | 0o200, RUBOUT}),
    # Not in the write-up: a bell after each pass (observed every 2.43 million instructions). The
    # "E" of §6.1 ends an error printout, so it is error text.
    "d0gc": Diagnostic("maindec-8e-d0gc", "Random DCA Test", markers=frozenset({BEL})),
    # §9: "HC" after each 72,000 tests (observed as CR LF "HC" every 3.6 to 4.1 million
    # instructions, after a NUL at start-up). §6.2: an error printout starts "F".
    "d0hc": Diagnostic("maindec-8e-d0hc", "Random JMP Test", markers=frozenset({ord("C") | 0o200}),
                       ignored=NEWLINE | {ord("H") | 0o200, NUL}),
    # §8.1: a bell every 3456 loops (observed first at 3,701,408 instructions).
    "d0ib": Diagnostic("maindec-8e-d0ib", "Basic JMP-JMS Test", markers=frozenset({BEL})),
    # §9: "JC" after each 61,000 tests (observed as CR LF "JC" every 4.6 million instructions,
    # after a RUBOUT at start-up). §6.2: an error printout starts "F".
    "d0jc": Diagnostic("maindec-8e-d0jc", "Random JMP-JMS Test", markers=frozenset({ord("C") | 0o200}),
                       ignored=NEWLINE | {ord("J") | 0o200, RUBOUT}),
    # No write-up in the archive: started at 0200 with SR = 0 and judged by halts. Not in a write-up:
    # CR LF "5" after each pass, as the archive's note says of D1BC (observed after 127,159,300
    # instructions).
    "d1aa": Diagnostic("maindec-8e-d1aa", "MM8-E 4K Memory Checkerboard",
                       markers=frozenset({ord("5"), ord("5") | 0o200}), printout_halts=True),
    # §7.1: "EC" after every 96 loops, before each relocation; §6.1: errors print "A xxxx C yyyy"
    # and halt (SR0 = 0). The "C" is counted, so an "A" or a digit is error text.
    "d1ec": Diagnostic("maindec-8e-d1ec", "Memory Address Test", markers=frozenset({ord("C") | 0o200}),
                       ignored=NEWLINE | {ord("E") | 0o200}),
    # §4.3.2, time share disabled (no time-share hardware): SR0 = 1 (memory extension only) and
    # SR9-11 = 7 extended fields; a halt at 3651 confirms time share is disabled, then CONTINUE.
    # §4.3: a bell after every pass (sent as 007, without the parity bit; observed after
    # 92,510,728 instructions). §6.1: errors are halts or jumps to self.
    "d1ha": Diagnostic("maindec-8e-d1ha", "Memory Extension and Time Share Control Test", switches=0o4007,
                       markers=frozenset({BEL, BEL & 0o177}), continue_halts=frozenset({0o3651, 0o3652}),
                       jump_to_self_errors=True),
    # §4.1: device selection in 0020-0022 (ASR33; keyboard 03, printer 04; 110 baud), then each
    # program PRGn starts at 0200 with SR = n, halts at 0236 for its options (SR = 0 is the normal
    # run), and ends at the program end halt at 0300 (§5.1). §6.1: any other halt is an error.
    "d2ab-prg0": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG0 (output logic)",
                            switches=0o0000, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110, printout_halts=True),
    # §4.3: PRG1 tests the EIA logic with output jumpered to input (§7.3). SR = 0001 starts it;
    # halts and pass as PRG0. It runs at any EIA rate (§7.1); 1200 baud is the shortest run, and
    # 110 baud the only one with an 11-bit frame. §4.3 gives "normal run is with SR=0200", a bit
    # not in its option list; observed, SR = 0200 runs the same instructions to the end halt as
    # SR = 0000, which the run uses.
    "d2ab-prg1": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG1 (EIA loop-back, 1200 baud)",
                            switches=0o0001, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o1200)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=1200, loopback=True,
                            printout_halts=True),
    # §4.4, §4.5: PRG2 and PRG3 read the binary count pattern tape in the Teletype reader, on the
    # 110-baud current loop only (§7.1). SR = 0002 or 0003 starts them; halts and pass as PRG0.
    # §4.5 gives PRG3's normal run as SR = 0200, as §4.3 does PRG1's; observed, it runs the same
    # instructions to the end halt as SR = 0000, which the run uses.
    "d2ab-prg2": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG2 (input logic)",
                            switches=0o0002, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110,
                            reader_tape=BINARY_COUNT_PATTERN, printout_halts=True),
    "d2ab-prg3": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG3 (reader)",
                            switches=0o0003, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110,
                            reader_tape=BINARY_COUNT_PATTERN, printout_halts=True),
    # §4.10: PRG10 reads the binary count pattern tape until stopped (§7.1 "continuous"), with SR
    # options "set at any time": SR3 = 1 reads at full speed, SR3 = 0 with random stalls between
    # characters; SR5 = 1 halts on a read error (5707, the bad character in AC; §6.1); SR0 = 1
    # halts at 5717 with the accumulated error count in AC (§6.1). §4.10's "SR6=0 NO HALT ON
    # ERROR" is read as a misprint for SR5 = 0. Observed, it checks from the
    # tape's second loop, and acts on SR0 only then: a wrong character in the first 256 is counted
    # only when it comes round. 768 characters check two loops: 42.3 million instructions with
    # stalls, 30.7 million at full speed.
    "d2ab-prg10": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG10 (reader, random stalls)",
                             switches=0o0010, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                             kl8e_baud=110, reader_tape=BINARY_COUNT_PATTERN, running_switches=0o0100,
                             stop_reads=768, count_halts=frozenset({0o5720}), printout_halts=True),
    "d2ab-prg10-fast": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG10 (reader, full speed)",
                                  switches=0o0010, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                                  kl8e_baud=110, reader_tape=BINARY_COUNT_PATTERN, running_switches=0o0500,
                                  stop_reads=768, count_halts=frozenset({0o5720}), printout_halts=True),
    # §4.8: PRG6 types its title and halts at 0236 for its options. Routine 0 asks for a key and
    # checks that KSF skips on its flag; routine 1 echoes each key and routine 2 types its octal
    # code, each until RUBOUT (§8.7); then the end halt. The user checks that the printout matches
    # the keys (§4.8 note): here the echo must be the keys and the octal lines their codes.
    # 10.8 million instructions.
    "d2ab-prg6": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG6 (keyboard)",
                            switches=0o0006, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110,
                            keys=(("PRESS A KEY", teletype("K")),
                                  ("RUBOUT ENDS ROUTINE.", teletype("PDP-8/E") + bytes([RUBOUT])),
                                  ("RUBOUT ENDS ROUTINE.", teletype("8E") + bytes([RUBOUT]))),
                            expected=("KYBD TEST", "PRESS A KEY", "ECHO TEST", "PDP-8/E",
                                      "OCTAL EQUIVALENT TEST", "0270", "0305", "0377"),
                            printout_halts=True),
    # §4.11: PRG11 asks for three characters and a fourth: RUBOUT for lines at full speed, any
    # other for random stalls between characters. It types lines of the three until SR0 = 1, then
    # asks again when the line is done. Here a line of ABC at full speed, then SR0, and a line of
    # XYZ with stalls ends the run. It has no halts. 14 million instructions.
    "d2ab-prg11": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG11 (printer exerciser)",
                             switches=0o0011, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)), kl8e_baud=110,
                             keys=(("TYPE IN DATA :", teletype("ABC") + bytes([RUBOUT])),
                                   ("TYPE IN DATA :", teletype("XYZ "))),
                             sr_steps=((d2ab_line("ABC"), 0o4000), ("TYPE IN DATA :", 0o0000)),
                             expected=("PRINTER EXERCISER", d2ab_line("ABC"), "TYPE IN DATA :",
                                       d2ab_line("XYZ")),
                             expected_ends=True, printout_halts=True),
    # §4.6: PRG4 types the printer's test patterns (§8.5), which the user checks by eye; here each
    # is checked for what §8.5 documents. Routines 31 to 42 and 45 to 50 are for the KSR35 and
    # KSR37 only (§8.5); observed, they print nothing on the ASR33 selected (§4.1). Routine 1
    # prints "16 groups of ----I" (§8.5); observed, 14 print, so 16 is read as octal. The
    # routines' headings ("CR TEST" and so on) are as observed. 411.2 million instructions.
    "d2ab-prg4": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG4 (printer)",
                            switches=0o0004, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110,
                            expected=("CR TEST", "RIGHT MARGIN TEST", "----I" * 0o16, "SPACE TEST",
                                      "LF TEST", "CHARACTER TESTS",
                                      *(d2ab_line(group) for group in D2AB_PRG4_GROUPS),
                                      *D2AB_PRG4_R43, *D2AB_PRG4_R44),
                            printout_halts=True),
    # §4.7: PRG5 punches a 512-character data block of the binary count pattern, each character
    # followed by its complement, at full speed, reads it back through the punch-to-reader loop,
    # and checks it; then again with stalls between characters, and so on until stopped (§8.6).
    # SR5 = 1, set once it runs, halts on a read error (1452, the bad character in AC); SR5 = 0
    # halts at the end of the block if there were errors (1465, the count in AC). Neither halt is
    # in §6.1; both are read from the code. Observed, a block is 653 characters punched with its
    # leader, sync character, and trailer (§8.6 gives only the data block's 512), so the run
    # passes when the third starts: both blocks punched, read, and checked.
    # 168.6 million instructions.
    "d2ab-prg5": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG5 (punch)",
                            switches=0o0005, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)), kl8e_baud=110,
                            punch_loop=60, running_switches=0o0100, pass_punched=2 * 653 + 1,
                            printout_halts=True),
    # §4.9: PRG7 fills core with data, punches it, and reads and checks it through the punch-to-
    # reader loop, with and without random delays, in 25 routines (§8.8); the data printed is
    # also punched. SR5 = 1 at the 0236 halt halts on a read error (1452, the bad character in
    # AC). §4.9 gives "normal run is with SR=0200, to halt on error", but its option list has
    # SR5 = 1, and observed, SR = 0200 does not halt on a wrong character (it halts at 1465 at
    # the block's end, with the error count in AC, as SR = 0000 does), so 0200 is read as a
    # misprint for 0100. §4.3 and §4.5 give the same SR = 0200 for PRG1 and PRG3, where it
    # selects nothing either. 1,225.6 million instructions, 47.7 to 50.4 million per routine.
    "d2ab-prg7": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG7 (reader, printer, punch)",
                            switches=0o0007, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                            continue_halts=frozenset({0o0237}), continue_switches=0o0100,
                            pass_halts=frozenset({0o0301}), kl8e_baud=110, punch_loop=60,
                            printout_halts=True),
    # §4.12: PRG12 punches the binary count pattern test tape until stopped (§8.11). It has no
    # documented halt; test_d2ab_tapes.py checks what it punches against BINARY_COUNT_PATTERN.
    "d2ab-prg12": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG12 (tape generator)",
                             switches=0o0012, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)), kl8e_baud=110,
                             printout_halts=True),
    "d2ab-prg1-110": Diagnostic("maindec-8e-d2ab", "Teletype KL8 Data Control Test, PRG1 (EIA loop-back, 110 baud)",
                                switches=0o0001, deposits=((0o0020, 0o0000), (0o0021, 0o0304), (0o0022, 0o0110)),
                                continue_halts=frozenset({0o0237}), continue_switches=0o0000,
                                pass_halts=frozenset({0o0301}), kl8e_baud=110, loopback=True,
                                printout_halts=True),
    # §4.1: start at 0200 (IF = DF = 0); it types a banner and "SETUP SR & CONT" and halts (at
    # 2634); then SR06-08 = 0 and SR09-11 = 7 select stacks 0-7, and CONTINUE. It reports the stacks
    # it found and selected (STACK_INFO; observed "8 STACKS IN THIS SYSTEM") and tests in silence.
    # §7: a "5" about every five minutes of real run time (the first after 109,305,776 instructions). It is a
    # time tick, not an end of pass, though Outcome.markers counts it: a run is judged by its errors. §5: error typeouts ("PR LOC ADDR GOOD BAD TEST", "RELOCATION
    # ERROR") and the program continues.
    "d1fb": Diagnostic("maindec-8e-d1fb", "Extended Memory Address Test", markers=frozenset({ord("5") | 0o200}),
                       ignored=NEWLINE, continue_halts=frozenset({0o2635}), continue_switches=0o0007,
                       preamble=True, info_lines=STACK_INFO),
    # No write-up; the archive's note: SR09-11 = the number of fields to check, a "5" after each
    # pass. Same start-up as D1FB (banner, "SETUP SR & CONT", halt at 2632, STACK_INFO).
    "d1bc": Diagnostic("maindec-8e-d1bc", "KM8-E Extended Memory Checkerboard", markers=frozenset({ord("5") | 0o200}),
                       ignored=NEWLINE, continue_halts=frozenset({0o2633}), continue_switches=0o0007,
                       preamble=True, info_lines=STACK_INFO),
}


def dhpca(program: int, what: str, **fields) -> Diagnostic:
    """A MAINDEC-08-DHPCA program (§4): loaded at 0200 and started with SR = its number, with a
    timed PC8E and the console's KL8E. Errors print a line starting "*" (§6.1), after a CR LF."""
    fields.setdefault("switches", program)
    fields.setdefault("pc8e_tape", b"")
    return Diagnostic("maindec-08-dhpca", f"High Speed Reader Punch Test, PRG{program:o} ({what})",
                      ignored=NEWLINE, **fields)


DIAGNOSTICS.update({
    # §4.1: PRG0, the reader logic, with the all-0's tape in a loop; it halts at 0242 for its
    # options (SR = 0000, none) and ends at the program end halt at 0305 (§5.1.1). The PC after
    # each halt is given: §5.1.1's 0242 is the PC after the HLT at 0241, and its 0305 the HLT's own
    # address (PC 0306), as are 4230, 4255, and 4332 (read from the listing). 182 million
    # instructions and 346 s simulated, where §8.1 gives "1 MINUTE 50 SECONDS"; observed, RTN3's own
    # delays take about 182 s and RTN11's 106 s.
    "dhpca-prg0": dhpca(0, "reader logic", pc8e_tape=DHPCA_ALL_ZEROS, pc8e_loop=True,
                        continue_halts=frozenset({0o0242}), continue_switches=0o0000,
                        pass_halts=frozenset({0o0306})),
    # §4.2: PRG1, the punch logic, as PRG0; the tape is checked as its note directs. 157 million
    # instructions, 298 s simulated (§8.1: 45 seconds).
    "dhpca-prg1": dhpca(1, "punch logic", continue_halts=frozenset({0o0242}), continue_switches=0o0000,
                        pass_halts=frozenset({0o0306}), punched_check=dhpca_prg1_tape),
    # §4.3: PRG2 reads the special binary count pattern loop until stopped: SR6 = 0 with random
    # stalls, SR6 = 1 at full speed. The fast run reads the loop about once a second.
    "dhpca-prg2": dhpca(2, "reader, random stalls", pc8e_tape=DHPCA_PATTERN, pc8e_loop=True, pass_seconds=10),
    "dhpca-prg2-fast": dhpca(2, "reader, full speed", switches=0o0042, pc8e_tape=DHPCA_PATTERN,
                             pc8e_loop=True, pass_seconds=2),
    # §4.4: PRG3 punches the pattern until stopped; it is checked against DHPCA_D2G4's source. The
    # fast run passes once the leader, marker, and first block are punched (721 characters).
    "dhpca-prg3": dhpca(3, "punch, random stalls", pass_seconds=40,
                        punched_check=punched_as(DHPCA_LEADER + DHPCA_PATTERN * 8)),
    "dhpca-prg3-fast": dhpca(3, "punch, full speed", switches=0o0043, pass_seconds=16,
                             punched_check=punched_as(DHPCA_LEADER + DHPCA_PATTERN * 8)),
    # §4.5: PRG4 reads and checks PRG3's tape until the reader runs out (3.7 s at 300 characters a
    # second); "DISREGARD ERRORS THAT OCCUR WHEN THE END OF SPECIAL BINARY COUNT PATTERN IS
    # REACHED": here the tape ends after a whole block, and the reader waits.
    "dhpca-prg4": dhpca(4, "punch verify, pattern", pc8e_tape=DHPCA_D2G4, pass_seconds=5),
    # §4.6: PRG5 punches random characters until stopped, after the leader and marker.
    "dhpca-prg5": dhpca(5, "punch, random characters", switches=0o0045, pass_seconds=16,
                        punched_check=punched_as(DHPCA_LEADER, then_any=True)),
    # §4.7: PRG6 reads and checks the tape PRG5 punches (here in its first 10 s on the reference
    # model, about 390 characters after the marker) until the reader runs out.
    "dhpca-prg6": dhpca(6, "punch verify, random characters",
                        pc8e_tape=lambda: after_up_marker(punched_by("dhpca-prg5", 10)), pass_seconds=3),
    # §4.8: PRG7 punches the pattern and reads it back through the punch-to-reader loop, after
    # "about 20 inches (maximum) of blank leader" (200 characters at ten an inch), until an error.
    "dhpca-prg7": dhpca(7, "punch and read, random stalls", pc8e_tape=bytes(200), pc8e_punch_loop=True,
                        pass_seconds=30),
    "dhpca-prg7-fast": dhpca(7, "punch and read, full speed", switches=0o0047, pc8e_tape=bytes(200),
                             pc8e_punch_loop=True, pass_seconds=30),
    # §4.9: PRG10 reads the 1's and 0's tape loop until stopped, for adjusting the read amplifiers.
    "dhpca-prg10": dhpca(0o10, "reader amplifiers", pc8e_tape=DHPCA_ONES_AND_ZEROS, pc8e_loop=True,
                         pass_seconds=5),
    # §4.10: PRG11 punches the code in SR4-11 until stopped, "THE SWITCHES MAY BE CHANGED AT ANY TIME".
    "dhpca-prg11": dhpca(0o11, "punch, switch code", sr_at=((1, 0o0252),), pass_seconds=2,
                         punched_check=dhpca_prg11_tape),
    # §4.11: PRG12 punches the 1's and 0's tape until stopped, at full speed (SR6 = 1).
    "dhpca-prg12": dhpca(0o12, "punch, 1's and 0's", switches=0o0052, pass_seconds=10,
                         punched_check=punched_as(DHPCA_ONES_AND_ZEROS * 16)),
    # §4.12: PRG13 times the reader, 30-second timing (SR1 = 0): after 30 s, SR0 on and off; it
    # types the speed and halts at 4230. The PC04 reads 300 characters a second (sim/io README §8).
    "dhpca-prg13": dhpca(0o13, "reader timing", pc8e_tape=DHPCA_ALL_ZEROS, pc8e_loop=True,
                         sr_at=((30, 0o4013), (30.2, 0o0013)), pass_halts=frozenset({0o4231}),
                         info_lines=(r" RDR SPEED \d{4} CPS",), expected=("RDR SPEED 0300 CPS",)),
    # §4.13: PRG14 times the punch over 60 s, as PRG13; it halts at 4255. 50 characters a second.
    "dhpca-prg14": dhpca(0o14, "punch timing", sr_at=((60, 0o4014), (60.2, 0o0014)),
                         pass_halts=frozenset({0o4256}), info_lines=(r" PCH SPEED \d{4} CPS",),
                         expected=("PCH SPEED 0050 CPS",)),
    # §4.14: PRG15 halts at 4332 for the characters to read (SR0-4) and the stall in ms (SR5-11),
    # here 10 characters and 5 ms, and then reads until stopped.
    "dhpca-prg15": dhpca(0o15, "reader adjustment", pc8e_tape=DHPCA_ALL_ZEROS, pc8e_loop=True,
                         continue_halts=frozenset({0o4333}), continue_switches=(10 << 7) | 5,
                         pass_seconds=2),
})


# MAINDEC-08-DHRKC-H, the RK8E data reliability test, in its accept mode on drive 0 (write-up §4.1,
# §4.4): started at 0200 with SR = 0000, it asks the memory to use, which of drives 0-7 to
# exercise, the mode, and "ARE YOU SURE?", each answered with one key, then writes and reads the
# pack with interrupts until stopped. The console runs at 9600 baud, "ASR-33 TELETYPE OR
# EQUIVALENT" (§2.1). The program clears the keyboard flag before it waits for each answer, so a key
# must arrive after its prompt (the keyboard's line timing gives that). Its prompts, the echoed
# answers, and its end-of-pass report with no hard or soft errors are information lines; any other
# text is an error printout. Drives are untimed, so a run passes on the simulated time it runs with
# no error. Accept mode passes 3 x 10^9 bits per drive (§1), about 3.5 hours on a real RK05; on the
# reference model a pass is about 3.4 billion steps, 7,637 s simulated (test_dhrkc_pass.py).
DHRKC_KEYS = (("(0-7)?", teletype("7")), *((f"DISK{n}?", teletype("Y" if n == 0 else "N")) for n in range(8)),
              ("ACCEPT MODE?", teletype("Y")), ("ARE YOU SURE?", teletype("Y")))
DHRKC_LINES = (r"\x00?", r"\x00?RK8E/RK8L DATA RELIABILITY", r"\x00?EXTENDED R/W MEMORY\(0-7\)\?7",
               r"\x00?EXERCISE DISK[0-7]\?[YN]", r"\x00?ACCEPT MODE\?Y", r"\x00?ARE YOU SURE\?Y",
               r"\x00?DISK [0-7] PASS COMPLETE!", r"\x00?DSK HARD SOFT COMP", r"\x00? [0-7]  0000 0000 \d{4} ")


def dhrkc(seconds: float) -> Diagnostic:
    return Diagnostic("maindec-08-dhrkc", f"RK8E Data Reliability, accept mode on drive 0 ({seconds:g} s)",
                      kl8e_baud=9600, rk8e_drives=1, keys=DHRKC_KEYS, ignored=NEWLINE, info_lines=DHRKC_LINES,
                      expected=("RK8E/RK8L DATA RELIABILITY", "ARE YOU SURE?Y"), pass_seconds=seconds)


DIAGNOSTICS["dhrkc"] = dhrkc(10)
DIAGNOSTICS["dhrkc-long"] = dhrkc(120)


def d2ab_routine(program: str, routine: int, **changes) -> Diagnostic:
    """One routine of a D2AB program (§4.2-§4.5 SR options): at the 0236 halt, SR1 = 1 selects the
    routine in SR6-11 and SR0 = 1 halts at its end (0324, §5.1). Selected, the routine repeats and
    the program never reaches its end halt, so the first routine-end halt is the pass. The program's
    own options are kept, and `changes` replace its other fields."""
    d = DIAGNOSTICS[program]
    return replace(d, title=f"{d.title}, routine {routine:o}",
                   continue_switches=(d.continue_switches or 0) | 0o6000 | routine,
                   pass_halts=frozenset({0o0325}), **changes)


# PRG2 routine 4: the reader's interrupt (§8.3), about 98,000 instructions. Routine 5: the timing
# test, the flag set within 103 ms of KCC (§6.1, halt 3706), about 5.4 million.
DIAGNOSTICS["d2ab-prg2-r4"] = d2ab_routine("d2ab-prg2", 4)
DIAGNOSTICS["d2ab-prg2-r5"] = d2ab_routine("d2ab-prg2", 5)
# PRG4 routine 4: CHARACTER TESTS and its first line, ABC (5.1 million instructions); routines 43
# and 44: all characters (11.0 million) and the worst-case pattern (69.8 million).
DIAGNOSTICS["d2ab-prg4-r4"] = d2ab_routine("d2ab-prg4", 4, expected=("CHARACTER TESTS", d2ab_line("ABC")))
DIAGNOSTICS["d2ab-prg4-r43"] = d2ab_routine("d2ab-prg4", 0o43, expected=D2AB_PRG4_R43)
DIAGNOSTICS["d2ab-prg4-r44"] = d2ab_routine("d2ab-prg4", 0o44, expected=D2AB_PRG4_R44)
# PRG7 routine 0, its shortest (47.7 million instructions).
DIAGNOSTICS["d2ab-prg7-r0"] = d2ab_routine("d2ab-prg7", 0)
# PRG6 routine 1: the echo test alone, typed "PDP-8/E" and RUBOUT.
DIAGNOSTICS["d2ab-prg6-r1"] = replace(
    d2ab_routine("d2ab-prg6", 1), keys=(("RUBOUT ENDS ROUTINE.", teletype("PDP-8/E") + bytes([RUBOUT])),),
    expected=("ECHO TEST", "PDP-8/E"))


@dataclass
class Outcome:
    name: str
    steps: int = 0
    markers: int = 0
    printed: list = field(default_factory=list)
    halt: str | None = None            # description of an error halt or jump to self
    continued: int = 0                 # documented halts continued from
    completed: bool = False            # stopped at a documented end-of-program halt
    error_text: list = field(default_factory=list)
    missing: str | None = None         # the first expected text not printed
    tape_error: str | None = None      # what is wrong with the PC8E's punched tape
    sectors_written: int = 0           # sectors the RK8E's drives have written

    @property
    def passed(self) -> bool:
        return self.halt is None and not self.error_text and self.missing is None and self.tape_error is None

    def summary(self) -> str:
        status = "PASS" if self.passed else "FAIL"
        detail = (f"halt {self.halt}" if self.halt else
                  f"error printout {text(self.error_text)!r}" if self.error_text else
                  f"not printed {self.missing!r}" if self.missing is not None else
                  f"punched tape: {self.tape_error}" if self.tape_error else "")
        return (f"{self.name}: {status} after {self.steps} instructions, {self.markers} pass markers"
                + (f"; {detail}" if detail else "") + f"; printed {text(self.printed)[:120]!r}")


def text(chars) -> str:
    out = []
    for c in chars:
        c &= 0o177
        out.append(chr(c) if 32 <= c < 127 else {10: "\\n", 13: "\\r", 7: "<BEL>", 0: "<NUL>"}.get(c, f"<{c:o}>"))
    return "".join(out)


def classify(d: Diagnostic, chars) -> tuple[int, list]:
    """Split printed characters into a count of pass markers and a list of error text."""
    markers, errors = 0, []
    for c in chars:
        if c in d.markers:
            markers += 1
        elif c not in d.ignored and not d.printout_halts:
            errors.append(c)
    return markers, errors


def prepare(name: str, seed: int = 1) -> tuple[Machine, KL8E]:
    """A machine with the program loaded and started as its write-up directs."""
    d = DIAGNOSTICS[name]
    kl = KL8E(baud=d.kl8e_baud)
    devices = [kl]
    if d.loopback:
        devices.append(LoopbackJumper(kl))
    if d.reader_tape is not None:
        devices.append(PaperTapeReader(kl, d.reader_tape))
    if d.keys:
        devices.append(Keyboard(kl, d.keys))
    if d.punch_loop is not None:
        devices.append(PunchedTapeLoop(kl, d.punch_loop))
    if d.pc8e_tape is not None:
        pc8e = PC8E(d.pc8e_tape() if callable(d.pc8e_tape) else d.pc8e_tape, loop=d.pc8e_loop, timed=True)
        devices.append(pc8e)
        if d.pc8e_punch_loop:
            devices.append(PC8EPunchLoop(pc8e))
    dma = None
    if d.rk8e_drives:
        rk8e = RK8E([RK05(blank_rk05_image()) for _ in range(d.rk8e_drives)])
        devices.append(rk8e)
        dma = DmaArbiter([rk8e])
    m = Machine(load_store(), devices=devices, dma=dma)
    m.core_residue(seed)
    load_tape(m, read_tape(next((PROGRAMS / d.directory).glob("*-pb"))))
    for address, value in d.deposits:
        m.deposit_block(address, [value])
    m.panel.sr = 0o0200
    m.cpu.press("LOAD_ADDRESS")
    m.panel.sr = d.switches
    m.clear()
    m.cont()
    return m, kl


def run(name: str, max_steps: int, seed: int = 1, lockstep: bool = True, stop_after_markers: int | None = None,
        progress=None) -> Outcome:
    """Run until `max_steps` instructions, an error, or `stop_after_markers` pass markers."""
    d = DIAGNOSTICS[name]
    m, kl = prepare(name, seed)
    reader = next((x for x in m.devices if isinstance(x, PaperTapeReader)), None)
    pc8e = next((x for x in m.devices if isinstance(x, PC8E)), None)
    start_ns = m.cpu.elapsed_ns
    sr_at = list(d.sr_at)
    running = stopping = False                 # running_switches set; SR0 set for stop_reads
    expected = InOrder(d.expected)
    switching = InOrder(tuple(prompt for prompt, _ in d.sr_steps))
    outcome = Outcome(name)
    stepper = _LockstepStepper(m) if lockstep else _SimStepper(m)
    seen = 0
    pending = []                               # an incomplete line, for info_lines judging
    quiet = 0                                  # instructions since the last character printed
    self_jumps = 0
    while outcome.steps < max_steps:
        halted, pc, ir = stepper.step()
        outcome.steps += 1
        if d.jump_to_self_errors and ir is not None and ir >> 9 == 0o5 and m.state["PC"] == pc:
            self_jumps += 1
            if self_jumps >= JUMP_TO_SELF_LIMIT:
                outcome.halt = f"jump to self at {pc:04o} {disassemble(ir)}, AC = {m.state['AC']:04o}"
                break
        else:
            self_jumps = 0
        if not (d.preamble and outcome.continued == 0):
            new = kl.printed[seen:]
            if d.info_lines:                       # judge whole lines, so information lines pass
                pending += new
                while LF in pending:
                    i = pending.index(LF)
                    _judge_line(d, pending[:i + 1], outcome)
                    pending = pending[i + 1:]
                quiet = 0 if new else quiet + 1
                if pending and quiet >= QUIET_LINE_STEPS and only_markers(d, pending):
                    _judge_line(d, pending, outcome)   # a marker with no line break after it
                    pending = []
            else:
                markers, errors = classify(d, new)
                outcome.markers += markers
                outcome.error_text += errors
        seen = len(kl.printed)
        if reader is not None:
            if d.running_switches is not None and not running and reader.sent >= 1:
                m.panel.sr, running = d.running_switches, True
            if d.stop_reads is not None and not stopping and reader.sent >= d.stop_reads:
                m.panel.sr, stopping = m.panel.sr | 0o4000, True
        for i in switching.feed(kl.printed):
            m.panel.sr = d.sr_steps[i][1]
        while sr_at and m.cpu.elapsed_ns - start_ns >= sr_at[0][0] * 1_000_000_000:
            m.panel.sr = sr_at.pop(0)[1]
        expected.feed(kl.printed)
        if d.expected_ends and expected.done():
            outcome.completed = True
            break
        if halted:
            if m.state["PC"] in d.count_halts:
                if m.state["AC"] == 0:
                    outcome.completed = True
                else:
                    outcome.halt = f"error count {m.state['AC']:o} at the {pc:04o} count halt"
                break
            if m.state["PC"] in d.pass_halts:
                outcome.completed = True
                break
            if m.state["PC"] in d.continue_halts:
                outcome.continued += 1
                if d.continue_switches is not None:
                    m.panel.sr = d.continue_switches
                m.cont()
                continue
            outcome.halt = f"at {pc:04o} {disassemble(ir)}, AC = {m.state['AC']:04o}"
            break
        if d.pass_punched is not None and len(kl.printed) >= d.pass_punched:
            outcome.completed = True
            break
        if d.pass_seconds is not None and m.cpu.elapsed_ns - start_ns >= d.pass_seconds * 1_000_000_000:
            outcome.completed = True
            break
        if outcome.error_text or (stop_after_markers and outcome.markers >= stop_after_markers):
            break
        if progress and outcome.steps % 100_000 == 0:
            progress(outcome)
    if pending:
        _judge_line(d, pending, outcome)
    expected.feed(kl.printed)
    outcome.missing = expected.missing()
    outcome.printed = list(kl.printed)
    if pc8e is not None and d.punched_check is not None:
        outcome.tape_error = d.punched_check(bytes(pc8e.punched), outcome.completed)
    rk8e = next((x for x in m.devices if isinstance(x, RK8E)), None)
    if rk8e is not None:
        outcome.sectors_written = sum(drive.sectors_written for drive in rk8e.drives)
    return outcome


def punched_by(name: str, seconds: float, seed: int = 1) -> bytes:
    """What a program punches on the PC8E in its first `seconds` of simulated time, run on the
    reference model alone: a tape for another program to read, as an operator would make it."""
    m, _ = prepare(name, seed)
    ref = reference_from(m)
    pc8e = next(x for x in ref.devices if type(x).__name__ == "PC8E")
    while ref.elapsed_ns - m.cpu.elapsed_ns < seconds * 1_000_000_000:
        if ref.step().halted:
            raise RuntimeError(f"{name} halted at {ref.pc:04o} while punching a tape")
    return bytes(pc8e.punched)


class InOrder:
    """Texts that must print in order, each after the previous one, compared in 7 bits."""

    def __init__(self, texts):
        self.texts = tuple(texts)
        self.found = 0                         # texts found
        self.position = 0                      # where the next text may start
        self.searched = 0                      # printed characters already searched

    def done(self) -> bool:
        return self.found == len(self.texts)

    def missing(self):
        return None if self.done() else self.texts[self.found]

    def feed(self, printed) -> list:
        """Search what has printed since the last call: the indexes of the texts found."""
        found = []
        while not self.done() and len(printed) > self.searched:
            wanted = self.texts[self.found]
            start = max(self.position, self.searched - len(wanted) + 1)
            at = "".join(chr(c & 0o177) for c in printed[start:]).find(wanted)
            if at < 0:
                self.searched = len(printed)
                break
            self.position = self.searched = start + at + len(wanted)
            found.append(self.found)
            self.found += 1
        return found


def only_markers(d: Diagnostic, chars) -> bool:
    """Whether an unfinished line holds a marker and nothing but markers and ignored characters."""
    return any(c in d.markers for c in chars) and all(c in d.markers or c in d.ignored for c in chars)


def _judge_line(d: Diagnostic, line, outcome: Outcome):
    body = "".join(chr(c & 0o177) for c in line if c not in NEWLINE)
    if any(re.fullmatch(p, body) for p in d.info_lines):
        return
    markers, errors = classify(d, line)
    outcome.markers += markers
    outcome.error_text += errors


class _LockstepStepper:
    def __init__(self, m):
        self.ls = Lockstep(m)

    def step(self):
        expected, _ = self.ls.step()
        return expected.halted, expected.pc, expected.ir


class _SimStepper:
    """The simulator alone: faster, and the program's own checks still apply."""

    def __init__(self, m):
        self.m = m

    def step(self, max_ts: int = 64):
        cpu, st = self.m.cpu, self.m.state
        pc = st["PC"]                              # the next instruction's address
        for _ in range(max_ts):
            ms = st["MS"]
            ir = st["IR"]
            record = cpu.step_ts()
            if record is None:
                raise RuntimeError("the simulator is halted mid-instruction")
            kind = cpu.boundary_kind(record)
            if kind in ("instruction", "interrupt"):
                return st["RUN"] == 0, pc, (ir if kind == "instruction" else None)
        raise RuntimeError(f"no instruction boundary within {max_ts} timing states")
