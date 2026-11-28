"""Tests for the control design's paths in design.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import design  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]


class DesignTests(unittest.TestCase):
    def test_paths(self) -> None:
        self.assertEqual(str(design.DESIGN.maintained), "rom/microcode")
        self.assertEqual(str(design.DESIGN.build), "build/simulation_outputs/rom-generation")

    def test_maintained_artifacts_exist(self) -> None:
        self.assertTrue((ROOT / design.DESIGN.maintained / "control-word-schema.json").exists())


if __name__ == "__main__":
    unittest.main()
