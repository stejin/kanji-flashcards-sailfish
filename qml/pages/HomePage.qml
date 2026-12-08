import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height + Theme.paddingLarge
        PullDownMenu {
            MenuItem {
                text: qsTr("About")
                onClicked: pageStack.push(Qt.resolvedUrl("AboutPage.qml"))
            }
            MenuItem {
                text: qsTr("Settings")
                enabled: appModel.ready
                onClicked: pageStack.push(Qt.resolvedUrl("SettingsPage.qml"))
            }
        }
        Column {
            id: column
            width: parent.width
            spacing: Theme.paddingMedium
            PageHeader { title: qsTr("Kanji Flashcards") }
            ErrorLabel {}
            SectionHeader { text: qsTr("Today's kanji") }
            BackgroundItem {
                width: parent.width
                height: Theme.itemSizeExtraLarge * 2
                enabled: appModel.ready && !!appModel.dailyKanji.literal
                Label {
                    anchors.centerIn: parent
                    text: appModel.dailyKanji.literal || ""
                    font.pixelSize: Theme.fontSizeHuge * 2.5
                    color: parent.highlighted ? Theme.highlightColor : Theme.primaryColor
                    textFormat: Text.PlainText
                }
                onClicked: {
                    if (appModel.startSingle(appModel.dailyKanji.literal))
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                text: qsTr("Tap the kanji to reveal its readings and meaning.")
                wrapMode: Text.Wrap
                horizontalAlignment: Text.AlignHCenter
                color: Theme.secondaryColor
                font.pixelSize: Theme.fontSizeSmall
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Continue flashcards")
                enabled: appModel.ready
                onClicked: {
                    if (appModel.startFlashcards(true))
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("New study session")
                enabled: appModel.ready
                onClicked: {
                    if (appModel.startFlashcards(false))
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Review lists")
                enabled: appModel.ready
                onClicked: pageStack.push(Qt.resolvedUrl("ReviewListsPage.qml"))
            }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Lookup")
                enabled: appModel.ready
                onClicked: pageStack.push(Qt.resolvedUrl("LookupPage.qml"))
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                text: qsTr("%1 kanji • works offline").arg(appModel.dictionaryCount)
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: Theme.fontSizeSmall
                color: Theme.secondaryColor
            }
        }
        VerticalScrollDecorator {}
    }
}
