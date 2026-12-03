"""DEC MAINDEC-8E diagnostics run in lock-step to a complete pass, in parallel.

The regression suite (test_maindec.py) bounds each program at 25,000 instructions. These runs go
on to each program's first pass marker, end typeout, or end-of-program halt, so every test the
program makes is made once, on the simulated control design, and checked against the reference
model on every instruction. Each program runs in its own process, one per core.

Opt-in, by PDP8_FULL_PASSES (PyPy recommended). Each program prints one line as it finishes: its
identifier, title, and PASS or FAIL. Between those, a status every minute names the programs
still running, so a long run is never silent: on a terminal one line rewritten in place, and
otherwise a new line each minute. The system is kept from sleeping for the whole run, so it keeps
going while unattended (stay_awake). Lock-step runs about 22,000 instructions/s in
one process, and about 12,000 per process with every core busy:

- `short`: D0CC to D0JC (0.7 to 4.6 million instructions each), D1EC (10.3 million), and D2AB
  PRG2 routine 5, the reader timing test (5.4 million), and D2AB PRG6 routine 1, the echo test
  typed from a script (4.6 million), and D2AB PRG4 routine 4, a line of ABC checked against
  the write-up (5.1 million). About 15 minutes, bounded by D1EC.
- `long`: also D1HA (92.5 million), D1FB to its first time tick (109.3 million), D1BC (125
  million), D1AA (127 million), D2AB PRG0 (about 32 million), whose timing routines then run on
  the microcoded CPU rather than only on the reference model (test_d2ab_timing.py), and D2AB PRG1
  with the loop-back jumper, at 1200 baud (12.1 million) and 110 baud (145.2 million), and D2AB
  PRG2 with the Teletype reader (75.3 million), and D2AB PRG10 reading 768 characters with
  random stalls (42.3 million) and at full speed (30.7 million), judged by its error count
  halt, D2AB PRG6 (11.0 million) and PRG11 (14.3 million) typed from a script and judged by
  their printout, D2AB PRG4 routines 43 (11.1 million) and 44 (69.4 million), and D2AB PRG5
  (168.6 million) and PRG7 routine 0 (47.8 million) with the punch-to-reader loop. About 4
  hours, bounded by D2AB PRG5.
- `all`: also D2AB PRG3 with the Teletype reader (487.6 million), all of D2AB PRG4 (411.2
  million), and all of D2AB PRG7 (1,225.6 million). About a day, bounded by PRG7.

Any other non-empty value fails the suite (FullPassesMode), rather than skipping every run.

Not run: DHPCA, the PC8-E reader/punch test, not yet run against the PC8E model
(sim/test_programs/README.md).
"""

import contextlib
import os
import shutil
import subprocess
import sys
import time
import unittest
import unittest.mock
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdp8_system import maindec  # noqa: E402

MODE = os.environ.get("PDP8_FULL_PASSES", "").strip().lower()
MODES = ("short", "long", "all")
# While programs run, a status every KEEPALIVE seconds names those still running, so a run of
# hours is never silent (some hosts stop a background job that prints nothing). On a terminal it is
# one line rewritten in place; otherwise (a pipe or a file) it is a new line each time.
KEEPALIVE = 60


@contextlib.contextmanager
def stay_awake(out):
    """Keep the system from sleeping while the programs run, and release it afterwards, even on an
    error. A run of hours otherwise pauses when the machine sleeps. The display may still turn off
    or lock, which does not stop the run.

    - Windows: SetThreadExecutionState (ES_CONTINUOUS | ES_SYSTEM_REQUIRED), released on exit.
    - macOS: caffeinate -i, held until this process exits.
    - Linux: systemd-inhibit, where present; otherwise the run says sleep is not prevented."""
    held = None
    if sys.platform == "win32":
        import ctypes
        kernel32 = ctypes.windll.kernel32
        if kernel32.SetThreadExecutionState(0x80000001):        # CONTINUOUS | SYSTEM_REQUIRED
            held = "SetThreadExecutionState"
    elif sys.platform == "darwin" and shutil.which("caffeinate"):
        process = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        held = "caffeinate"
    elif shutil.which("systemd-inhibit"):
        process = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle", "--who=pdp8-homebrew",
                                    "--why=MAINDEC full passes", "sleep", "infinity"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        held = "systemd-inhibit"
    out.line(f"       keeping the system awake ({held})" if held
             else "       note: system sleep is not prevented on this platform; a sleep pauses the run")
    try:
        yield held
    finally:
        if held == "SetThreadExecutionState":
            kernel32.SetThreadExecutionState(0x80000000)        # CONTINUOUS: release
        elif held:
            process.terminate()
            process.wait()


