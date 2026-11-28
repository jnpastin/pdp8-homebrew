"""Where the ROM-generation tools find their artifacts: the maintained-artifact directory and
the build directory, relative to the repository root.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class Design:
    maintained: PurePosixPath    # promoted artifacts
    build: PurePosixPath         # tool outputs


DESIGN = Design(PurePosixPath("rom/microcode"),
                PurePosixPath("build/simulation_outputs/rom-generation"))
