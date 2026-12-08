QT += core sql testlib
QT -= gui
CONFIG += console testcase
greaterThan(QT_MAJOR_VERSION, 5) {
    CONFIG += c++17
} else {
    CONFIG += c++11
}
CONFIG -= app_bundle
TARGET = test_appmodel
INCLUDEPATH += ../src
SOURCES += test_appmodel.cpp ../src/appmodel.cpp
HEADERS += ../src/appmodel.h
DEFINES += DICTIONARY_PATH=\\\"$$clean_path($$PWD/../data/kanji.sqlite)\\\"
