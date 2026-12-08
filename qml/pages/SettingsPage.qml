import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    allowedOrientations: Orientation.All
    SilicaFlickable {
        anchors.fill: parent
        contentHeight: column.height + Theme.paddingLarge
        Column {
            id: column
            width: parent.width
            PageHeader { title: qsTr("Settings") }
            ErrorLabel {}
            SectionHeader { text: qsTr("Study order") }
            TextSwitch {
                text: qsTr("Shuffle flashcards")
                checked: appModel.studyShuffle
                onClicked: appModel.studyShuffle = checked
            }
            TextSwitch {
                text: qsTr("Shuffle review lists")
                checked: appModel.reviewShuffle
                onClicked: appModel.reviewShuffle = checked
            }
            SectionHeader { text: qsTr("Flashcard levels") }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                text: qsTr("These are the original JLPT levels 1–4, not modern N1–N5. Level 4 is the easiest. Changes apply when you open a study session.")
                wrapMode: Text.Wrap
                color: Theme.secondaryColor
                font.pixelSize: Theme.fontSizeSmall
            }
            Repeater {
                model: [4, 3, 2, 1, 0]
                delegate: TextSwitch {
                    width: column.width
                    text: modelData ? qsTr("Legacy JLPT level %1").arg(modelData)
                                    : qsTr("Unclassified kanji")
                    checked: (appModel.levelMask & (1 << modelData)) !== 0
                    onClicked: appModel.setLevelEnabled(modelData, checked)
                }
            }
        }
        VerticalScrollDecorator {}
    }
}
