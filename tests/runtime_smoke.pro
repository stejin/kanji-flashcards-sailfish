QT += core sql
QT -= gui
CONFIG += console c++11
CONFIG -= app_bundle
TARGET = runtime_smoke
INCLUDEPATH += ../src
SOURCES += runtime_smoke.cpp ../src/appmodel.cpp
HEADERS += ../src/appmodel.h
