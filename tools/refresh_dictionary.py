#!/usr/bin/env python3
"""Refresh the bundled English/Japanese subset from the official KANJIDIC2 feed."""
import gzip
from pathlib import Path
import tempfile
from urllib.request import urlopen
import xml.etree.ElementTree as ET

from convert_dictionary import ROOT, convert, records

URL = "https://www.edrdg.org/kanjidic/kanjidic2.xml.gz"


def subset(xml):
    records(xml)  # Validate before replacing any checked-in data.
    source = ET.fromstring(xml)
    result = ET.Element("kanjidic2")
    header = source.find("header")
    if header is not None:
        result.append(header)
    for char in source.findall("character"):
        target = ET.SubElement(result, "character")
        ET.SubElement(target, "literal").text = char.findtext("literal")
        misc = ET.SubElement(target, "misc")
        for name in ("grade", "stroke_count", "freq", "jlpt"):
            node = char.find("misc/" + name)
            if node is not None:
                misc.append(node)
        reading = ET.SubElement(target, "reading_meaning")
        for group in char.findall("reading_meaning/rmgroup"):
            output = ET.SubElement(reading, "rmgroup")
            for node in group:
                if ((node.tag == "reading" and node.get("r_type") in ("ja_on", "ja_kun"))
                        or (node.tag == "meaning" and node.get("m_lang", "en") == "en")):
                    output.append(node)
    return ET.tostring(result, encoding="utf-8", xml_declaration=True)


def main():
    with urlopen(URL, timeout=60) as response:
        xml = gzip.decompress(response.read())
    clean = subset(xml)
    path = ROOT / "data/source/kanjidic2.xml.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Also validate database generation before updating the snapshot.
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        candidate = Path(tmp) / "kanjidic2.xml.gz"
        candidate.write_bytes(gzip.compress(clean, mtime=0))
        count = convert(candidate, Path(tmp) / "kanji.sqlite",
                        ROOT / "data/source/compounds.json.gz")
        candidate.replace(path)
    convert(path, ROOT / "data/kanji.sqlite", ROOT / "data/source/compounds.json.gz")
    print("Refreshed", count, "characters from", URL)


if __name__ == "__main__":
    main()
