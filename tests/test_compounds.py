from contextlib import closing
from copy import deepcopy
import gzip
from io import BytesIO
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from compound_dictionary import (
    LIMIT, compound_length, encode_subset, hiragana, load_subset,
    select_compounds, validate_subset,
)
from convert_dictionary import ROOT, convert, read_xml, records
import refresh_compounds
from test_converter import FIXTURE


def xml(*entries):
    return ('<JMdict><!-- JMdict created: 2026-12-08 -->'
            + "".join(entries) + "</JMdict>").encode("utf-8")


def entry(number, word, reading, meaning, rank=1):
    tags = "<ke_pri>ichi1</ke_pri><ke_pri>nf%02d</ke_pri>" % rank
    return (f"<entry><ent_seq>{number}</ent_seq>"
            f"<k_ele><keb>{escape(word)}</keb>{tags}</k_ele>"
            f"<r_ele><reb>{escape(reading)}</reb></r_ele>"
            f"<sense><gloss>{escape(meaning)}</gloss></sense></entry>")


class CompoundTests(unittest.TestCase):
    def test_reading_and_sense_restrictions(self):
        source = xml("""<entry><ent_seq>1</ent_seq>
          <k_ele><keb>漢字</keb></k_ele><k_ele><keb>文字</keb></k_ele>
          <r_ele><reb>カンジ</reb><re_restr>漢字</re_restr></r_ele>
          <r_ele><reb>もじ</reb><re_restr>文字</re_restr></r_ele>
          <r_ele><reb>かな</reb><re_nokanji/></r_ele>
          <sense><stagk>文字</stagk><stagr>もじ</stagr><gloss>letters</gloss></sense>
          <sense><stagk>漢字</stagk><stagr>カンジ</stagr>
            <gloss xml:lang="fre">caractère</gloss><gloss>Chinese character</gloss>
          </sense></entry>""")
        data = select_compounds(source, set("漢文字"))
        by_word = {item["word"]: item for item in data["entries"]}
        self.assertEqual(by_word["漢字"]["reading"], "かんじ")
        self.assertEqual(by_word["漢字"]["meaning"], "Chinese character")
        self.assertEqual(by_word["文字"]["reading"], "もじ")
        self.assertEqual(by_word["文字"]["meaning"], "letters")
        self.assertNotIn("かな", {item["reading"] for item in data["entries"]})

    def test_first_applicable_english_sense_and_plain_text(self):
        source = xml("""<entry><ent_seq>2</ent_seq><k_ele><keb>学校</keb></k_ele>
          <r_ele><reb>がっこう</reb></r_ele>
          <sense><gloss xml:lang="fre">école</gloss></sense>
          <sense><gloss>school &amp; college</gloss><gloss>school &amp; college</gloss>
            <gloss>educational institution</gloss></sense>
          <sense><gloss>unrelated later meaning</gloss></sense></entry>""")
        result = select_compounds(source, {"学"})["entries"][0]
        self.assertEqual(result["meaning"], "school & college; educational institution")

    def test_hiragana_conversion(self):
        self.assertEqual(hiragana("ガッコウ"), "がっこう")
        self.assertEqual(hiragana("ｶﾞｯｺｳ"), "がっこう")
        self.assertEqual(hiragana("スーパー"), "すーぱー")
        self.assertEqual(hiragana("ヴァ・ヽヾ"), "ゔぁ・ゝゞ")
        self.assertEqual(hiragana("がっこう"), "がっこう")
        for value in ("", "Latin", "123", "学校"):
            self.assertEqual(hiragana(value), "")

    def test_ranking_limit_and_determinism(self):
        words = ["学校", "学生", "学会", "学力", "学年", "学期", "学問"]
        entries = [entry(i, word, "がく", word, rank=i)
                   for i, word in enumerate(words, 1)]
        # A longer compound does not displace the preferred two-kanji examples.
        entries.append(entry(20, "大学生", "だいがくせい", "student", rank=1))
        source = xml(*entries)
        data = select_compounds(source, {"学"})
        self.assertEqual(len(data["kanji"]["学"]), LIMIT)
        by_id = {item["id"]: item["word"] for item in data["entries"]}
        self.assertEqual([by_id[i] for i in data["kanji"]["学"]], words[:LIMIT])
        reverse = select_compounds(xml(*reversed(entries)), {"学"})
        self.assertEqual(data["entries"], reverse["entries"])
        self.assertEqual(data["kanji"], reverse["kanji"])
        self.assertEqual(encode_subset(data), encode_subset(select_compounds(source, {"学"})))

    def test_distinct_words_and_cross_character_association(self):
        source = xml(entry(1, "学校", "がっこう", "school"),
                     entry(2, "学校", "がくこう", "less preferred"))
        data = select_compounds(source, {"学", "校"})
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["reading"], "がっこう")
        self.assertEqual(data["kanji"]["学"], data["kanji"]["校"])

    def test_rare_spelling_not_promoted_by_common_reading(self):
        source = xml("""<entry><ent_seq>1</ent_seq>
          <k_ele><keb>学校</keb><ke_pri>ichi1</ke_pri><ke_pri>nf01</ke_pri></k_ele>
          <k_ele><keb>學校</keb></k_ele>
          <r_ele><reb>がっこう</reb><re_pri>ichi1</re_pri><re_pri>nf01</re_pri></r_ele>
          <sense><gloss>school</gloss></sense></entry>""",
                     entry(2, "校長", "こうちょう", "principal"))
        data = select_compounds(source, {"校"})
        by_id = {item["id"]: item["word"] for item in data["entries"]}
        self.assertEqual([by_id[i] for i in data["kanji"]["校"]],
                         ["学校", "校長", "學校"])

    def test_obsolete_and_invalid_readings_are_excluded(self):
        source = xml("""<entry><ent_seq>1</ent_seq>
          <k_ele><keb>学校</keb><ke_inf>oK</ke_inf></k_ele>
          <r_ele><reb>がっこう</reb></r_ele><sense><gloss>old</gloss></sense></entry>""",
                     """<entry><ent_seq>2</ent_seq><k_ele><keb>学生</keb></k_ele>
          <r_ele><reb>がくせい</reb></r_ele>
          <sense><misc>obsolete term</misc><gloss>old</gloss></sense></entry>""",
                     entry(3, "学会", "gakkai", "invalid reading"),
                     entry(4, "学", "がく", "single kanji"))
        self.assertEqual(select_compounds(source, {"学"})["entries"], [])

    def test_repetition_supplementary_and_missing_examples(self):
        source = xml(entry(1, "時々", "ときどき", "sometimes"),
                     entry(2, "𠮷田", "よしだ", "fixture"),
                     entry(3, "時", "とき", "single kanji"))
        data = select_compounds(source, {"時", "𠮷", "無"})
        self.assertEqual(set(data["kanji"]), {"時", "𠮷"})
        self.assertEqual(len(data["kanji"]["時"]), 1)
        self.assertEqual(compound_length("時々"), 2)
        self.assertEqual(compound_length("々"), 0)
        validate_subset(data, {"時", "𠮷", "無"})

    def test_snapshot_validation(self):
        data = select_compounds(xml(entry(1, "日光", "にっこう", "sunlight")), {"日"})
        mutations = []
        for key, value in (("reading", "ニッコウ"), ("source_id", 0), ("word", "月光")):
            broken = deepcopy(data)
            broken["entries"][0][key] = value
            mutations.append(broken)
        for ids in ([999], [True], [1, 1], [1] * 6, []):
            broken = deepcopy(data)
            broken["kanji"]["日"] = ids
            mutations.append(broken)
        broken = deepcopy(data)
        broken["source"]["sha256"] = "invalid"
        mutations.append(broken)
        for broken in mutations:
            with self.assertRaises(ValueError):
                validate_subset(broken, {"日"})
        for source in (b"<bad/>", xml(), b"<JMdict><entry/>",
                       xml(entry(1, "日光", "にっこう", "sunlight"),
                           entry(1, "日月", "じつげつ", "sun and moon"))):
            with self.assertRaises(ValueError):
                select_compounds(source, {"日"})
        with self.assertRaises(ET.ParseError):
            select_compounds(b"<JMdict><!-- JMdict created: 2026-12-08 --><entry>", {"日"})

    def test_conversion_atomicity_and_schema(self):
        data = select_compounds(xml(entry(1, "日光", "にっこう", "sunlight")), {"日"})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            kanji, compounds = root / "kanji.xml", root / "compounds.json.gz"
            kanji.write_bytes(FIXTURE)
            compounds.write_bytes(encode_subset(data))
            a, b = root / "a.sqlite", root / "b.sqlite"
            convert(kanji, a, compounds)
            convert(kanji, b, compounds)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with closing(sqlite3.connect(a)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(db.execute("SELECT word,reading,meaning FROM compound_words")
                                 .fetchall(), [("日光", "にっこう", "sunlight")])
                self.assertEqual(db.execute("SELECT value FROM metadata WHERE key='jmdict_date'")
                                 .fetchone()[0], "2026-12-08")
                self.assertTrue(db.execute("PRAGMA index_list(kanji_compounds)").fetchall())
            before = a.read_bytes()
            data["kanji"]["日"] = [999]
            compounds.write_bytes(encode_subset(data))
            with self.assertRaises(ValueError):
                convert(kanji, a, compounds)
            self.assertEqual(a.read_bytes(), before)
            with self.assertRaises(FileNotFoundError):
                convert(kanji, a, root / "missing.gz")
            self.assertEqual(a.read_bytes(), before)

    def test_refresh_validates_before_replacing(self):
        source = xml(entry(1, "日光", "にっこう", "sunlight"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "data/source").mkdir(parents=True)
            (root / "data/source/kanjidic2.xml.gz").write_bytes(gzip.compress(FIXTURE))
            with patch.object(refresh_compounds, "ROOT", root), \
                    patch.object(sys, "argv", ["refresh_compounds"]), \
                    patch.object(refresh_compounds, "urlopen",
                                 return_value=BytesIO(gzip.compress(source))):
                refresh_compounds.main()
            snapshot = root / "data/source/compounds.json.gz"
            before = snapshot.read_bytes()
            database = (root / "data/kanji.sqlite").read_bytes()
            with patch.object(refresh_compounds, "ROOT", root), \
                    patch.object(sys, "argv", ["refresh_compounds"]), \
                    patch.object(refresh_compounds, "urlopen",
                                 return_value=BytesIO(gzip.compress(b"<bad/>"))):
                with self.assertRaises(ValueError):
                    refresh_compounds.main()
            self.assertEqual(snapshot.read_bytes(), before)
            self.assertEqual((root / "data/kanji.sqlite").read_bytes(), database)

    def test_bundled_subset(self):
        literals = {row[1] for row in records(read_xml(ROOT / "data/source/kanjidic2.xml.gz"))}
        data = load_subset(ROOT / "data/source/compounds.json.gz", literals)
        self.assertGreater(len(data["kanji"]), 1000)
        self.assertLessEqual(max(map(len, data["kanji"].values())), LIMIT)
        self.assertTrue(any(item["word"] == "学校" and item["reading"] == "がっこう"
                            and item["meaning"] == "school" for item in data["entries"]))


if __name__ == "__main__":
    unittest.main()
