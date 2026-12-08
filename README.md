# Kanji Flashcards for Sailfish OS
A native, offline-first Qt/QML and Sailfish Silica adaptation of
[Kanji Flashcards for Windows Phone](https://github.com/stejin/Kanji-Flashcards-for-Windows-Phone).
This is a separate repository and does not depend on the old checkout.

## Features
- 13,108 kanji with Japanese on/kun readings, English meanings and stroke counts.
- Up to five offline compound examples per kanji where available, displayed as
  written word • hiragana reading • English meaning. Rare kanji may have none.
- Reveal/hide answers; sequential or shuffled flashcards with saved progress.
- Swipe left on the kanji for the next card, or right for the previous card.
  Tap the kanji to reveal/hide its answer; swipe left on the last card to finish.
- Original, pre-2010 JLPT levels 1–4, plus unclassified characters. These are **not** modern N1–N5 labels.
- Create, rename and delete review lists; add/remove kanji; resume reviews.
- Lookup kanji, readings and English meanings; study the results.
- Deterministic daily kanji and a native active cover.
- No runtime web-service dependency or network permission.

## Build the Sailfish application
Install the [official Sailfish SDK](https://docs.sailfishos.org/Tools/Sailfish_SDK/Installation/).
Intel macOS requires its supported VirtualBox build engine; Apple Silicon is not
an officially supported host. Python 3 is required in the build target to generate
SQLite data. The app uses Qt 5 APIs; the host Qt 6 build is only for backend tests.

Open `harbour-kanjiflashcards.pro` in Sailfish IDE. Select the kit matching your
phone's installed userspace architecture and OS release, then choose **Build RPM
Package for Manual Deployment**. Do not select an architecture solely from the
phone CPU; confirm it with `uname -m` and `rpm --eval '%{_arch}'` over SSH.

For command-line development, use the SDK's `bin/sfdk`. From this directory:

```sh
/path/to/SailfishOS/bin/sfdk tools list
/path/to/SailfishOS/bin/sfdk config target="installed-compatible-target"
/path/to/SailfishOS/bin/sfdk build
```

The `.pro` file rebuilds `data/kanji.sqlite` from the bundled compressed source;
no network or Windows database is needed to build. RPM packaging is defined in
`rpm/harbour-kanjiflashcards.spec`. Source archives must have a top-level
`harbour-kanjiflashcards-0.1.1/` directory when built directly with rpmbuild.

## Device deployment
Enable Sailfish Developer Mode and SSH. When connecting USB, choose the phone's
Developer mode USB connection. macOS must expose a USB network interface and a
route to the address shown in the phone's Developer Mode settings. The common
default is `192.168.2.15`; it is not guaranteed. If USB networking is unavailable
on macOS, use the phone's Wi-Fi address instead.

Configure SSH keys through the SDK, verify the host fingerprint, and select the
device in Sailfish IDE. Use **Deploy as RPM Package** to test actual installation.
Do not put passwords or private keys in this repository.

On-device verification must cover startup without connectivity, Japanese glyphs
(including rare characters), tap-to-reveal, left/right swipes on the kanji
(including first/last boundaries and swipe-to-finish), vertical scrolling,
first/last menu actions, all level
filters, shuffled-session resume, search, list editing, bookmarks after restart,
daily kanji, cover actions, and license screens. Validate the RPM and Sailjail
behavior on the actual target before publishing. A host test run does not
validate Silica UI behavior or RPM installation.

## Release builds
Keep a separate shadow-build directory for each architecture; switching targets
in a shared build directory can reuse incompatible object files.
For the ARMv7 release, from the project root:

```sh
mkdir -p build-release-armv7hl
cd build-release-armv7hl
/path/to/SailfishOS/bin/sfdk -c target=SailfishOS-5.1.0.11-armv7hl build ..
/path/to/SailfishOS/bin/sfdk -c target=SailfishOS-5.1.0.11-armv7hl check -s harbour \
  RPMS/harbour-kanjiflashcards-0.1.1-1.armv7hl.rpm
```

Select an installed target appropriate for the release instead of assuming that
the example SDK version is current. The spec strips the staged executable and
relies on automatically generated Qt SQL library dependencies; the SQLite driver
is supplied by the Sailfish platform.

`store/` contains draft listing, privacy, release and reviewer text plus the
latest reviewed screenshot. `build-store-submission/` is a local, ignored release
bundle; versioned folders such as `build-store-submission-0.1.1/` keep older
uploads separate. Each contains RPMs, corresponding source archive, icons, metadata, validator output
and SHA-256 checksums. Regenerate that bundle when the source or release changes.
Publishing the matching source and completing the Harbour account/metadata
review remain separate steps; a local validator pass is not store approval.

## Host-side tests
With CMake, Python 3, and Qt 5 or Qt 6 Core/Sql/Test development packages:

```sh
cmake -S . -B build-host
cmake --build build-host -j 4
ctest --test-dir build-host --output-on-failure
```

Alternatively, with qmake and make:

```sh
python3 tools/convert_dictionary.py
mkdir -p build-host
cd build-host
qmake ../tests/backend.pro
make -j4
./test_appmodel
cd ..
python3 -W error::ResourceWarning -m unittest discover -s tests -p 'test_*.py' -v
```

The qmake test target selects C++17 for Qt 6 and C++11 for Qt 5; the Sailfish app uses C++11.
GitHub Actions runs the converter and backend tests with Qt 5 on Linux.
No Sailfish SDK build is implied by this workflow.

### AArch64 backend runtime smoke test
`tests/runtime_smoke.pro` builds a display-independent Qt Core/Sql check without
QtTest. Run it under the SDK's AArch64 user-mode emulation, using the database
extracted from the exact release RPM:

```sh
mkdir -p build-aarch64-runtime/payload
tar -xf build-release-aarch64/RPMS/harbour-kanjiflashcards-0.1.1-1.aarch64.rpm \
  -C build-aarch64-runtime/payload
cd build-release-aarch64
/path/to/SailfishOS/bin/sfdk -c target=SailfishOS-5.1.0.11-aarch64 build-shell sh -c \
  'cd ../build-aarch64-runtime && qmake ../tests/runtime_smoke.pro && make -j4'
/path/to/SailfishOS/bin/sfdk -c target=SailfishOS-5.1.0.11-aarch64 build-shell \
  ../build-aarch64-runtime/runtime_smoke \
  ../build-aarch64-runtime/payload/usr/share/harbour-kanjiflashcards/data/kanji.sqlite
```

This executes AArch64 backend code with Qt 5.6.3, not the full packaged GUI.
It checks compounds, search, duplicate membership, navigation, saved progress and
dictionary preservation. A native AArch64 Sailfish UI/device test remains separate;
neither this check nor a 32-bit ARM phone run substitutes for that test.

## Native-device build fallback
The app has also been compiled and packaged directly on an Xperia XA2 running
Sailfish OS 5.0.0.78, with Qt 5.6.3 and **armv7hl userspace**. An aarch64 kernel
does not imply an aarch64 application target. Native backend and Python tests
passed, and the resulting RPM was installed and its home screen confirmed.
This is a sideloaded development build, not a Harbour-approved release.

Only install development tools with the device owner's approval. Keep the
compiler and headers matched to the installed OS, not an available OS upgrade.
`tools/fetch_native_build_deps.py` can download official matching-release RPMs
and verify their repository SHA-256 checksums. It never installs them or changes
repositories. Its capability-based selection is **not** a version-aware RPM
solver: review the package selection and run `rpm --test` before any installation.
In particular, do not install generic Mesa packages over libhybris graphics
drivers. A missing package-signing key is distinct from a failed digest; never
force a conflicting package transaction.

For the verified native build, compiler/RPM tools were installed in an
install-only transaction. Qt development files were extracted into a private
prefix using `tools/stage_native_qt.py`, not installed system-wide. Standard
Khronos `GLES2`, `GLES3`, `KHR`, and `EGL` API headers from the official SDK were
also staged under that prefix's `usr/include`; no SDK runtime libraries were
copied. GNU findutils was extracted into a separate private tools directory
because RPM build scripts need options missing from BusyBox's `xargs`.

With `QT_NATIVE` set to the private prefix's `usr` directory:

```sh
export PATH="$QT_NATIVE/lib/qt5/bin:$PATH"
export QMAKEFEATURES="$QT_NATIVE/share/qt5/mkspecs/features"
export PKG_CONFIG_PATH="$QT_NATIVE/lib/pkgconfig"
mkdir -p build-native
cd build-native
qmake ../harbour-kanjiflashcards.pro CONFIG+=release \
  "INCLUDEPATH+=$QT_NATIVE/include" "QMAKE_LIBDIR+=$QT_NATIVE/lib"
make -j2
make install INSTALL_ROOT="$PWD/../build-payload"
cd ..
```

Run `tests/backend.pro` with the same library search path and the Python tests
before packaging. Add the privately staged GNU `xargs`/`find` directory to PATH,
then package the already-compiled payload without installing private headers:

```sh
python3 tools/package_native.py build-payload build-rpmbuild --target armv7hl
rpm -ivh --test build-rpmbuild/RPMS/armv7hl/harbour-kanjiflashcards-0.1.1-1.armv7hl.rpm
```

`package_native.py` inherits the app metadata and explicit runtime requirements
from the normal SDK spec and preserves normal RPM post-processing and automatic
ELF dependency generation. It does not disable dependency checks or install the
result. Actual installation requires explicit authorization and privilege.

## Data, identity and persistence
`data/source/kanjidic2.xml.gz` is a reduced English/Japanese KANJIDIC2 snapshot.
`data/source/compounds.json.gz` is a compact, provenance-recorded JMdict subset.
`tools/convert_dictionary.py` validates both and atomically creates a read-only
schema-2 packaged dictionary with indexed compound associations. It requires no
network access. Character records use stable Unicode-scalar IDs: `漢` is decimal
`28450`, or `U+6F22`. These **do not match** old Windows Phone numeric IDs, which
came from a separately maintained database.

Lookup accepts pasted characters, Unicode IDs, English substrings and Japanese
readings; results are deduplicated and limited to 100. Partial kana readings may
match multiple characters. Missing readings/meanings are shown explicitly.

The packaged dictionary is separate from writable `study.sqlite` and
`settings.ini` under `QStandardPaths::AppDataLocation`. Review lists preserve
insertion order. Changing list membership resets that list's saved sessions;
resuming an unchanged shuffled session restores the exact order and bookmark.
Deleting a list cascades to its memberships. Back up the application's data
directory to preserve lists and study progress.

## Refreshing dictionary data
Maintainers should refresh regularly and before each release, as required by
[EDRDG's terms](https://www.edrdg.org/edrdg/licence.html):

```sh
python3 tools/refresh_dictionary.py
python3 tools/refresh_compounds.py
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

The refresh tool downloads the official XML via HTTPS, keeps only Japanese
readings, English meanings and selected metadata, validates the result and
updates the compressed source plus generated database. Review upstream changes,
update the snapshot date/version in `NOTICE`, rerun tests, and include the update
in the next app release. Users receive dictionary updates through new RPMs.

`refresh_compounds.py` downloads the official English JMdict XML over HTTPS and
keeps a bounded selection for the bundled kanji. It honors reading and sense
restrictions, prefers common two-kanji spellings, normalizes kana to hiragana
without guessing pronunciations, and keeps the first applicable English sense.
The selection is deterministic, deduplicated by written word and limited to five
words per kanji. It is not a precise frequency ranking. The current subset covers
5,375 of the 13,108 kanji; see `NOTICE` for its date, provenance and transformations.
The full upstream JMdict download is not packaged. Use `--source path/to/JMdict_e.gz`
to regenerate from a local snapshot. Missing/invalid data fails before replacing
the existing subset or database. Updating KANJIDIC validates existing vocabulary
links; a changed character inventory may require regenerating the subsets together.

## Licenses and credits
Application code and new icons: GNU GPL v3; see `COPYING`.
Original app: Steffen Lehmann, 2012.

KANJIDIC2 and JMdict are copyright James William Breen and the Electronic Dictionary
Research and Development Group and is used under **CC BY-SA 4.0**. This applies
separately to the dictionary subset and derived SQLite database. See `NOTICE`,
`licenses/`, and the in-app About page. Other-language translations and
dictionary indexing systems are not bundled. No endorsement is implied.
