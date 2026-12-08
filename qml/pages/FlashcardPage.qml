import QtQuick 2.0
import Sailfish.Silica 1.0
import "../components"

Page {
    id: page
    allowedOrientations: Orientation.All
    property bool revealed: false
    property var card: appModel.current
    property var compoundExamples: revealed && card.literal
                                   ? appModel.compoundWords(card.literal) : []
    Connections {
        target: appModel
        onSessionChanged: page.revealed = false
    }

    SilicaFlickable {
        id: flickable
        anchors.fill: parent
        contentHeight: column.height + Theme.paddingLarge
        PullDownMenu {
            MenuItem {
                text: qsTr("Last card")
                enabled: !slideAnimation.running && appModel.count > 0
                         && appModel.position < appModel.count
                onClicked: appModel.moveLast()
            }
            MenuItem {
                text: qsTr("First card")
                enabled: !slideAnimation.running && appModel.position > 1
                onClicked: appModel.moveFirst()
            }
            MenuItem {
                text: qsTr("Add to review list")
                enabled: appModel.count > 0
                onClicked: pageStack.push(Qt.resolvedUrl("ChooseListPage.qml"),
                                         { literal: page.card.literal })
            }
        }
        Column {
            id: column
            width: page.width
            spacing: Theme.paddingMedium
            PageHeader { title: appModel.sessionTitle || qsTr("Flashcards") }
            ErrorLabel {}
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                horizontalAlignment: Text.AlignHCenter
                text: appModel.count ? qsTr("%1 / %2").arg(appModel.position).arg(appModel.count)
                                      : qsTr("This session has ended.")
                color: Theme.secondaryColor
            }
            Item {
                id: kanjiViewport
                width: parent.width
                height: Math.min(page.width * 0.65, Theme.itemSizeExtraLarge * 3)
                enabled: appModel.count > 0
                clip: true
                property string outgoingLiteral: ""
                property int slideDirection: 1
                property real slideOffset: 0

                function navigate(direction) {
                    if (slideAnimation.running)
                        return
                    outgoingLiteral = page.card.literal || ""
                    slideDirection = direction
                    if (direction > 0)
                        appModel.moveNext()
                    else
                        appModel.movePrevious()
                    flickable.contentY = 0
                    // Finishing a session keeps the last card in place.
                    if ((page.card.literal || "") === outgoingLiteral)
                        return
                    slideOffset = direction * width
                    slideAnimation.start()
                }

                NumberAnimation {
                    id: slideAnimation
                    target: kanjiViewport
                    property: "slideOffset"
                    to: 0
                    duration: 500
                    easing.type: Easing.InOutQuad
                }

                Item { id: swipeOffset }
                Label {
                    anchors.centerIn: parent
                    text: page.card.literal || ""
                    font.pixelSize: parent.height * 0.75
                    transform: Translate { x: kanjiViewport.slideOffset }
                    color: kanjiTouch.pressed && !kanjiTouch.horizontalDrag
                           ? Theme.highlightColor : Theme.primaryColor
                    textFormat: Text.PlainText
                }
                Label {
                    anchors.centerIn: parent
                    text: kanjiViewport.outgoingLiteral
                    font.pixelSize: parent.height * 0.75
                    color: Theme.primaryColor
                    textFormat: Text.PlainText
                    visible: slideAnimation.running
                    transform: Translate {
                        x: kanjiViewport.slideOffset
                           - kanjiViewport.slideDirection * kanjiViewport.width
                    }
                }
                MouseArea {
                    id: kanjiTouch
                    anchors.fill: parent
                    enabled: !slideAnimation.running
                    property real pressX: 0
                    property real pressY: 0
                    property bool horizontalDrag: false
                    property real swipeThreshold: Math.max(Theme.itemSizeSmall, width * 0.15)
                    drag.target: swipeOffset
                    drag.axis: Drag.XAxis
                    drag.onActiveChanged: {
                        if (drag.active)
                            horizontalDrag = true
                    }
                    onPressed: {
                        pressX = mouse.x
                        pressY = mouse.y
                        horizontalDrag = false
                        swipeOffset.x = 0
                    }
                    onReleased: {
                        var dx = mouse.x - pressX
                        var dy = mouse.y - pressY
                        if (!horizontalDrag || Math.abs(dx) < swipeThreshold
                                || Math.abs(dx) <= Math.abs(dy))
                            return
                        if (dx < 0 && (appModel.position < appModel.count
                                      || !appModel.completed)) {
                            kanjiViewport.navigate(1)
                        } else if (dx > 0 && appModel.position > 1) {
                            kanjiViewport.navigate(-1)
                        }
                    }
                    onClicked: {
                        if (!horizontalDrag)
                            page.revealed = !page.revealed
                    }
                }
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                visible: appModel.count > 0
                text: qsTr("Swipe to move through list • Tap for details")
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeExtraSmall
                color: Theme.secondaryColor
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                text: appModel.count ? (page.card.codepoint || "") + " • "
                      + (page.card.strokes ? qsTr("%1 strokes").arg(page.card.strokes)
                                          : qsTr("Stroke count unknown")) + " • "
                      + (page.card.jlpt ? qsTr("Legacy JLPT %1").arg(page.card.jlpt)
                                       : qsTr("Unclassified")) : ""
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                font.pixelSize: Theme.fontSizeExtraSmall
                color: Theme.secondaryColor
            }
            Column {
                width: parent.width
                visible: page.revealed
                spacing: Theme.paddingMedium
                SectionHeader { text: qsTr("On-yomi") }
                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2 * x
                    text: (page.card.onYomi || qsTr("Not available")).replace(/\r?\n/g, ", ")
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
                SectionHeader { text: qsTr("Kun-yomi") }
                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2 * x
                    text: (page.card.kunYomi || qsTr("Not available")).replace(/\r?\n/g, ", ")
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
                SectionHeader { text: qsTr("Meaning") }
                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2 * x
                    text: (page.card.meaning || qsTr("Not available")).replace(/\r?\n/g, ", ")
                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
                SectionHeader { text: qsTr("Compound words") }
                Repeater {
                    model: page.compoundExamples
                    delegate: Label {
                        x: Theme.horizontalPageMargin
                        width: parent.width - 2 * x
                        text: modelData.word + " • " + modelData.reading + " • " + modelData.meaning
                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                        font.pixelSize: Theme.fontSizeSmall
                    }
                }
                Label {
                    x: Theme.horizontalPageMargin
                    width: parent.width - 2 * x
                    visible: page.compoundExamples.length === 0
                    text: qsTr("No compound examples available")
                    wrapMode: Text.Wrap
                    color: Theme.secondaryColor
                    font.pixelSize: Theme.fontSizeSmall
                }
            }
            Label {
                x: Theme.horizontalPageMargin
                width: parent.width - 2 * x
                visible: appModel.completed
                text: qsTr("Session completed. Your progress has been saved.")
                wrapMode: Text.Wrap
                color: Theme.highlightColor
                font.pixelSize: Theme.fontSizeSmall
            }
        }
        VerticalScrollDecorator {}
    }
}
