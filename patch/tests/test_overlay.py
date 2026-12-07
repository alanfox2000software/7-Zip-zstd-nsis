"""Portable overlay tests; no compiler, Pillow, network or Windows required."""

import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest

PACKAGE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("overlay", PACKAGE / "apply.py")
overlay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(overlay)
MANIFEST = json.loads((PACKAGE / "manifest.json").read_text(encoding="utf-8"))


class OverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.target = Path(self.temp.name) / "source"
        self.target.mkdir()
        self.header = self.target / overlay.NSIS_HEADER
        self.header.parent.mkdir(parents=True)
        self.header.write_bytes(b"// fixture\n// #define NSIS_SCRIPT\nnamespace NArchive {}\n")
        for entry in MANIFEST["resources"]:
            path = self.target / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"upstream resource placeholder")

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return overlay.main([str(self.target), *args])

    def snapshot(self):
        return {str(p.relative_to(self.target)): p.read_bytes()
                for p in self.target.rglob("*") if p.is_file()}

    def test_apply_check_and_idempotence(self):
        self.assertEqual(self.run_cli("--check"), 1)
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(self.run_cli("--check"), 0)
        self.assertIn(b"\n#define NSIS_SCRIPT\n", self.header.read_bytes())
        before = self.snapshot()
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(before, self.snapshot())
        for entry in MANIFEST["resources"]:
            self.assertEqual(hashlib.sha256((self.target / entry["path"]).read_bytes()).hexdigest(),
                             entry["sha256"])

    def test_dry_run_is_read_only(self):
        before = self.snapshot()
        self.assertEqual(self.run_cli("--dry-run"), 0)
        self.assertEqual(before, self.snapshot())

    def test_check_is_read_only(self):
        before = self.snapshot()
        self.assertEqual(self.run_cli("--check"), 1)
        self.assertEqual(before, self.snapshot())

    def test_crlf_header_is_preserved(self):
        self.header.write_bytes(self.header.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(self.header.read_bytes(),
                         b"// fixture\r\n#define NSIS_SCRIPT\r\nnamespace NArchive {}\r\n")

    def test_missing_or_ambiguous_define_rejected_before_any_writes(self):
        for data in (b"// upstream removed the switch\n",
                     b"#define NSIS_SCRIPT\n// #define NSIS_SCRIPT\n"):
            self.header.write_bytes(data)
            before = self.snapshot()
            self.assertEqual(self.run_cli(), 2)
            self.assertEqual(before, self.snapshot())

    def test_renamed_resource_rejected_before_any_writes(self):
        (self.target / MANIFEST["resources"][-1]["path"]).unlink()
        before = self.snapshot()
        self.assertEqual(self.run_cli(), 2)
        self.assertEqual(before, self.snapshot())

    def test_fork_only_resources_are_created(self):
        added = [r for r in MANIFEST["resources"] if r.get("create")]
        self.assertEqual({Path(r["path"]).name for r in added}, {"apm.ico", "sfs.ico"})
        for entry in added:
            (self.target / entry["path"]).unlink()
        self.assertEqual(self.run_cli(), 0)
        self.assertEqual(self.run_cli("--check"), 0)

    def test_corrupt_packaged_resource_rejected_before_any_writes(self):
        package = Path(self.temp.name) / "package"
        shutil.copytree(PACKAGE / "resources", package / "resources")
        shutil.copyfile(PACKAGE / "manifest.json", package / "manifest.json")
        (package / "resources" / MANIFEST["resources"][-1]["path"]).write_bytes(b"corrupt")
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            overlay.plan(self.target, package)
        self.assertEqual(before, self.snapshot())

    def test_path_escape_rejected(self):
        for path in ("../outside.ico", str(self.target.parent / "outside.ico")):
            with self.assertRaisesRegex(ValueError, "escapes source tree"):
                overlay.contained(self.target, path)

    def test_packaged_resources_are_valid_high_dpi_icons(self):
        self.assertEqual(len(MANIFEST["resources"]), 46)
        for entry in MANIFEST["resources"]:
            with self.subTest(path=entry["path"]):
                data = (PACKAGE / "resources" / entry["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
                self.assertEqual(data, (PACKAGE.parent / entry["path"]).read_bytes())
                if entry["path"].endswith(".bmp"):
                    self.assertEqual(data[:2], b"BM")
                    continue
                reserved, kind, count = struct.unpack_from("<HHH", data)
                self.assertEqual((reserved, kind), (0, 1))
                self.assertGreater(count, 0)
                sizes = set()
                for i in range(count):
                    width, height, _, _, _, _, length, offset = struct.unpack_from(
                        "<BBBBHHII", data, 6 + 16 * i)
                    sizes.add((width or 256, height or 256))
                    self.assertGreater(length, 0)
                    self.assertGreaterEqual(offset, 6 + 16 * count)
                    self.assertLessEqual(offset + length, len(data))
                if entry["path"].endswith("/7zipLogo.ico"):
                    # Rectangular About-dialog artwork, not a shell/application icon.
                    self.assertEqual(sizes, {(112, 64)})
                else:
                    self.assertIn((256, 256), sizes)
                    self.assertIn((16, 16), sizes)

    def test_live_tree_is_customized(self):
        changes, count = overlay.plan(PACKAGE.parent)
        self.assertEqual(changes, [])
        self.assertEqual(count, 46)


if __name__ == "__main__":
    unittest.main()
