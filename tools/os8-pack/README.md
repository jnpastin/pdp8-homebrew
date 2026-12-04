# OS/8 Pack Cleaner

## 1. Purpose

Prepares an OS/8 RK05 pack for the repository. OS/8 frees a deleted or edited file's blocks without clearing them, so a pack copied from a working system carries what was deleted. This tool zeroes everything OS/8 never reads, and can replace text a live file holds but does not use. The pack in [`sim/test_programs/os8`](../../sim/test_programs/README.md) was made with it.

---

## 2. Scope

An RK05 pack in SIMH's format ([io README §9](../../sim/io/README.md#9-rk8e)) holds two OS/8 devices, RKA0 from block 0 and RKB0 from block 3248, each with its directory in its blocks 1 to 6. On both, the tool zeroes:

- every block of every free (`<EMPTY>`) extent
- the words of each directory segment after its last entry, which can still hold deleted files' names
- the directory blocks that are not in the segment chain

Live files and directory entries are not changed, so OS/8 lists and reads the pack exactly as before. The directory layout and the RKA0 and RKB0 split were confirmed against OS/8's own `DIR` output for both devices.

`--replace` then rewrites text inside one block, read as OS/8 packed ASCII (three 8-bit characters in two 12-bit words). It is meant for text a live file carries but does not use, such as memory captured when a program was saved. The replacement must be as long as the text, each character keeps its high bit, and only the words holding the replaced characters change.

---

## 3. Prerequisites

Python 3.10 or later, standard library only.

---

## 4. Command Line

```text
python -I tools/os8-pack/src/clean_os8_pack.py INPUT OUTPUT [--replace BLOCK OLD NEW]...
```

| Argument | Meaning |
|---|---|
| `INPUT` | the pack to clean (SIMH RK05 format; a short pack is allowed) |
| `OUTPUT` | the cleaned pack |
| `--replace BLOCK OLD NEW` | replace `OLD` with `NEW` in pack block `BLOCK` (decimal); `OLD` must occur exactly once; may be repeated |

---

## 5. Outputs and Exit Status

On success the cleaned pack is written, and the tool prints, for each device, the free blocks, directory slack words, and unused directory blocks it zeroed, and the length of each replacement. It does not print replaced text.

Exit status is `0` on success and `1` if the input is not an RK05 pack (not whole blocks, or a word wider than 12 bits), a directory segment is malformed or out of place, or a replacement cannot be made. The reason is printed on standard error, and nothing is written.

---

## 6. Testing

```text
python -m unittest discover -s tools/os8-pack/tests -p "test_*.py"
```

The tests build small synthetic packs: a directory with a file and a free extent, slack, and unused segments; packed text with a high bit set; and malformed inputs.