class Status:
    """The results, one line each, and the still-running status, on `stream`."""

    def __init__(self, stream=sys.stderr):
        self.stream = stream
        self.live = stream.isatty()
        self.width = 0                    # the status line now shown, on a terminal

    def _clear(self):
        if self.width:
            self.stream.write("\r" + " " * self.width + "\r")
            self.width = 0

    def line(self, text):
        self._clear()
        self.stream.write(text + "\n")
        self.stream.flush()

    def status(self, text):
        if not self.live:
            return self.line(text)
        self._clear()
        self.stream.write(text)
        self.width = len(text)
        self.stream.flush()

    def done(self):
        self._clear()
        self.stream.flush()

# (name, instruction limit, what ends the pass). Limits are about 1.3 times the pass length
# observed on the reference model (maindec.DIAGNOSTICS comments).
SHORT = (
    ("d0cc", 800_000, "text SIMAD"),        # end typeout after 737,358 instructions
    ("d0db", 1_600_000, "marker"),
    ("d0eb", 3_700_000, "marker"),
    ("d0fc", 4_300_000, "marker"),
    ("d0gc", 3_200_000, "marker"),
    ("d0hc", 5_400_000, "marker"),
    ("d0ib", 4_900_000, "marker"),
    ("d0jc", 6_000_000, "marker"),
    ("d1ec", 13_500_000, "marker"),         # first "EC" after 10,335,681 instructions
    ("d2ab-prg2-r5", 7_100_000, "end halt"),  # 5,429,450 instructions: the reader timing test
    ("d2ab-prg6-r1", 6_000_000, "end halt"),  # 4,627,274 instructions: the keyboard echo test
    ("d2ab-prg4-r4", 6_700_000, "end halt"),  # 5,096,638 instructions: CHARACTER TESTS, ABC
)
LONG = (
    ("d1ha", 120_000_000, "marker"),        # first bell after 92,510,728 instructions
    ("d1fb", 140_000_000, "marker"),        # first "5" (a time tick) after 109,305,776 instructions
    ("d1bc", 165_000_000, "marker"),        # first pass "5" after 125,006,147 instructions
    ("d1aa", 165_000_000, "marker"),        # first "5" after 127,159,300 instructions
    ("d2ab-prg0", 60_000_000, "end halt"),  # about 32 million
    ("d2ab-prg1", 16_000_000, "end halt"),  # 12,125,333 instructions
    ("d2ab-prg1-110", 189_000_000, "end halt"),  # 145,221,908 instructions
    ("d2ab-prg2", 98_000_000, "end halt"),  # 75,323,226 instructions, with the Teletype reader
    ("d2ab-prg10", 55_000_000, "end halt"),  # 42,337,453 instructions: 768 characters, with stalls
    ("d2ab-prg10-fast", 40_000_000, "end halt"),  # 30,715,778 instructions: at full speed
    ("d2ab-prg6", 14_300_000, "end halt"),  # 10,958,026 instructions, typed from a script
    ("d2ab-prg11", 18_600_000, "end halt"),  # 14,300,133 instructions, to its last expected line
    ("d2ab-prg4-r43", 14_400_000, "end halt"),  # 11,052,772 instructions: all characters
    ("d2ab-prg4-r44", 90_000_000, "end halt"),  # 69,361,891 instructions: the worst-case pattern
    ("d2ab-prg5", 220_000_000, "end halt"),  # 168,618,961 instructions: two blocks punched and read
    ("d2ab-prg7-r0", 62_000_000, "end halt"),  # 47,760,029 instructions, with the punch-to-reader loop
)
ALL = (
    ("d2ab-prg3", 640_000_000, "end halt"),  # 487,614,565 instructions, with the Teletype reader
    ("d2ab-prg4", 535_000_000, "end halt"),  # 411,181,048 instructions, every printer pattern
    ("d2ab-prg7", 1_600_000_000, "end halt"),  # 1,225,641,808 instructions, 25 routines
)


def selected():
    if MODE == "short":
        return SHORT
    if MODE == "long":
        return SHORT + LONG
    if MODE == "all":
        return SHORT + LONG + ALL
    return ()


