import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All
    property string literal
    property int revision: 0
    Connections {
        target: appModel
        onListsChanged: page.revision++
    }
    SilicaListView {
        id: list
        anchors.fill: parent
        model: appModel.reviewLists
        PullDownMenu {
            MenuItem {
                text: qsTr("New list")
                onClicked: pageStack.push(Qt.resolvedUrl("ListNameDialog.qml"),
                                         { addLiteral: page.literal })
            }
        }
        header: Column {
            width: page.width
            PageHeader { title: qsTr("Save %1 to a list").arg(page.literal) }
            ErrorLabel {}
        }
        delegate: TextSwitch {
            width: list.width
            text: modelData.name
            checked: {
                page.revision
                return appModel.listContains(modelData.id, page.literal)
            }
            onClicked: {
                if (checked)
                    appModel.addToList(modelData.id, page.literal)
                else
                    appModel.removeFromList(modelData.id, page.literal)
                page.revision++
            }
        }
        ViewPlaceholder {
            enabled: appModel.reviewLists.length === 0
            text: qsTr("No review lists")
            hintText: qsTr("Pull down to create a list and add this kanji.")
        }
        VerticalScrollDecorator {}
    }
}
