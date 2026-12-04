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

from .catalog import (BEL, CR, D2AB_ALL_CHARACTERS, D2AB_ASR33_WORST_CASE, D2AB_PRG4_GROUPS, D2AB_PRG4_R43,
                      D2AB_PRG4_R44, DHPCA_ALL_ZEROS, DHPCA_D2G4, DHPCA_LEADER, DHPCA_ONES_AND_ZEROS,
                      DHPCA_PATTERN, DHPCA_UP_MARKER, DHRKC_KEYS, DHRKC_LINES, DIAGNOSTICS, LF, NEWLINE, NUL,
                      RUBOUT, STACK_INFO, Diagnostic, after_up_marker, d2ab_line, d2ab_routine, dhpca,
                      dhpca_prg1_tape, dhpca_prg11_tape, dhrkc, punched_as, teletype)
from .harness import (PROGRAMS, InOrder, Outcome, classify, judge_line, only_markers, prepare, punched_by, run,
                      text)

__all__ = ["BEL", "CR", "D2AB_ALL_CHARACTERS", "D2AB_ASR33_WORST_CASE", "D2AB_PRG4_GROUPS", "D2AB_PRG4_R43",
           "D2AB_PRG4_R44", "DHPCA_ALL_ZEROS", "DHPCA_D2G4", "DHPCA_LEADER", "DHPCA_ONES_AND_ZEROS", "DHPCA_PATTERN",
           "DHPCA_UP_MARKER", "DHRKC_KEYS", "DHRKC_LINES", "DIAGNOSTICS", "LF", "NEWLINE", "NUL", "PROGRAMS", "RUBOUT",
           "STACK_INFO", "Diagnostic", "InOrder", "Outcome", "after_up_marker", "classify", "d2ab_line",
           "d2ab_routine", "dhpca", "dhpca_prg1_tape", "dhpca_prg11_tape", "dhrkc", "judge_line", "only_markers",
           "prepare", "punched_as", "punched_by", "run", "teletype", "text"]
