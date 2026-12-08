import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import fetch_native_build_deps
import package_native
import stage_native_qt


class NativeToolTests(unittest.TestCase):
    def test_checksum_verification(self):
        data = b"example package"
        fetch_native_build_deps.verify(data, "sha256", hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            fetch_native_build_deps.verify(data, "sha256", "0" * 64)
        with self.assertRaises(ValueError):
            fetch_native_build_deps.verify(data, "md5", hashlib.md5(data).hexdigest())

    def test_stage_refuses_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            destination = root / "existing"
            destination.mkdir()
            original = destination / "keep"
            original.write_text("unchanged")
            with patch.object(sys, "argv", ["stage", str(root), str(destination)]):
                with self.assertRaises(ValueError):
                    stage_native_qt.main()
            self.assertEqual(original.read_text(), "unchanged")
            self.assertFalse((destination / ".kanji-native-build").exists())

    def test_payload_package_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binary = root / "payload/usr/bin/harbour-kanjiflashcards"
            binary.parent.mkdir(parents=True)
            binary.write_bytes(b"test-only placeholder, never executed")
            destination = root / "rpmbuild"
            with patch.object(sys, "argv", ["package", str(root / "payload"),
                                           str(destination), "--target", "armv7hl"]), \
                    patch.object(package_native.subprocess, "run",
                                 return_value=subprocess.CompletedProcess([], 0)) as run:
                package_native.main()
            args = run.call_args[0][0]
            self.assertEqual(args[:3], ["rpmbuild", "--target", "armv7hl"])
            self.assertNotIn("--nodeps", args)
            spec = (destination / "SPECS/harbour-kanjiflashcards.spec").read_text()
            source_spec = (package_native.ROOT / "rpm/harbour-kanjiflashcards.spec").read_text()
            self.assertEqual(
                [line for line in spec.splitlines() if line.startswith("Requires:")],
                [line for line in source_spec.splitlines() if line.startswith("Requires:")])
            self.assertNotIn("__os_install_post", spec)
            version = re.search(r"^Version:\s*(.+)$", source_spec, re.MULTILINE).group(1)
            package_root = "harbour-kanjiflashcards-" + version
            with tarfile.open(destination / "SOURCES" / (package_root + "-payload.tar.gz")) as archive:
                self.assertIn(package_root + "/usr/bin/harbour-kanjiflashcards",
                              archive.getnames())

    def test_payload_must_have_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(sys, "argv", ["package", str(root / "missing"),
                                           str(root / "rpmbuild")]):
                with self.assertRaises(ValueError):
                    package_native.main()


if __name__ == "__main__":
    unittest.main()