def run_one(job):
    """One program, in a worker process: returns its outcome and wall time."""
    name, limit, end = job
    start = time.time()
    outcome = maindec.run(name, limit, stop_after_markers=1 if end == "marker" else None)
    return outcome, time.time() - start


def passed(end, outcome) -> bool:
    """Whether a run met its pass condition: no error, and its marker, end halt, or end text."""
    if not outcome.passed:
        return False
    if end == "marker":
        return outcome.markers >= 1
    if end == "end halt":
        return bool(outcome.completed)
    return end.split()[1] in maindec.text(outcome.printed)


def identifier(name: str) -> str:
    """DEC's program code without its revision letter: d0eb -> D0E."""
    return name[:3].upper()


@unittest.skipUnless(selected(), "set PDP8_FULL_PASSES=short, long, or all to run (PyPy recommended)")
class FullPasses(unittest.TestCase):
    def test_programs(self):
        jobs = selected()
        results, start, out = {}, time.time(), Status()
        out.line("")
        with stay_awake(out), ProcessPoolExecutor(max_workers=min(len(jobs), os.cpu_count() or 1)) as pool:
            pending = {pool.submit(run_one, job): job for job in jobs}
            while pending:
                done, _ = wait(pending, timeout=KEEPALIVE, return_when=FIRST_COMPLETED)
                for future in done:
                    name, _, end = job = pending.pop(future)
                    outcome, seconds = results[job] = future.result()
                    ok = passed(end, outcome)
                    title = maindec.DIAGNOSTICS[name].title
                    out.line(f"  {identifier(name):<4} {title:<54} {'PASS' if ok else 'FAIL'}")
                    if not ok:
                        out.line(f"       {outcome.summary()[:150]} ({seconds:.0f} s)")
                if not done:
                    running = ", ".join(identifier(job[0]) for job in pending.values())
                    out.status(f"       still running after {(time.time() - start) / 60:.0f} min: {running}")
        out.done()
        for job in jobs:
            name, _, end = job
            outcome, _ = results[job]
            with self.subTest(program=name):
                self.assertTrue(passed(end, outcome), outcome.summary())



class FullPassesMode(unittest.TestCase):
    def test_mode_is_known(self):
        # A misspelt mode would otherwise skip every full pass as if none were asked for.
        self.assertIn(MODE, ("",) + MODES,
                      f"PDP8_FULL_PASSES={MODE!r} is not a mode: use short, long, or all")


class StayAwakeTests(unittest.TestCase):
    """stay_awake, without running any program."""

    class Quiet:
        def __init__(self):
            self.lines = []

        def line(self, text):
            self.lines.append(text)

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_windows_holds_and_releases(self):
        import ctypes
        kernel32 = ctypes.windll.kernel32
        with stay_awake(self.Quiet()) as held:
            self.assertEqual(held, "SetThreadExecutionState")
            # Setting the same state returns the previous one: the hold is in place.
            self.assertEqual(kernel32.SetThreadExecutionState(0x80000001) & 0xFFFFFFFF, 0x80000001)
        self.assertEqual(kernel32.SetThreadExecutionState(0x80000000) & 0xFFFFFFFF, 0x80000000)

    def check_command(self, platform, tool, expected):
        process = unittest.mock.Mock()
        with unittest.mock.patch.object(sys, "platform", platform),                 unittest.mock.patch.object(shutil, "which", lambda name: name if name == tool else None),                 unittest.mock.patch.object(subprocess, "Popen", return_value=process) as popen:
            with self.assertRaises(RuntimeError):               # released even on an error
                with stay_awake(self.Quiet()) as held:
                    self.assertEqual(held, tool)
                    raise RuntimeError
        self.assertEqual(popen.call_args.args[0][:len(expected)], expected)
        process.terminate.assert_called_once()

    def test_macos_uses_caffeinate(self):
        self.check_command("darwin", "caffeinate", ["caffeinate", "-i", "-w"])

    def test_linux_uses_systemd_inhibit(self):
        self.check_command("linux", "systemd-inhibit", ["systemd-inhibit", "--what=sleep:idle"])

    def test_without_a_tool_the_run_says_so(self):
        out = self.Quiet()
        with unittest.mock.patch.object(sys, "platform", "linux"),                 unittest.mock.patch.object(shutil, "which", lambda name: None):
            with stay_awake(out) as held:
                self.assertIsNone(held)
        self.assertIn("not prevented", out.lines[0])

if __name__ == "__main__":
    unittest.main()
