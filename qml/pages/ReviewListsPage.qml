import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All
    SilicaListView {
        id: list
        anchors.fill: parent
        model: appModel.reviewLists
        PullDownMenu {
            MenuItem {
                text: qsTr("New review list")
                onClicked: pageStack.push(Qt.resolvedUrl("ListNameDialog.qml"))
            }
        }
        header: Column {
            width: page.width
            PageHeader { title: qsTr("Review lists") }
            ErrorLabel {}
        }
        delegate: BackgroundItem {
            width: list.width
            height: Theme.itemSizeLarge
            Column {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                anchors.verticalCenter: parent.verticalCenter
                Label {
                    width: parent.width
                    text: modelData.name
                    truncationMode: TruncationMode.Fade
                    textFormat: Text.PlainText
                }
                Label {
                    width: parent.width
                    text: modelData.completed ? qsTr("%1 kanji • completed").arg(modelData.count)
                        : qsTr("%1 kanji • bookmark %2").arg(modelData.count).arg(modelData.position)
                    color: Theme.secondaryColor
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
            onClicked: pageStack.push(Qt.resolvedUrl("ReviewListPage.qml"),
                                     { listId: modelData.id, listTitle: modelData.name })
        }
        ViewPlaceholder {
            enabled: appModel.reviewLists.length === 0
            text: qsTr("No review lists")
            hintText: qsTr("Pull down to create a list. Add kanji from a flashcard's menu.")
        }
        VerticalScrollDecorator {}
    }
}
