#!/usr/bin/env python3
"""Compare two generated JSON artifacts, ignoring source line references, so only content changes show.

    python -I tools/doc-checks/src/json_content_diff.py OLD.json NEW.json [LIMIT]

Typical use: copy rom/microcode/v2 aside, run the pipeline, then diff each file against the copy.
Keys named in IGNORE (source line numbers) are skipped; lists of records with a unique id, name,
micro_operation, field, address, or heading are matched by that key, so a reorder is not a change.

Prints "N differences" and up to LIMIT (default 60) lines, each "+" (added), "-" (removed), or
"~" (changed) with its JSON path. Exit status 0 when the artifacts agree, 1 when they differ, and
2 on a usage error.
"""

from __future__ import annotations

import json
import sys

IGNORE = {"line", "lines", "line_start", "line_end", "start_line", "end_line"}


def key_of(x):
    if isinstance(x, dict):
        for k in ("id", "name", "micro_operation", "field", "address", "heading"):
            if k in x and isinstance(x[k], (str, int)):
                return f"{k}={x[k]}"
    return None


def walk(a, b, path, out):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in IGNORE:
                continue
            if k not in a:
                out.append(f"+ {path}.{k} = {json.dumps(b[k])[:200]}")
            elif k not in b:
                out.append(f"- {path}.{k} = {json.dumps(a[k])[:200]}")
            else:
                walk(a[k], b[k], f"{path}.{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        ka, kb = [key_of(x) for x in a], [key_of(x) for x in b]
        if all(ka) and all(kb) and len(set(ka)) == len(ka) and len(set(kb)) == len(kb):
            da, db = dict(zip(ka, a)), dict(zip(kb, b))
            for k in ka:
                if k not in db:
                    out.append(f"- {path}[{k}] = {json.dumps(da[k])[:300]}")
            for k in kb:
                if k not in da:
                    out.append(f"+ {path}[{k}] = {json.dumps(db[k])[:300]}")
                else:
                    walk(da[k], db[k], f"{path}[{k}]", out)
        elif len(a) == len(b):
            for i, (x, y) in enumerate(zip(a, b)):
                walk(x, y, f"{path}[{i}]", out)
        else:
            sa = {json.dumps(strip(x), sort_keys=True) for x in a}
            sb = {json.dumps(strip(x), sort_keys=True) for x in b}
            for x in sorted(sa - sb):
                out.append(f"- {path}[] {x[:300]}")
            for x in sorted(sb - sa):
                out.append(f"+ {path}[] {x[:300]}")
    elif a != b:
        out.append(f"~ {path}: {json.dumps(a)[:150]} -> {json.dumps(b)[:150]}")


def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in IGNORE}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def differences(old, new) -> list[str]:
    """Every content difference between two parsed JSON documents."""
    out: list[str] = []
    walk(old, new, "", out)
    return out


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) not in (2, 3):
        print("usage: json_content_diff.py OLD.json NEW.json [LIMIT]", file=sys.stderr)
        return 2
    old, new = (json.load(open(p, encoding="utf-8")) for p in argv[:2])
    limit = int(argv[2]) if len(argv) == 3 else 60
    out = differences(old, new)
    print(f"{len(out)} differences")
    for line in out[:limit]:
        print(" ", line)
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
