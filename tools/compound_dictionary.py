"""Select a small, deterministic JMdict vocabulary subset for offline study."""
from datetime import date
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

SOURCE_URL = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
LIMIT = 5
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
BAD_INFO = {
    "iK", "ik", "io", "oK", "ok", "rK", "rk", "sK", "sk",
    "irregular kanji usage", "irregular kana usage", "irregular okurigana usage",
    "word containing irregular kanji usage", "word containing irregular kana usage",
    "word containing irregular okurigana usage",
    "word containing out-dated kanji or kanji usage", "out-dated or obsolete kana usage",
    "rarely-used kanji form", "rarely-used kana form",
    "search-only kanji form", "search-only kana form",
}
OLD_SENSE = {"arch", "obs", "obsolete term", "archaism"}


def hiragana(text):
    """Normalize kana, not pronunciation; never guess a reading from a spelling."""
    text = unicodedata.normalize("NFKC", text)
    converted = "".join(chr(ord(c) - 0x60)
                        if "\u30a1" <= c <= "\u30f6" or c in "ヽヾ" else c
                        for c in text)
    return converted if converted and all(
        "\u3041" <= c <= "\u3096" or c in "ゝゞー・" for c in converted) else ""


def is_kanji(character):
    name = unicodedata.name(character, "")
    return name.startswith(("CJK UNIFIED IDEOGRAPH-", "CJK COMPATIBILITY IDEOGRAPH-"))


def compound_length(word):
    count = 0
    previous_kanji = False
    for character in word:
        if is_kanji(character):
            count += 1
            previous_kanji = True
        elif character == "々" and previous_kanji:
            count += 1
        else:
            previous_kanji = False
            if not hiragana(character):
                return 0
    return count


def priority(tags):
    if tags & {"news1", "ichi1", "spec1", "gai1"}:
        group = 0
    elif tags & {"news2", "ichi2", "spec2", "gai2"}:
        group = 1
    else:
        group = 2
    ranks = [int(tag[2:]) for tag in tags if re.fullmatch(r"nf[0-9]{2}", tag)]
    return group, min(ranks, default=99)


def select_compounds(xml, literals):
    """Keep valid word/reading/sense triples, ranked independently for each kanji."""
    match = re.search(rb"<!--\s*JMdict created:\s*([0-9-]+)\s*-->", xml)
    if not match:
        raise ValueError("JMdict source creation date is missing")
    source_date = match.group(1).decode("ascii")
    date.fromisoformat(source_date)
    literals = set(literals)
    selected = {}
    identifiers = set()
    parser = ET.iterparse(BytesIO(xml), events=("start", "end"))
    _, root = next(parser)
    if root.tag != "JMdict":
        raise ValueError("Expected JMdict XML")
    for event, entry in parser:
        if event != "end" or entry.tag != "entry":
            continue
        sequence = int(entry.findtext("ent_seq", "0"))
        if sequence <= 0 or sequence in identifiers:
            raise ValueError("Invalid or duplicate JMdict entry identifier")
        identifiers.add(sequence)
        for spelling in entry.findall("k_ele"):
            word = spelling.findtext("keb", "")
            targets = sorted(set(word) & literals)
            length = compound_length(word)
            if not targets or not 2 <= length <= 12 or len(word) > 12:
                continue
            if any(node.text in BAD_INFO for node in spelling.findall("ke_inf")):
                continue
            for reading_order, reading_node in enumerate(entry.findall("r_ele")):
                original = reading_node.findtext("reb", "")
                restrictions = [node.text for node in reading_node.findall("re_restr")]
                if (reading_node.find("re_nokanji") is not None
                        or (restrictions and word not in restrictions)
                        or any(node.text in BAD_INFO for node in reading_node.findall("re_inf"))):
                    continue
                reading = hiragana(original)
                if not reading:
                    continue
                glosses = []
                inherited_misc = set()
                for sense in entry.findall("sense"):
                    misc = {node.text for node in sense.findall("misc")}
                    if misc:
                        inherited_misc = misc
                    spellings = [node.text for node in sense.findall("stagk")]
                    readings = [node.text for node in sense.findall("stagr")]
                    if ((spellings and word not in spellings)
                            or (readings and original not in readings)
                            or inherited_misc & OLD_SENSE):
                        continue
                    for gloss in sense.findall("gloss"):
                        if gloss.get(XML_LANG, "eng") != "eng":
                            continue
                        text = " ".join("".join(gloss.itertext()).split())
                        if text and text not in glosses:
                            glosses.append(text)
                    if glosses:
                        break
                if not glosses:
                    continue
                k_tags = {node.text for node in spelling.findall("ke_pri")}
                r_tags = {node.text for node in reading_node.findall("re_pri")}
                # A popular reading alone must not promote an uncommon spelling.
                tags = k_tags & r_tags if k_tags and r_tags else k_tags
                group, frequency = priority(tags)
                score = (group, 0 if length == len(word) == 2 else 1,
                         frequency, len(word), sequence, word, reading_order, reading)
                candidate = (score, word, reading, "; ".join(glosses[:3]), sequence)
                for literal in targets:
                    choices = selected.setdefault(literal, {})
                    if word not in choices or candidate < choices[word]:
                        choices[word] = candidate
                    if len(choices) > LIMIT:
                        del choices[max(choices, key=choices.get)]
        root.clear()
    if not identifiers:
        raise ValueError("JMdict contains no entries")
    words = {}
    for choices in selected.values():
        for candidate in choices.values():
            word = candidate[1]
            if word not in words or candidate < words[word]:
                words[word] = candidate
    entries = []
    word_ids = {}
    for number, word in enumerate(sorted(words), 1):
        _, _, reading, meaning, sequence = words[word]
        word_ids[word] = number
        entries.append(dict(id=number, word=word, reading=reading,
                            meaning=meaning, source_id=sequence))
    return {
        "schema_version": 1,
        "source": dict(name="JMdict", url=SOURCE_URL, date=source_date,
                       sha256=hashlib.sha256(xml).hexdigest()),
        "selection": dict(limit=LIMIT, ranking="priority, two-kanji preference, frequency bucket",
                          glosses_per_word=3, senses_per_word=1),
        "entries": entries,
        "kanji": {literal: [word_ids[item[1]] for item in sorted(choices.values())]
                  for literal, choices in sorted(selected.items())},
    }


