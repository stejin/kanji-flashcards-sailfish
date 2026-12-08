import gzip
from contextlib import closing
from io import BytesIO
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from convert_dictionary import ROOT, convert, read_xml, records
from compound_dictionary import encode_subset, select_compounds
from refresh_dictionary import subset
import refresh_dictionary

FIXTURE = """<kanjidic2><character><literal>日</literal><misc>
<stroke_count>4</stroke_count><jlpt>4</jlpt></misc><reading_meaning><rmgroup>
<reading r_type="ja_on">ニチ</reading><reading r_type="ja_kun">ひ</reading>
<meaning>sun</meaning><meaning m_lang="fr">soleil</meaning>
</rmgroup></reading_meaning></character>
<character><literal>𠮷</literal></character></kanjidic2>""".encode()


class ConverterTests(unittest.TestCase):
    def test_unicode_missing_metadata_and_languages(self):
        data = {row[1]: row for row in records(FIXTURE)}
        self.assertEqual(data["日"], (26085, "日", "ニチ", "ひ", "sun", 4, 4))
        self.assertEqual(data["𠮷"][0], 0x20BB7)
        self.assertEqual(data["𠮷"][5:], (None, None))

    def test_duplicate_and_invalid_metadata_rejected(self):
        for xml in (b"<kanjidic/>", b"<bad/>",
                    FIXTURE.replace(b"<jlpt>4", b"<jlpt>5"),
                    FIXTURE.replace(b"<stroke_count>4", b"<stroke_count>0"),
                    FIXTURE.replace("𠮷".encode(), "日".encode())):
            with self.assertRaises(ValueError):
                records(xml)

    def test_atomic_deterministic_sqlite(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source.xml.gz"
            a, b = Path(tmp) / "a.sqlite", Path(tmp) / "b.sqlite"
            source.write_bytes(gzip.compress(FIXTURE, mtime=0))
            self.assertEqual(convert(source, a), 2)
            convert(source, b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with closing(sqlite3.connect(a)) as db:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(db.execute("SELECT literal FROM kanji WHERE jlpt=4")
                                 .fetchall(), [("日",)])
            source.write_bytes(gzip.compress(b"<kanjidic/>", mtime=0))
            before = a.read_bytes()
            with self.assertRaises(ValueError):
                convert(source, a)
            self.assertEqual(a.read_bytes(), before)

    def test_subset_excludes_other_languages(self):
        clean = subset(FIXTURE)
        self.assertNotIn(b"soleil", clean)
        self.assertEqual(records(clean), records(FIXTURE))

    def test_bundled_source(self):
        rows = records(read_xml(ROOT / "data/source/kanjidic2.xml.gz"))
        self.assertGreaterEqual(len(rows), 13108)
        self.assertTrue(any(r[1] == "漢" and "カン" in r[2] for r in rows))
        self.assertEqual({r[5] for r in rows}, {None, 1, 2, 3, 4})

    def test_refresh_validates_then_replaces_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data/source").mkdir(parents=True)
            empty_compounds = select_compounds(
                b"<JMdict><!-- JMdict created: 2026-12-08 -->"
                b"<entry><ent_seq>1</ent_seq><r_ele><reb>sun</reb></r_ele>"
                b"<sense><gloss>sun</gloss></sense></entry></JMdict>", {"日"})
            (root / "data/source/compounds.json.gz").write_bytes(encode_subset(empty_compounds))
            with patch.object(refresh_dictionary, "ROOT", root), \
                    patch.object(refresh_dictionary, "urlopen",
                                 return_value=BytesIO(gzip.compress(FIXTURE))):
                refresh_dictionary.main()
            snapshot = root / "data/source/kanjidic2.xml.gz"
            self.assertEqual(records(read_xml(snapshot)), records(FIXTURE))
            before = snapshot.read_bytes()
            with patch.object(refresh_dictionary, "ROOT", root), \
                    patch.object(refresh_dictionary, "urlopen",
                                 return_value=BytesIO(gzip.compress(b"<bad/>"))):
                with self.assertRaises(ValueError):
                    refresh_dictionary.main()
            self.assertEqual(snapshot.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
