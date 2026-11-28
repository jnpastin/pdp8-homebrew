# Documentation and Artifact Checks

## 1. Purpose

Two small checks used while editing the documents and the generated artifacts:

| Tool | Checks |
|---|---|
| `check_links.py` | every relative Markdown link, and its `#anchor`, resolves |
| `json_content_diff.py` | what changed in a generated JSON artifact, ignoring source line references |

Neither reads or changes design content.

---

## 2. Prerequisites

Python 3.10 or later; no packages beyond the standard library.

---

## 3. check_links.py

```text
python -I tools/doc-checks/src/check_links.py [ROOT]
```

- **Input:** ROOT (default: the repository root). It checks every `*.md` under `docs/`, `handoff.md`, and `sim/system/README.md`.
- **Rules:** anchors are formed as GitHub forms them (lowercase, punctuation removed, spaces to hyphens, repeats numbered `-1`, `-2`). Headings inside code fences are not anchors. Links with a scheme (`https:`, `mailto:`) are not checked.
- **Output:** one `BAD page target` line per broken link, then `N links, M bad`.
- **Exit status:** 0 when no link is broken, 1 otherwise.

Run it after any change to `docs/`.

---

## 4. json_content_diff.py

```text
python -I tools/doc-checks/src/json_content_diff.py OLD.json NEW.json [LIMIT]
```

- **Input:** two JSON files, usually a maintained artifact under `rom/microcode/` and a copy taken before a pipeline run.
- **Rules:** keys holding source line numbers (`line`, `lines`, `line_start`, `line_end`, `start_line`, `end_line`) are skipped. A list whose records each have a unique `id`, `name`, `micro_operation`, `field`, `address`, or `heading` is matched by that key, so reordering is not a change.
- **Output:** `N differences`, then up to LIMIT lines (default 60), each `+` (added), `-` (removed), or `~` (changed) with its JSON path.
- **Exit status:** 0 when the files agree, 1 when they differ, 2 on a usage error.

Typical use, when a pipeline stage reports a material change: copy `rom/microcode/v2` aside, run the pipeline, and compare each file with its copy.

---

## 5. Tests

```text
python -m unittest discover -s tools/doc-checks/tests -p "test_*.py"
```

`sim/run_all_tests.py` runs them with the other tool tests.
