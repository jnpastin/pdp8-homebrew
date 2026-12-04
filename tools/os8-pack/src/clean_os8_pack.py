"""Clean an OS/8 RK05 pack for publication: zero what OS/8 never reads, and replace given text.

    python -I tools/os8-pack/src/clean_os8_pack.py INPUT OUTPUT [--replace BLOCK OLD NEW]...

An RK05 pack in SIMH's format (sim/io README §9) holds two OS/8 devices, RKA0 from block 0 and RKB0
from block 3248, each with its directory in its blocks 1 to 6. Deleting or editing a file frees its
blocks without clearing them, so a pack keeps what was deleted. This tool zeroes, on both devices:

- every block of every free (<EMPTY>) extent
- the words of each directory segment after its last entry
- the directory blocks that are not in the segment chain

Live files and directory entries are not changed. --replace then rewrites text inside one block,
for text a live file holds that the program does not use: OLD must occur exactly once in BLOCK, read
as OS/8 packed ASCII from the block's first word, and NEW must be as long.

Exit status: 0 on success; 1 if the input is not an RK05 pack, a directory is malformed, or a
replacement cannot be made. Nothing is written on failure.
"""

from __future__ import annotations

import argparse
import sys
from array import array
from pathlib import Path

BLOCK_WORDS = 256
PACK_BLOCKS = 203 * 2 * 16
DEVICES = (("RKA0", 0), ("RKB0", 3248))
DIRECTORY_BLOCKS = range(1, 7)


class PackError(Exception):
    """The pack cannot be cleaned as asked."""


def signed(word: int) -> int:
    return word - 0o10000 if word & 0o4000 else word


def read_pack(path: Path) -> array:
    data = path.read_bytes()
    if len(data) % (2 * BLOCK_WORDS) or len(data) > 2 * BLOCK_WORDS * PACK_BLOCKS:
        raise PackError(f"{path}: {len(data)} bytes is not a whole number of RK05 blocks")
    pack = array("H")
    pack.frombytes(data)
    if sys.byteorder != "little":
        pack.byteswap()
    if max(pack, default=0) > 0o7777:
        raise PackError(f"{path}: a word exceeds 12 bits; not a SIMH RK05 pack")
    return pack


def write_pack(pack: array, path: Path) -> None:
    out = array("H", pack)
    if sys.byteorder != "little":
        out.byteswap()
    path.write_bytes(out.tobytes())


def directory(pack: array, base: int):
    """The segments of the OS/8 directory at device block `base`: for each, its block, the extents
    it lists as (name or None for free, first block, length), and the word after its last entry.
    A segment's header is -(entries), the first file's block, the next segment (0 for none), the
    tentative-file word, and -(extra words per file entry); a file entry is a 4-word name, the
    extra words, and -(length); a free entry is 0 and -(length)."""
    segments, segment = [], 1
    while segment:
        if segment not in DIRECTORY_BLOCKS or any(s == segment for s, _, _ in segments):
            raise PackError(f"device at block {base}: directory segment {segment} is out of place")
        start = (base + segment) * BLOCK_WORDS
        words = pack[start:start + BLOCK_WORDS]
        if len(words) < BLOCK_WORDS:
            raise PackError(f"device at block {base}: directory segment {segment} is past the pack's end")
        entries, block, following, extra = -signed(words[0]), words[1], words[2], -signed(words[4])
        extents, i = [], 5
        for _ in range(entries):
            if i + 1 >= BLOCK_WORDS:
                raise PackError(f"device at block {base}: directory segment {segment} overflows its block")
            if words[i] == 0:
                name, length, i = None, -signed(words[i + 1]), i + 2
            else:
                name = "".join(sixbit_pair(w) for w in words[i:i + 3]) + "." + sixbit_pair(words[i + 3])
                length, i = -signed(words[i + 4 + extra]), i + 5 + extra
            extents.append((name, block, length))
            block += length
        segments.append((segment, extents, i))
        segment = following
    return segments


