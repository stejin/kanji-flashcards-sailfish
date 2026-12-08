import QtQuick 2.0
import Sailfish.Silica 1.0

Label {
    x: Theme.horizontalPageMargin
    width: parent.width - 2 * x
    text: appModel.error
    visible: text.length > 0
    color: Theme.highlightColor
    wrapMode: Text.Wrap
    textFormat: Text.PlainText
    font.pixelSize: Theme.fontSizeSmall
}
