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
    SilicaListView {
        id: list
        anchors.fill: parent
        model: page.items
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
        delegate: ListItem {
            id: item
            property string literal: modelData.literal
            width: list.width
            contentHeight: Theme.itemSizeLarge
            menu: ContextMenu {
                MenuItem {
                    text: qsTr("Remove from list")
                    onClicked: {
                        var kanji = item.literal
                        item.remorseAction(qsTr("Removing"), function() {
                            appModel.removeFromList(page.listId, kanji)
                        })
                    }
                }
            }
            Label {
                id: glyph
                x: Theme.horizontalPageMargin
                anchors.verticalCenter: parent.verticalCenter
                text: item.literal
                font.pixelSize: Theme.fontSizeHuge
                textFormat: Text.PlainText
            }
            Label {
                anchors.left: glyph.right
                anchors.leftMargin: Theme.paddingLarge
                anchors.right: parent.right
                anchors.rightMargin: Theme.horizontalPageMargin
                anchors.verticalCenter: parent.verticalCenter
                text: modelData.meaning
                textFormat: Text.PlainText
                truncationMode: TruncationMode.Fade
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
