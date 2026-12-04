"""clean_os8_pack on small synthetic packs: what is zeroed, what is kept, and text replacement."""

import contextlib
import io
import sys
import tempfile
import unittest
from array import array
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import clean_os8_pack as C  # noqa: E402

FILE, FREE, JUNK = 0o1234, 0o5252, 0o7070


def pack_with_directory():
    """A full-size pack whose RKA0 directory (segment 1, no others) lists AB.CD in blocks 7-8 and a
    free extent in blocks 9-11; every data block, the directory slack, and segments 2-6 hold data."""
    pack = array("H", bytes(2 * C.BLOCK_WORDS * C.PACK_BLOCKS))
    neg = lambda n: -n & 0o7777
    segment = [neg(2), 7, 0, 0, neg(1),
               0o0102, 0, 0, 0o0304, 0, neg(2),            # AB.CD: name, one extra word, -length
               0, neg(3)]                                   # free: 0, -length
    pack[C.BLOCK_WORDS:C.BLOCK_WORDS + len(segment)] = array("H", segment)
    for i in range(len(segment), C.BLOCK_WORDS):
        pack[C.BLOCK_WORDS + i] = JUNK                     # slack after the last entry
    for block in range(2, 7):
        pack[block * C.BLOCK_WORDS:(block + 1) * C.BLOCK_WORDS] = array("H", [JUNK] * C.BLOCK_WORDS)
    for block, value in ((7, FILE), (8, FILE), (9, FREE), (10, FREE), (11, FREE)):
        pack[block * C.BLOCK_WORDS:(block + 1) * C.BLOCK_WORDS] = array("H", [value] * C.BLOCK_WORDS)
    return pack, len(segment)


def block_values(pack, block):
    return set(pack[block * C.BLOCK_WORDS:(block + 1) * C.BLOCK_WORDS])


def write_text(pack, block, text):
    for k, ch in enumerate(text):
        C.set_packed_character(pack, block, k, ord(ch))


def read_text(pack, block, n):
    return "".join(chr(C.packed_character(pack, block, k) & 0o177) for k in range(n))


class Directory(unittest.TestCase):
    def test_lists_files_and_free_extents(self):
        pack, end = pack_with_directory()
        [(segment, extents, after)] = C.directory(pack, 0)
        self.assertEqual((segment, extents, after), (1, [("AB.CD", 7, 2), (None, 9, 3)], end))

    def test_a_segment_outside_blocks_1_to_6_is_refused(self):
        pack, _ = pack_with_directory()
        pack[C.BLOCK_WORDS + 2] = 7                         # next segment: block 7
        with self.assertRaises(C.PackError):
            C.directory(pack, 0)


class ZeroUnread(unittest.TestCase):
    def test_free_extents_slack_and_unused_segments_are_zeroed_and_files_kept(self):
        pack, end = pack_with_directory()
        report = C.zero_unread(pack)
        self.assertEqual(report["RKA0"], {"free blocks": 3, "slack words": C.BLOCK_WORDS - end,
                                          "unused directory blocks": [2, 3, 4, 5, 6]})
        self.assertEqual((block_values(pack, 7), block_values(pack, 8)), ({FILE}, {FILE}))
        self.assertEqual([block_values(pack, b) for b in (9, 10, 11)], [{0}] * 3)
        self.assertEqual(set(pack[C.BLOCK_WORDS + end:2 * C.BLOCK_WORDS]), {0})
        self.assertNotEqual(set(pack[C.BLOCK_WORDS:C.BLOCK_WORDS + end]), {0})   # the entries stay
        self.assertEqual([block_values(pack, b) for b in range(2, 7)], [{0}] * 5)

    def test_a_pack_that_ends_before_rkb0_is_cleaned_on_rka0_only(self):
        pack, _ = pack_with_directory()
        del pack[3248 * C.BLOCK_WORDS:]
        self.assertEqual(list(C.zero_unread(pack)), ["RKA0"])


class ReplaceText(unittest.TestCase):
    def test_replacement_keeps_the_text_around_it_and_each_high_bit(self):
        pack = array("H", bytes(2 * C.BLOCK_WORDS * 20))
        write_text(pack, 12, "MADE BY someone@host ON A DAY")
        C.set_packed_character(pack, 12, 8, ord("s") | 0o200)       # one character with bit 8 set
        C.replace_text(pack, 12, "someone@host", "user@nowhere")
        self.assertEqual(read_text(pack, 12, 29), "MADE BY user@nowhere ON A DAY")
        self.assertEqual(C.packed_character(pack, 12, 8), ord("u") | 0o200)

    def test_refusals(self):
        pack = array("H", bytes(2 * C.BLOCK_WORDS * 20))
        write_text(pack, 3, "AB AB")
        for old, new in (("AB", "XYZ"), ("CD", "XY"), ("AB", "XY")):  # length, absent, twice
            with self.subTest(old=old, new=new), self.assertRaises(C.PackError):
                C.replace_text(pack, 3, old, new)


class Files(unittest.TestCase):
    def test_round_trip_and_refusals(self):
        with tempfile.TemporaryDirectory() as d:
            good, odd, wide = Path(d) / "good.rk05", Path(d) / "odd.rk05", Path(d) / "wide.rk05"
            pack = array("H", [0o7777] * C.BLOCK_WORDS)
            C.write_pack(pack, good)
            self.assertEqual(C.read_pack(good), pack)
            odd.write_bytes(bytes(3))
            wide.write_bytes(bytes([0, 0o20]) * C.BLOCK_WORDS)          # 010000: 13 bits
            for path in (odd, wide):
                with self.subTest(path=path.name), self.assertRaises(C.PackError):
                    C.read_pack(path)

    def test_main_writes_nothing_when_a_replacement_fails(self):
        with tempfile.TemporaryDirectory() as d:
            source, output = Path(d) / "in.rk05", Path(d) / "out.rk05"
            pack, _ = pack_with_directory()
            C.write_pack(pack, source)
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(C.main([str(source), str(output), "--replace", "7", "ABSENT", "ABSENT"]), 1)
                self.assertFalse(output.exists())
                self.assertEqual(C.main([str(source), str(output)]), 0)
            self.assertIn("occurs 0 times", err.getvalue())
            self.assertEqual(block_values(C.read_pack(output), 9), {0})


if __name__ == "__main__":
    unittest.main()
