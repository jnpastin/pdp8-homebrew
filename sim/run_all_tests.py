#!/usr/bin/env python3
"""Run every test suite.

    python sim/run_all_tests.py                 # every suite
    python sim/run_all_tests.py --quick         # skip the system suite (about 6 minutes)
    python sim/run_all_tests.py --build         # first pack the control store (pipeline dry run)
    PDP8_LONG_TESTS=1 python sim/run_all_tests.py   # also D2AB timing and a DHRKC pass (use PyPy)
    PDP8_FULL_PASSES=short python sim/run_all_tests.py   # also MAINDEC full passes, about 15 min
                                                         # (long: about 4.5 hours; all: about a day; PyPy)

The tool tests, the documentation link check, and the simulator suites run in turn. Exit status 0
when every suite passes.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UNIT_SUITES = ("sim/cpu", "sim/memory", "sim/reference", "sim/io")


def run(label: str, command: list, cwd: Path, env: dict) -> bool:
    start = time.time()
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    tail = (result.stdout + result.stderr).strip().splitlines()
    summary = next((line for line in reversed(tail) if line.startswith(("OK", "FAILED"))),
                   tail[-1] if tail else "?")
    ran = next((line for line in reversed(tail) if line.startswith("Ran ")), "")
    ok = result.returncode == 0
    print(f"  {label:<40} {summary:<28} {ran:<28} {time.time() - start:6.0f} s", flush=True)
    if not ok:
        print("\n".join("    " + line for line in tail[-30:]))
    return ok


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--quick", action="store_true", help="skip the system suite")
    parser.add_argument("--build", action="store_true", help="pack the control store first")
    parser.add_argument("--no-tools", action="store_true", help="skip the tool tests and the link check")
    args = parser.parse_args(argv)
    python = sys.executable
    ok = True

    if args.build:
        print("Packing")
        ok &= run("pipeline --dry-run", [python, "tools/rom-generation/pipeline/src/run_pipeline.py",
                                         "--dry-run"], REPO, dict(os.environ))
    if not args.no_tools:
        print("Tools")
        tools = [*sorted((REPO / "tools" / "rom-generation").iterdir()),
                 REPO / "tools" / "doc-checks", REPO / "tools" / "timing-budget", REPO / "tools" / "os8-pack"]
        for tool in tools:
            if (tool / "tests").is_dir():
                ok &= run(tool.name, [python, "-m", "unittest", "discover", "-s", str(tool / "tests"),
                                      "-p", "test_*.py"], REPO, dict(os.environ))
        ok &= run("doc links", [python, "-I", "tools/doc-checks/src/check_links.py"], REPO, dict(os.environ))
    env = dict(os.environ)
    print("Simulator")
    for suite in UNIT_SUITES:
        ok &= run(suite, [python, "-m", "unittest", "discover", "-s", f"{suite}/tests"], REPO, env)
    if not args.quick:
        ok &= run("sim/system", [python, "-m", "unittest", "discover", "-s", "."],
                  REPO / "sim" / "system" / "tests", env)
    print("\nAll suites passed." if ok else "\nFAILURES above.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
