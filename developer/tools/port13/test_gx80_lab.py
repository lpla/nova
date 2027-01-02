"""Offline guard tests. Run with python3 tools/port13/test_gx80_lab.py."""
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import gx80_lab as lab


class PublicBuildTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.enterContext(patch.object(lab, "OUT", self.work))

    def test_playback_is_the_only_restoration_change(self):
        table = (lab.DEV / lab.RESTORE).read_text()
        self.assertEqual(lab.digest(table.encode()), lab.BASE[lab.RESTORE])
        def drop(text, field, index, expect):
            match = re.search(r"UNHOOK_" + field + r"\[.*?\] = \{(.*)\}", text)
            entries = match[1].split(", ")
            self.assertEqual(entries[index:index + len(expect)], expect)
            del entries[index:index + len(expect)]
            return text[:match.start(1)] + ", ".join(entries) + text[match.end(1):]
        old = drop(table, "A3", 3 * 67, ["0xf8", "0xca", "0x75"])
        old = drop(old, "O", 67, ["0xf86cf00c"])
        old = drop(old, "D13", 67, ["0"])
        old = old.replace("69 sites.", "68 sites.").replace("UNHOOK_N 69", "UNHOOK_N 68")
        self.assertEqual(lab.digest(old.encode()),
                         "2ba5ab61f915cedbedcbac7fa6cfbbf9ab2cb4753cd902f4637ce6f2d38605b2")

    def test_missing_and_modified_inputs(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            lab.inputs()
        cache = self.work / "inputs"
        cache.mkdir()
        (cache / next(iter(lab.INPUTS))).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Unexpected SHA-256"):
            lab.inputs()

    def test_failed_fetch_preserves_cache(self):
        cache = self.work / "inputs"
        cache.mkdir()
        original = cache / next(iter(lab.INPUTS))
        original.write_bytes(b"previous")
        with patch.object(lab, "urlopen") as request:
            request.return_value.__enter__.return_value.read.return_value = b"changed"
            with self.assertRaisesRegex(ValueError, "Unexpected SHA-256"):
                lab.inputs(fetch=True)
        self.assertEqual(original.read_bytes(), b"previous")

    def test_refuse_output_aliases_and_reuse(self):
        for name in ("..", "inputs", "/tmp", "a/b"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Invalid output"):
                lab.build(name)
        (self.work / "first").mkdir()
        with self.assertRaisesRegex(ValueError, "already exists"):
            lab.build("first")

    def test_rewrite_inventory_and_restoration_table(self):
        table = Path("src/unhook_tab.inc")
        (self.work / "src").mkdir()
        (self.work / table).write_bytes((lab.DEV / table).read_bytes())
        log = self.work / "V13_REWRITE.tsv"
        header = "file\tline\told\tnew\tkind\n"
        rows = [f"a.c\t{i}\t{i}\t42\taddr" for i in range(703)]
        expected = lab.digest("\n".join(sorted(f"a.c\t{i}\t42\taddr" for i in range(703))).encode())
        with patch.object(lab, "REWRITES", expected):
            log.write_text(header + "\n".join(reversed(rows)))
            lab.check_rewrites(self.work)
            (self.work / table).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Restoration table"):
                lab.check_rewrites(self.work)
            for bad, reason in (("UNRESOLVED\t\t\t\t", "Invalid rewrite"),
                                (rows[0], "inventory"), (rows[-1].replace("42", "43"), "inventory")):
                log.write_text(header + "\n".join(rows[:-1] + [bad]))
                with self.subTest(row=bad), self.assertRaisesRegex(ValueError, reason):
                    lab.check_rewrites(self.work)

    def test_both_links_have_the_same_explicit_object_order(self):
        script = self.work / "build.sh"
        script.write_bytes((lab.DEV / "build.sh").read_bytes())
        names = lab.order_objects(script)
        self.assertIn("library", names)
        self.assertIn("tramp", names)
        self.assertNotIn("$T/*.o", script.read_text())
        self.assertEqual(script.read_text().count(" ".join(f"$T/{n}.o" for n in names)), 2)
        with self.assertRaisesRegex(ValueError, "Review changed build.sh"):
            lab.order_objects(script)

    @patch.object(lab.subprocess, "check_output", return_value="")
    def test_bad_link_is_rejected(self, nm):
        image = self.work / "GX80LDR_nova.BIN"
        image.write_bytes(b"GXLD\x09\x00\x00\x00")
        with self.assertRaisesRegex(ValueError, "size or header"):
            lab.check_link(self.work)
        image.write_bytes(b"GXLD\x08\x00\x00\x00")
        symbols = self.work / "nova_payload.sym"
        symbols.write_text("")
        with self.assertRaisesRegex(ValueError, "Missing lab symbol"):
            lab.check_link(self.work)
        functions = ("library_save", "library_read", "library_toggle", "roll_save", "roll_load", "roll_poll")
        symbols.write_text("".join(f"00800000 T {s}\n" for s in functions)
                           + "0090a800 B _end\n00800004 B __far_end\n")
        with self.assertRaisesRegex(ValueError, "Memory limit exceeded at __far_end"):
            lab.check_link(self.work)
        symbols.write_text(symbols.read_text().replace("00800004", "007ff000"))
        standalone = self.work / "nova.sym"
        standalone.write_text("0090a801 B _end\n")
        with self.assertRaisesRegex(ValueError, "restart journal"):
            lab.check_link(self.work)
        standalone.write_text("00906000 B _end\n")
        self.assertEqual(lab.check_link(self.work)[1]["nova_bin_end"], 0x4800)
        nm.return_value = "   U missing"
        with self.assertRaisesRegex(ValueError, "Unresolved symbols"):
            lab.check_link(self.work)


if __name__ == "__main__":
    unittest.main()
