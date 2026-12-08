#!/usr/bin/env python3
"""Refresh the compact offline compound subset from the official JMdict feed."""
import argparse
import gzip
from pathlib import Path
import tempfile
from urllib.request import urlopen

from compound_dictionary import SOURCE_URL, encode_subset, select_compounds, validate_subset
from convert_dictionary import ROOT, convert, read_xml, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Use a local JMdict XML or gzip snapshot")
    args = parser.parse_args()
    if args.source:
        raw = args.source.read_bytes()
    else:
        with urlopen(SOURCE_URL, timeout=120) as response:
            raw = response.read()
    xml = gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw
    kanjidic = ROOT / "data/source/kanjidic2.xml.gz"
    literals = {row[1] for row in records(read_xml(kanjidic))}
    data = validate_subset(select_compounds(xml, literals), literals)
    if not data["entries"]:
        raise ValueError("JMdict produced no compound examples")
    destination = ROOT / "data/source/compounds.json.gz"
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        candidate = Path(temporary) / destination.name
        candidate.write_bytes(encode_subset(data))
        convert(kanjidic, Path(temporary) / "kanji.sqlite", candidate)
        candidate.replace(destination)
    convert(kanjidic, ROOT / "data/kanji.sqlite", destination)
    print("JMdict", data["source"]["date"], "SHA-256", data["source"]["sha256"])
    print("Retained", len(data["entries"]), "words for", len(data["kanji"]), "kanji")
    print("Compressed subset:", destination.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
