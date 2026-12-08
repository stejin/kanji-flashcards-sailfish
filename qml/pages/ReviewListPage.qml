import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All
    property int listId
    property string listTitle
    property var items: []

    function refresh() {
        items = appModel.listItems(listId)
        var lists = appModel.reviewLists
        for (var i = 0; i < lists.length; ++i)
            if (lists[i].id === listId)
                listTitle = lists[i].name
    }
    Component.onCompleted: refresh()
    Connections {
        target: appModel
        onListsChanged: page.refresh()
    }
    RemorsePopup { id: remorse }
    SilicaGridView {
        id: list
        anchors.fill: parent
        model: page.items
        cellWidth: width / Math.max(1, Math.floor(width / Theme.itemSizeExtraLarge))
        cellHeight: cellWidth
        PullDownMenu {
            MenuItem {
                text: qsTr("Delete list")
                onClicked: remorse.execute(qsTr("Deleting list"), function() {
                    if (appModel.deleteList(page.listId))
                        pageStack.pop()
                })
            }
            MenuItem {
                text: qsTr("Rename list")
                onClicked: pageStack.push(Qt.resolvedUrl("ListNameDialog.qml"),
                                         { listId: page.listId, initialName: page.listTitle })
            }
            MenuItem {
                text: qsTr("Start again")
                enabled: page.items.length > 0
                onClicked: {
                    if (appModel.startReview(page.listId, false))
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
            MenuItem {
                text: qsTr("Continue review")
                enabled: page.items.length > 0
                onClicked: {
                    if (appModel.startReview(page.listId, true))
                        pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
                }
            }
        }
        header: Column {
            width: page.width
            PageHeader { title: page.listTitle }
            ErrorLabel {}
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                text: qsTr("Hold a kanji to remove it. Changing a list resets its saved review session.")
                wrapMode: Text.Wrap
                color: Theme.secondaryColor
                font.pixelSize: Theme.fontSizeSmall
            }
        }
        delegate: BackgroundItem {
            id: item
            property string literal: modelData.literal
            width: list.cellWidth
            height: list.cellHeight
            Label {
                anchors.centerIn: parent
                text: item.literal
                font.pixelSize: Theme.fontSizeHuge
                color: item.highlighted ? Theme.highlightColor : Theme.primaryColor
                textFormat: Text.PlainText
            }
            onPressAndHold: {
                var kanji = item.literal
                remorse.execute(qsTr("Removing %1").arg(kanji), function() {
                    appModel.removeFromList(page.listId, kanji)
                })
            }
            onClicked: {
                if (appModel.startSingle(item.literal))
                    pageStack.push(Qt.resolvedUrl("FlashcardPage.qml"))
            }
        }
        ViewPlaceholder {
            enabled: page.items.length === 0
            text: qsTr("This list is empty")
            hintText: qsTr("Use Add to review list from a flashcard's menu.")
        }
        VerticalScrollDecorator {}
    }
}
