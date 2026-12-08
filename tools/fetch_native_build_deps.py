#!/usr/bin/env python3
"""Stage matching official build RPMs; never install packages or change repositories.

The dependency selection is name/capability based. The phone's RPM solver MUST
validate version constraints and signatures before installation.
"""
import argparse
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen
import xml.etree.ElementTree as ET

NS = {
    "repo": "http://linux.duke.edu/metadata/repo",
    "c": "http://linux.duke.edu/metadata/common",
    "rpm": "http://linux.duke.edu/metadata/rpm",
}
REQUESTED = [
    "gcc-c++", "make", "qt5-qmake", "qt5-qtcore-devel", "qt5-qtgui-devel",
    "qt5-qtdeclarative-devel", "qt5-qtdeclarative-qtquick-devel",
    "qt5-qtsql-devel", "qt5-qttest-devel",
    "libsailfishapp-devel", "pkgconfig", "rpm-build",
]


def fetch(url):
    with urlopen(url, timeout=60) as response:
        return response.read()


def verify(data, algorithm, expected):
    if algorithm not in ("sha256", "sha512"):
        raise ValueError("Unsupported checksum algorithm: " + algorithm)
    if hashlib.new(algorithm, data).hexdigest() != expected:
        raise ValueError("Download checksum mismatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", required=True)
    parser.add_argument("--arch", default="armv7hl")
    parser.add_argument("--host", required=True)
    parser.add_argument("--ssh-key", required=True)
    parser.add_argument("--destination", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){3}", args.release):
        raise ValueError("Expected a four-part Sailfish release")
    if args.arch not in ("armv7hl", "aarch64", "i486"):
        raise ValueError("Unexpected architecture")
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    ssh = ["ssh", "-i", args.ssh_key, "-o", "IdentitiesOnly=yes",
           "-o", "ControlMaster=no", "-o", "ControlPath=none",
           "-o", "BatchMode=yes", args.host]

    def remote(command):
        return subprocess.check_output(ssh + [command], text=True).splitlines()

    installed = set(remote("rpm -qa --qf '%{NAME}\\n'"))
    capabilities = set(remote("rpm -qa --qf '[%{PROVIDENAME}\\n]'"))
    capabilities.update(remote("rpm -qa --qf '[%{FILENAMES}\\n]'"))
    base = f"https://releases.jolla.com/releases/{args.release}/jolla/{args.arch}/"
    repomd = ET.fromstring(fetch(base + "repodata/repomd.xml"))
    primary = next(n for n in repomd.findall("repo:data", NS)
                   if n.get("type") == "primary")
    relative = primary.find("repo:location", NS).get("href")
    if not relative.startswith("repodata/") or ".." in relative:
        raise ValueError("Unexpected primary metadata location")
    compressed = fetch(base + relative)
    checksum = primary.find("repo:checksum", NS)
    verify(compressed, checksum.get("type"), checksum.text)
    root = ET.fromstring(gzip.decompress(compressed))
    packages = {}
    providers = defaultdict(list)
    for node in root.findall("c:package", NS):
        if node.findtext("c:arch", namespaces=NS) not in (args.arch, "noarch"):
            continue
        name = node.findtext("c:name", namespaces=NS)
        packages[name] = node
        provides = [n.get("name") for n in node.findall("c:format/rpm:provides/rpm:entry", NS)]
        provides += [n.text for n in node.findall("c:format/c:file", NS)]
        for capability in provides:
            providers[capability].append(name)

    selected = {}
    pending = list(REQUESTED)
    while pending:
        required = pending.pop(0)
        if required in capabilities or required.startswith("rpmlib("):
            continue
        candidates = providers.get(required, [])
        if required in packages:
            candidates = [required] + [p for p in candidates if p != required]
        if not candidates:
            raise RuntimeError("No official provider for " + required)
        name = candidates[0]
        if name in installed:
            raise RuntimeError("Would require altering installed package: " + name)
        if name in selected:
            continue
        node = packages[name]
        selected[name] = node
        capabilities.update(n.get("name") for n in
                            node.findall("c:format/rpm:provides/rpm:entry", NS))
        capabilities.update(n.text for n in node.findall("c:format/c:file", NS))
        pending.extend(n.get("name") for n in node.findall("c:format/rpm:requires/rpm:entry", NS))

    total = sum(int(n.find("c:size", NS).get("package")) for n in selected.values())
    print(f"Staging {len(selected)} new packages, {total / 1024**2:.1f} MiB download", flush=True)
    manifest = []
    for name, node in sorted(selected.items()):
        location = node.find("c:location", NS).get("href")
        if location.startswith("/") or ".." in location or "://" in location:
            raise ValueError("Unexpected RPM location")
        filename = location.rsplit("/", 1)[-1]
        if not re.fullmatch(r"[A-Za-z0-9_.+~%-]+\.rpm", filename):
            raise ValueError("Unexpected RPM filename")
        path = destination / filename
        checksum = node.find("c:checksum", NS)
        if not path.exists():
            data = fetch(base + location)
            verify(data, checksum.get("type"), checksum.text)
            path.write_bytes(data)
        else:
            verify(path.read_bytes(), checksum.get("type"), checksum.text)
        print(filename, flush=True)
        manifest.append({"name": name, "file": filename, "checksum": checksum.text})
    (destination / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("All downloads verified. Run rpm --checksig and rpm --test on the phone before installing.")


if __name__ == "__main__":
    main()
