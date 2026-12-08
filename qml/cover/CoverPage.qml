import QtQuick 2.0
import Sailfish.Silica 1.0

CoverBackground {
    Column {
        anchors.centerIn: parent
        width: parent.width - Theme.paddingMedium * 2
        Label {
            width: parent.width
            text: appModel.count ? appModel.current.literal : appModel.dailyKanji.literal || ""
            horizontalAlignment: Text.AlignHCenter
            font.pixelSize: Theme.fontSizeHuge * 1.5
            textFormat: Text.PlainText
        }
        Label {
            width: parent.width
            text: appModel.count ? appModel.position + " / " + appModel.count : qsTr("Today's kanji")
            horizontalAlignment: Text.AlignHCenter
            font.pixelSize: Theme.fontSizeSmall
            color: Theme.secondaryColor
        }
    }
    CoverActionList {
        enabled: appModel.count > 1
        CoverAction {
            iconSource: "image://theme/icon-cover-previous"
            onTriggered: appModel.movePrevious()
        }
        CoverAction {
            iconSource: "image://theme/icon-cover-next"
            onTriggered: appModel.moveNext()
        }
    }
}
