cmake_minimum_required(VERSION 3.16)
project(kanjiflashcards_backend_tests LANGUAGES CXX)

# Host-side tests only. Use the .pro file and Sailfish SDK for the actual app.
set(CMAKE_AUTOMOC ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_package(QT NAMES Qt6 Qt5 REQUIRED COMPONENTS Core Sql Test)
find_package(Qt${QT_VERSION_MAJOR} REQUIRED COMPONENTS Core Sql Test)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
enable_testing()
add_custom_command(
    OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/kanji.sqlite"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/convert_dictionary.py"
            "${CMAKE_CURRENT_SOURCE_DIR}/data/source/kanjidic2.xml.gz"
            "${CMAKE_CURRENT_BINARY_DIR}/kanji.sqlite"
    DEPENDS tools/convert_dictionary.py tools/compound_dictionary.py
            data/source/kanjidic2.xml.gz data/source/compounds.json.gz
    VERBATIM)
add_custom_target(dictionary ALL DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/kanji.sqlite")
add_executable(test_appmodel tests/test_appmodel.cpp src/appmodel.cpp src/appmodel.h)
target_include_directories(test_appmodel PRIVATE src)
target_compile_definitions(test_appmodel PRIVATE
    DICTIONARY_PATH="${CMAKE_CURRENT_BINARY_DIR}/kanji.sqlite")
target_link_libraries(test_appmodel PRIVATE
    Qt${QT_VERSION_MAJOR}::Core Qt${QT_VERSION_MAJOR}::Sql Qt${QT_VERSION_MAJOR}::Test)
add_dependencies(test_appmodel dictionary)
add_test(NAME backend COMMAND test_appmodel)
add_test(NAME converter COMMAND "${Python3_EXECUTABLE}" -m unittest discover
    -s "${CMAKE_CURRENT_SOURCE_DIR}/tests" -p "test_*.py" -v)
