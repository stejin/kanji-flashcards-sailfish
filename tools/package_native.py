#!/usr/bin/env python3
"""Package a make-install payload without registering private build headers."""
import argparse
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--target", default="armv7hl", choices=("armv7hl", "aarch64", "i486"))
    args = parser.parse_args()
    top = args.destination.resolve()
    for directory in ("BUILD", "BUILDROOT", "RPMS", "SOURCES", "SPECS", "SRPMS"):
        (top / directory).mkdir(parents=True, exist_ok=True)
    source_spec = (ROOT / "rpm/harbour-kanjiflashcards.spec").read_text()
    fields = {}
    for name in ("Name", "Version", "Release", "Summary", "License", "URL"):
        fields[name] = re.search(r"^" + name + r":\s*(.+)$", source_spec, re.MULTILINE).group(1)
    package_root = fields["Name"] + "-" + fields["Version"]
    source_name = package_root + "-payload.tar.gz"
    payload = args.payload.resolve()
    if not (payload / "usr/bin" / fields["Name"]).is_file():
        raise ValueError("Staged application binary is missing")
    with tarfile.open(top / "SOURCES" / source_name, "w:gz") as archive:
        archive.add(payload / "usr", arcname=package_root + "/usr")
    headers = "\n".join(name + ": " + value for name, value in fields.items())
    requires = "\n".join(re.findall(r"^Requires:.+$", source_spec, re.MULTILINE))
    spec = headers + "\nSource0: " + source_name + "\n" + requires + """

%description
Native offline Sailfish OS kanji flashcards with readings, English meanings,
lookup, review lists and saved progress. Includes KANJIDIC2 and JMdict data by EDRDG.
This package wraps an application already compiled against the target device.

%prep
%setup -q

%install
mkdir -p %{buildroot}
cp -a usr %{buildroot}/

%files
%defattr(-,root,root,-)
%{_bindir}/%{name}
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/*/apps/%{name}.png
"""
    spec_path = top / "SPECS" / (fields["Name"] + ".spec")
    spec_path.write_text(spec)
    subprocess.run(["rpmbuild", "--target", args.target, "--define", "_topdir " + str(top),
                    "-bb", str(spec_path)], check=True)
    for rpm in (top / "RPMS").rglob("*.rpm"):
        print("Built RPM:", rpm)


if __name__ == "__main__":
    main()
