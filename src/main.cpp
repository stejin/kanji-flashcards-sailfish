#include <QGuiApplication>
#include <QQmlContext>
#include <QQuickView>
#include <QStandardPaths>
#include <sailfishapp.h>
#include <memory>

#include "appmodel.h"

int main(int argc, char *argv[])
{
    std::unique_ptr<QGuiApplication> app(SailfishApp::application(argc, argv));
    app->setApplicationName(QStringLiteral("harbour-kanjiflashcards"));
    app->setOrganizationName(QStringLiteral("harbour-kanjiflashcards"));
    AppModel model;
    model.initialize(SailfishApp::pathTo(QStringLiteral("data/kanji.sqlite")).toLocalFile(),
                     QStandardPaths::writableLocation(QStandardPaths::AppDataLocation));
    std::unique_ptr<QQuickView> view(SailfishApp::createView());
    view->rootContext()->setContextProperty(QStringLiteral("appModel"), &model);
    view->setSource(SailfishApp::pathTo(QStringLiteral("qml/harbour-kanjiflashcards.qml")));
    if (view->status() == QQuickView::Error)
        return 1;
    view->show();
    return app->exec();
}
