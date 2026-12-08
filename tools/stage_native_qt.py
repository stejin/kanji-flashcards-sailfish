#!/usr/bin/env python3
"""Extract trusted Qt development RPMs into a private, unprivileged build prefix.

Only a compiler and RPM tools need system installation. In particular this does
not install or replace EGL/GLES drivers on the phone.
"""
import argparse
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rpms", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    destination = args.destination.resolve()
    if destination == Path("/") or destination in (Path("/usr"), Path("/usr/local")):
        raise ValueError("A private build directory is required")
    marker = destination / ".kanji-native-build"
    if destination.exists() and any(destination.iterdir()) and not marker.exists():
        raise ValueError("Refusing to overwrite an unrelated directory")
    destination.mkdir(parents=True, exist_ok=True)
    marker.touch()
    prefixes = (
        "qt5-", "qml-rpm-macros-", "libsailfishapp-devel-",
        "mapplauncherd-qt5-devel-", "mesa-llvmpipe-libEGL-devel-",
        "mesa-llvmpipe-libGLESv2-devel-", "fontconfig-devel-",
        "freetype-devel-", "libpng-devel-", "expat-devel-", "zlib-devel-",
    )
    for package in sorted(args.rpms.glob("*.rpm")):
        if not package.name.startswith(prefixes):
            continue
        print("Staging", package.name, flush=True)
        payload = subprocess.Popen(["rpm2cpio", str(package)], stdout=subprocess.PIPE)
        extract = subprocess.Popen(
            ["cpio", "-idmu", "--quiet", "--no-absolute-filenames", "--no-preserve-owner"],
            stdin=payload.stdout, cwd=destination)
        payload.stdout.close()
        extract_code = extract.wait()
        payload_code = payload.wait()
        if extract_code or payload_code:
            raise RuntimeError("Cannot extract " + package.name)

    prefix = destination / "usr"
    include = str(prefix / "include")
    libraries = str(prefix / "lib")
    # The staged pkg-config/qmake metadata must find the staged headers, but all
    # system installation paths (e.g. /usr/share/app-id) stay unchanged.
    for path in destination.rglob("*"):
        if path.is_symlink() or not path.is_file() or path.suffix not in (".pc", ".pri", ".prf"):
            continue
        text = path.read_text()
        text = text.replace("/usr/include", include).replace("/usr/lib", libraries)
        if path.suffix == ".pc":
            text = text.replace("prefix=/usr\n", "prefix=" + str(prefix) + "\n")
        path.write_text(text)

    # Development RPMs contain unversioned linker symlinks, not the already
    # installed runtime libraries. Resolve them to the phone's existing files.
    for path in (prefix / "lib").rglob("*"):
        if not path.is_symlink() or path.exists():
            continue
        target = Path(os.readlink(str(path)))
        candidates = [Path("/usr/lib") / target.name, Path("/lib") / target.name]
        if ".so" in path.name:
            base = path.name.split(".so", 1)[0] + ".so"
            for version in ("", ".1", ".2", ".5", ".6"):
                candidates.append(Path("/usr/lib") / (base + version))
        replacement = next((p for p in candidates if p.is_file()), None)
        if replacement:
            path.unlink()
            path.symlink_to(replacement)

    qt_bin = prefix / "lib/qt5/bin"
    (qt_bin / "qt.conf").write_text(
        "[Paths]\nPrefix=" + str(prefix)
        + "\nHeaders=include/qt5\nLibraries=lib\nBinaries=lib/qt5/bin"
        + "\nData=share/qt5\nArchData=lib/qt5\nHostPrefix=" + str(prefix)
        + "\nHostData=share/qt5\nHostBinaries=lib/qt5/bin\n")
    subprocess.run([str(qt_bin / "qmake"), "-v"], check=True)
    print("Private Qt prefix:", prefix)


if __name__ == "__main__":
    main()
