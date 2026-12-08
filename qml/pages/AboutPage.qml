import QtQuick 2.0
import Sailfish.Silica 1.0

Page {
    allowedOrientations: Orientation.All
    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height + Theme.paddingLarge
        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingLarge
            PageHeader { title: qsTr("About Kanji Flashcards") }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - x * 2
                text: qsTr("Kanji Flashcards for Sailfish OS\nVersion 0.1.0\n\nA native, offline-first adaptation of Kanji Flashcards for Windows Phone by Steffen Lehmann (2012). This is a separate project; the original app is unchanged.\n\nApplication code: GNU GPL version 3. Provided without warranty.")
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - x * 2
                text: qsTr("This application uses KANJIDIC2 data, copyright James William Breen and the Electronic Dictionary Research and Development Group (EDRDG), under Creative Commons Attribution-ShareAlike 4.0.\n\nThe bundled data is an English/Japanese subset converted to SQLite. Other translations and dictionary indexing systems have been omitted. EDRDG does not endorse this application. Dictionary data is provided without warranty.")
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Application license")
                onClicked: pageStack.push(Qt.resolvedUrl("TextPage.qml"),
                    { title: qsTr("GNU GPL v3"), source: Qt.resolvedUrl("../../COPYING") })
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Dictionary license")
                onClicked: pageStack.push(Qt.resolvedUrl("TextPage.qml"),
                    { title: qsTr("CC BY-SA 4.0"), source: Qt.resolvedUrl("../../licenses/CC-BY-SA-4.0.txt") })
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("KANJIDIC project")
                onClicked: Qt.openUrlExternally("https://www.edrdg.org/wiki/KANJIDIC_Project.html")
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("EDRDG license terms")
                onClicked: Qt.openUrlExternally("https://www.edrdg.org/edrdg/licence.html")
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Source code")
                onClicked: Qt.openUrlExternally("https://github.com/stejin/kanji-flashcards-sailfish")
            }
        }
        VerticalScrollDecorator {}
    }
}
