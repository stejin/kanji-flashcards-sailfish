Name: harbour-kanjiflashcards
Version: 0.1.1
Release: 1
Summary: Offline kanji flashcards and review lists
License: GPL-3.0-only AND CC-BY-SA-4.0
URL: https://github.com/stejin/kanji-flashcards-sailfish
Source0: %{name}-%{version}.tar.gz

BuildRequires: pkgconfig(sailfishapp) >= 1.0.2
BuildRequires: pkgconfig(Qt5Core)
BuildRequires: pkgconfig(Qt5Quick)
BuildRequires: pkgconfig(Qt5Qml)
BuildRequires: pkgconfig(Qt5Sql)
BuildRequires: python3-base
Requires: sailfishsilica-qt5 >= 0.10.9
# The SQLite driver is part of the Sailfish platform (required by Lipstick).
# Qt SQL's library dependency is generated automatically from the executable.

%description
Native Sailfish OS kanji flashcards with Japanese readings, English meanings,
legacy JLPT filtering, offline lookup, saved review lists and study bookmarks.
Includes KANJIDIC2 and JMdict data by James William Breen and EDRDG
under CC BY-SA 4.0, including offline compound-word examples.

%prep
%setup -q

%build
%qmake5
make %{?_smp_mflags}

%install
rm -rf %{buildroot}
%qmake5_install
%{__strip} --strip-unneeded %{buildroot}%{_bindir}/%{name}

%files
%defattr(-,root,root,-)
%{_bindir}/%{name}
%{_datadir}/%{name}
%{_datadir}/applications/%{name}.desktop
%{_datadir}/icons/hicolor/*/apps/%{name}.png
