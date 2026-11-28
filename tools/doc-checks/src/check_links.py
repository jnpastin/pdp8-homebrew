#!/usr/bin/env python3
"""Check every relative Markdown link, and its #anchor, in the repository's Markdown pages.

    python -I tools/doc-checks/src/check_links.py [ROOT]

ROOT defaults to the repository root. The pages checked are every *.md file under docs/, the
top-level handoff.md, and sim/system/README.md. Anchors follow
GitHub's rules: lowercase, punctuation removed, spaces to hyphens, repeats numbered. Links with a
scheme (https:, mailto:) are not checked.

Prints one "BAD page target" line per broken link, then "N links, M bad". Exit status 0 when no
link is broken, 1 otherwise.
"""

from __future__ import annotations

import collections
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LINK = re.compile(r"\]\(([^)\s]+)\)")


def anchors(text: str) -> set[str]:
    """The heading anchors GitHub generates for a Markdown page."""
    seen, out, fence = collections.Counter(), set(), False
    for line in text.split("\n"):
        if line.startswith("```"):
            fence = not fence
        m = None if fence else re.match(r"#{1,6}\s+(.*?)\s*$", line)
        if m:
            s = re.sub(r"\s", "-", re.sub(r"[^\w\s-]", "", re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", m[1]).lower()))
            out.add(s if not seen[s] else f"{s}-{seen[s]}")
            seen[s] += 1
    return out


def pages(root: Path) -> list[Path]:
    found = sorted((root / "docs").rglob("*.md"))
    found += [p for p in (root / "handoff.md", root / "sim" / "system" / "README.md") if p.exists()]
    return found


def check(root: Path) -> tuple[int, list[tuple[str, str]]]:
    """Return the number of links checked and the (page, target) pairs that are broken."""
    n, bad = 0, []
    for p in pages(root):
        for t in LINK.findall(p.read_text(encoding="utf-8")):
            if re.match(r"\w+:", t):
                continue
            n += 1
            path, _, a = t.partition("#")
            q = (p.parent / path) if path else p
            if not q.exists() or (a and q.suffix == ".md" and a not in anchors(q.read_text(encoding="utf-8"))):
                bad.append((p.relative_to(root).as_posix(), t))
    return n, bad


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    root = Path(argv[0]).resolve() if argv else REPO
    n, bad = check(root)
    for page, target in bad:
        print("BAD", page, target)
    print(n, "links,", len(bad), "bad")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
