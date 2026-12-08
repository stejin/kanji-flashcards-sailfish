import QtQuick 2.0
import Sailfish.Silica 1.0
import "pages"

ApplicationWindow {
    id: window
    initialPage: Component { HomePage {} }
    cover: Qt.resolvedUrl("cover/CoverPage.qml")
    allowedOrientations: defaultAllowedOrientations

    Connections {
        target: Qt.application
        onStateChanged: {
            if (Qt.application.state === Qt.ApplicationActive)
                appModel.refreshDaily()
        }
    }

    Timer {
        interval: 60000
        repeat: true
        running: Qt.application.state === Qt.ApplicationActive
        onTriggered: appModel.refreshDaily()
    }
}
