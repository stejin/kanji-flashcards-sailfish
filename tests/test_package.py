"""Check static package completeness without pretending to build a Sailfish RPM."""
from pathlib import Path
import configparser
import gzip
import re
import struct
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
APP_ID = "harbour-kanjiflashcards"


class PackageTests(unittest.TestCase):
    def test_icons(self):
        for size in (86, 108, 128, 172):
            data = (ROOT / "icons" / f"{size}x{size}" / f"{APP_ID}.png").read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(struct.unpack(">II", data[16:24]), (size, size))

    def test_desktop_and_packaging_identity(self):
        desktop = configparser.ConfigParser()
        desktop.optionxform = str
        desktop.read(ROOT / f"{APP_ID}.desktop")
        self.assertEqual(desktop["Desktop Entry"]["Exec"], APP_ID)
        self.assertEqual(desktop["X-Sailjail"]["ApplicationName"], APP_ID)
        self.assertEqual(desktop["X-Sailjail"]["Permissions"], "")
        self.assertIn(f"Name: {APP_ID}", (ROOT / "rpm" / f"{APP_ID}.spec").read_text())

    def test_harbour_sqlite_and_stripping(self):
        spec = (ROOT / "rpm" / f"{APP_ID}.spec").read_text()
        project = (ROOT / f"{APP_ID}.pro").read_text()
        self.assertIn("BuildRequires: pkgconfig(Qt5Sql)", spec)
        self.assertRegex(project, r"(?m)^QT\s*\+=.*\bsql\b")
        self.assertNotRegex(spec, r"(?m)^Requires:.*qt5-plugin-sqldriver-sqlite")
        self.assertIn("%{__strip} --strip-unneeded %{buildroot}%{_bindir}/%{name}",
                      spec.split("%install", 1)[1].split("%files", 1)[0])

    def test_local_qml_references_exist(self):
        for path in (ROOT / "qml").rglob("*.qml"):
            text = path.read_text()
            for relative in re.findall(r'Qt\.resolvedUrl\("([^"]+)"\)', text):
                self.assertTrue((path.parent / relative).is_file(),
                                f"{path.relative_to(ROOT)} references missing {relative}")

    def test_license_and_source_notice(self):
        for name in ("COPYING", "NOTICE", "licenses/EDRDG-licence.html",
                     "licenses/CC-BY-SA-4.0.txt", "licenses/KANJIDIC2.html",
                     "licenses/JMdict.html"):
            self.assertGreater((ROOT / name).stat().st_size, 100)
        root = ET.fromstring(gzip.decompress((ROOT / "data/source/kanjidic2.xml.gz").read_bytes()))
        notice = (ROOT / "NOTICE").read_text()
        self.assertIn(root.findtext("header/date_of_creation"), notice)
        self.assertIn(root.findtext("header/database_version"), notice)


if __name__ == "__main__":
    unittest.main()
