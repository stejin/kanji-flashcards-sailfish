import QtQuick 2.0
import Sailfish.Silica 1.0

Dialog {
    id: dialog
    property int listId: 0
    property string initialName: ""
    property string addLiteral: ""
    canAccept: nameField.text.trim().length > 0 && nameField.text.trim().length <= 100
    onAccepted: {
        if (listId > 0) {
            appModel.renameList(listId, nameField.text)
        } else {
            var createdId = appModel.createList(nameField.text)
            if (createdId > 0 && addLiteral.length > 0)
                appModel.addToList(createdId, addLiteral)
        }
    }

    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height
        Column {
            id: column
            width: parent.width
            DialogHeader {
                title: dialog.listId > 0 ? qsTr("Rename list") : qsTr("New review list")
                acceptText: qsTr("Save")
            }
            TextField {
                id: nameField
                width: parent.width
                text: dialog.initialName
                label: qsTr("List name")
                placeholderText: qsTr("List name")
                maximumLength: 100
                EnterKey.enabled: dialog.canAccept
                EnterKey.onClicked: dialog.accept()
            }
        }
    }
}