def sixbit_pair(word: int) -> str:
    return "".join(chr(c + 0o100 if c < 0o40 else c) for c in (word >> 6, word & 0o77) if c)


def zero_unread(pack: array) -> dict:
    """Zero each device's free extents, directory slack, and unused directory blocks. Returns, per
    device, the counts zeroed."""
    report = {}
    for label, base in DEVICES:
        if (base + max(DIRECTORY_BLOCKS)) * BLOCK_WORDS >= len(pack):
            continue                                    # the pack ends before this device
        free = slack = 0
        segments = directory(pack, base)
        for segment, extents, end in segments:
            for name, block, length in extents:
                if name is None:
                    zero(pack, (base + block) * BLOCK_WORDS, length * BLOCK_WORDS)
                    free += length
            zero(pack, (base + segment) * BLOCK_WORDS + end, BLOCK_WORDS - end)
            slack += BLOCK_WORDS - end
        used = {segment for segment, _, _ in segments}
        unused = [s for s in DIRECTORY_BLOCKS if s not in used]
        for segment in unused:
            zero(pack, (base + segment) * BLOCK_WORDS, BLOCK_WORDS)
        report[label] = {"free blocks": free, "slack words": slack, "unused directory blocks": unused}
    return report


def zero(pack: array, first: int, count: int) -> None:
    for i in range(first, min(first + count, len(pack))):
        pack[i] = 0


def packed_character(pack: array, block: int, k: int) -> int:
    """Character k of a block read as OS/8 packed ASCII: words a, b hold three 8-bit characters,
    the low eight bits of a, the low eight of b, and the high four of a over the high four of b."""
    a, b = pack[block * BLOCK_WORDS + 2 * (k // 3)], pack[block * BLOCK_WORDS + 2 * (k // 3) + 1]
    return (a & 0o377, b & 0o377, ((a >> 8) << 4) | (b >> 8))[k % 3]


def set_packed_character(pack: array, block: int, k: int, c: int) -> None:
    ia = block * BLOCK_WORDS + 2 * (k // 3)
    ib = ia + 1
    if k % 3 == 0:
        pack[ia] = (pack[ia] & 0o7400) | c
    elif k % 3 == 1:
        pack[ib] = (pack[ib] & 0o7400) | c
    else:
        pack[ia] = (pack[ia] & 0o377) | ((c >> 4) << 8)
        pack[ib] = (pack[ib] & 0o377) | ((c & 0o17) << 8)


def replace_text(pack: array, block: int, old: str, new: str) -> None:
    """Replace `old` with `new` in a block's packed text; each character keeps its high bit."""
    if len(old) != len(new):
        raise PackError("a replacement must be as long as the text it replaces")
    if (block + 1) * BLOCK_WORDS > len(pack):
        raise PackError(f"block {block} is past the pack's end")
    characters = BLOCK_WORDS // 2 * 3
    text = "".join(chr(packed_character(pack, block, k) & 0o177) for k in range(characters))
    if text.count(old) != 1:
        raise PackError(f"the text occurs {text.count(old)} times in block {block}, not once")
    at = text.index(old)
    for k, ch in enumerate(new, start=at):
        set_packed_character(pack, block, k, (packed_character(pack, block, k) & 0o200) | ord(ch))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--replace", nargs=3, action="append", default=[], metavar=("BLOCK", "OLD", "NEW"),
                        help="replace text in a block (OS/8 packed ASCII); may be repeated")
    args = parser.parse_args(argv)
    try:
        pack = read_pack(args.input)
        zeroed = zero_unread(pack)
        for block, old, new in args.replace:
            replace_text(pack, int(block), old, new)
    except PackError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    write_pack(pack, args.output)
    for label, counts in zeroed.items():
        print(f"{label}: zeroed {counts['free blocks']} free blocks, {counts['slack words']} words of "
              f"directory slack, unused directory blocks {counts['unused directory blocks']}")
    for block, old, _ in args.replace:
        print(f"block {block}: replaced {len(old)} characters")
    return 0


if __name__ == "__main__":
    sys.exit(main())
