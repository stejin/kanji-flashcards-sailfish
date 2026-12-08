import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All
    property bool searched: false

    SilicaListView {
        id: list
        anchors.fill: parent
        model: appModel.results
        PullDownMenu {
            MenuItem {
                text: qsTr("Study results")
                enabled: appModel.results.length > 0
                onClicked: {
                    if (appModel.startSearch())
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
        }
        header: Column {
            width: page.width
            PageHeader { title: qsTr("Lookup") }
            SearchField {
                id: searchField
                width: parent.width
                placeholderText: qsTr("Kanji, reading, or English")
                inputMethodHints: Qt.ImhNoPredictiveText
                EnterKey.iconSource: "image://theme/icon-m-search"
                EnterKey.onClicked: {
                    appModel.search(text)
                    page.searched = true
                    focus = false
                }
                onTextChanged: debounce.restart()
                Timer {
                    id: debounce
                    interval: 300
                    onTriggered: {
                        appModel.search(searchField.text)
                        page.searched = searchField.text.trim().length > 0
                    }
                }
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - x * 2
                text: qsTr("Paste kanji or search a meaning or reading. Unicode lookup accepts U+6F22 or 28450, not old Windows Phone IDs. Up to 100 results.")
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeSmall
                color: Theme.secondaryColor
            }
            ErrorLabel {}
        }
        delegate: BackgroundItem {
            width: list.width
            height: Theme.itemSizeLarge
            Label {
                id: glyph
                x: Theme.horizontalPageMargin
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.literal
                font.pixelSize: Theme.fontSizeHuge
                textFormat: Text.PlainText
            }
            Label {
                anchors.left: glyph.right
                anchors.leftMargin: Theme.paddingLarge
                anchors.right: parent.right
                anchors.rightMargin: Theme.horizontalPageMargin
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.meaning || qsTr("Meaning not available")
                truncationMode: TruncationMode.Fade
                maximumLineCount: 2
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                color: parent.highlighted ? Theme.highlightColor : Theme.primaryColor
            }
            onClicked: {
                if (appModel.startSingle(modelData.literal))
                    pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
            }
        }
        ViewPlaceholder {
            enabled: page.searched && appModel.results.length === 0
            text: qsTr("No kanji found")
            hintText: qsTr("Try a kanji, Japanese reading, or English meaning.")
        }
        VerticalScrollDecorator {}
    }
}
