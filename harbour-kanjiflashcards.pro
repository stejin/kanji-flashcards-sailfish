TARGET = harbour-kanjiflashcards
CONFIG += sailfishapp c++11
QT += quick qml sql

SOURCES += src/main.cpp src/appmodel.cpp
HEADERS += src/appmodel.h
SAILFISHAPP_ICONS = 86x86 108x108 128x128 172x172

# Always derive the packaged database from the self-contained source snapshot.
!system(python3 $$shell_quote($$PWD/tools/convert_dictionary.py)) {
    error(Dictionary conversion failed; Python 3 is required.)
}

dictionary.files = $$PWD/data/kanji.sqlite
dictionary.path = /usr/share/$$TARGET/data
notices.files = $$PWD/COPYING $$PWD/NOTICE $$PWD/licenses
notices.path = /usr/share/$$TARGET
INSTALLS += dictionary notices

DISTFILES += $$files(qml/*.qml) $$files(qml/pages/*.qml) \
    $$files(qml/components/*.qml) $$files(qml/cover/*.qml) \
    harbour-kanjiflashcards.desktop rpm/harbour-kanjiflashcards.spec \
    data/source/kanjidic2.xml.gz data/source/compounds.json.gz \
    tools/convert_dictionary.py tools/compound_dictionary.py tools/refresh_compounds.py