def validate_subset(data, literals):
    if data.get("schema_version") != 1 or data.get("selection", {}).get("limit") != LIMIT:
        raise ValueError("Unsupported compound subset format")
    source = data.get("source", {})
    if source.get("name") != "JMdict" or source.get("url") != SOURCE_URL:
        raise ValueError("Missing JMdict provenance")
    date.fromisoformat(source.get("date", ""))
    if not re.fullmatch(r"[0-9a-f]{64}", source.get("sha256", "")):
        raise ValueError("Invalid JMdict checksum")
    entries = {}
    words = set()
    for entry in data["entries"]:
        number, word = entry["id"], entry["word"]
        if (type(number) is not int or number <= 0 or number in entries or word in words
                or not 2 <= compound_length(word) <= 12 or len(word) > 12
                or type(entry["source_id"]) is not int or entry["source_id"] <= 0
                or not entry["reading"] or hiragana(entry["reading"]) != entry["reading"]
                or not isinstance(entry["meaning"], str) or not entry["meaning"].strip()):
            raise ValueError("Invalid compound entry")
        entries[number] = entry
        words.add(word)
    referenced = set()
    for literal, ids in data["kanji"].items():
        if (literal not in literals or not isinstance(ids, list)
                or not 1 <= len(ids) <= LIMIT or len(ids) != len(set(ids))):
            raise ValueError("Invalid kanji-compound association")
        for number in ids:
            if (type(number) is not int or number not in entries
                    or literal not in entries[number]["word"]):
                raise ValueError("Compound does not contain the linked kanji")
            referenced.add(number)
    if referenced != set(entries):
        raise ValueError("Unreferenced compound entries")
    return data


def load_subset(path, literals):
    try:
        data = json.loads(gzip.decompress(Path(path).read_bytes()).decode("utf-8"))
        return validate_subset(data, set(literals))
    except (KeyError, TypeError, AttributeError, EOFError, UnicodeError, ET.ParseError) as error:
        raise ValueError("Invalid compound subset: " + str(error)) from error


def encode_subset(data):
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")).encode("utf-8")
    return gzip.compress(raw, mtime=0)
