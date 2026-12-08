#!/usr/bin/env python3
"""Build an offline SQLite dictionary using only Python's standard library."""
import argparse
from contextlib import closing
import gzip
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def read_xml(path):
    path = Path(path)
    return gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()


def records(xml):
    root = ET.fromstring(xml)
    if root.tag not in ("kanjidic", "kanjidic2"):
        raise ValueError("Expected KANJIDIC XML")
    rows = []
    seen = set()
    for char in root.findall("character"):
        literal = char.findtext("literal", "")
        if len(literal) != 1 or 0xD800 <= ord(literal) <= 0xDFFF or literal in seen:
            raise ValueError("Invalid or duplicate Unicode literal: " + repr(literal))
        seen.add(literal)
        level = char.findtext("misc/jlpt")
        level = int(level) if level is not None else None
        if level not in (None, 1, 2, 3, 4):
            raise ValueError("Unexpected legacy JLPT level")
        strokes = char.findtext("misc/stroke_count")
        strokes = int(strokes) if strokes is not None else None
        if strokes is not None and strokes <= 0:
            raise ValueError("Invalid stroke count")
        groups = char.findall("reading_meaning/rmgroup")

        def unique_text(nodes):
            return "\n".join(dict.fromkeys(n.text for n in nodes if n.text))

        on = unique_text(n for g in groups for n in g.findall("reading")
                         if n.get("r_type") == "ja_on")
        kun = unique_text(n for g in groups for n in g.findall("reading")
                          if n.get("r_type") == "ja_kun")
        meanings = unique_text(n for g in groups for n in g.findall("meaning")
                              if n.get("m_lang", "en") == "en")
        rows.append((ord(literal), literal, on, kun, meanings, level, strokes))
    if not rows:
        raise ValueError("Dictionary contains no characters")
    return sorted(rows)


def convert(source, destination):
    """Validate first, then atomically replace the generated database."""
    xml = read_xml(source)
    rows = records(xml)
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".dictionary-", dir=destination.parent)
    os.close(fd)
    try:
        with closing(sqlite3.connect(temporary)) as db, db:
            db.executescript("""
                PRAGMA page_size = 4096;
                PRAGMA user_version = 1;
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE kanji (
                    id INTEGER PRIMARY KEY,
                    literal TEXT NOT NULL UNIQUE,
                    on_yomi TEXT NOT NULL,
                    kun_yomi TEXT NOT NULL,
                    meaning TEXT NOT NULL,
                    jlpt INTEGER CHECK (jlpt BETWEEN 1 AND 4),
                    strokes INTEGER CHECK (strokes > 0)
                );
                CREATE INDEX kanji_jlpt ON kanji(jlpt);
            """)
            db.execute("INSERT INTO metadata VALUES (?, ?)",
                       ("source_sha256", hashlib.sha256(xml).hexdigest()))
            db.execute("INSERT INTO metadata VALUES (?, ?)", ("id_scheme", "unicode-scalar"))
            db.executemany("INSERT INTO kanji VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path,
                        default=ROOT / "data/source/kanjidic2.xml.gz")
    parser.add_argument("destination", nargs="?", type=Path,
                        default=ROOT / "data/kanji.sqlite")
    args = parser.parse_args()
    print("Converted", convert(args.source, args.destination), "characters to", args.destination)


if __name__ == "__main__":
    main()
