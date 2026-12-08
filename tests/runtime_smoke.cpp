#include <QCoreApplication>
#include <QCryptographicHash>
#include <QDebug>
#include <QFile>
#include <QSet>
#include <QSysInfo>
#include <QTemporaryDir>

#include "appmodel.h"

#define VERIFY(condition) \
    do { \
        if (!(condition)) { \
            qCritical() << "FAIL:" << #condition << "at line" << __LINE__; \
            return 1; \
        } \
    } while (false)

static QByteArray digest(const QString &path)
{
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly))
        return {};
    return QCryptographicHash::hash(file.readAll(), QCryptographicHash::Sha256);
}

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    VERIFY(app.arguments().size() == 2);
    qInfo() << "Runtime architecture:" << QSysInfo::buildCpuArchitecture()
            << "Qt:" << qVersion();
    const QString dictionary = app.arguments().at(1);
    const QByteArray before = digest(dictionary);
    VERIFY(!before.isEmpty());
    QTemporaryDir study;
    VERIFY(study.isValid());
    int listId = 0;
    {
        AppModel model;
        VERIFY(model.initialize(dictionary, study.path()));
        VERIFY(model.ready() && model.dictionaryCount() >= 13108);
        const auto examples = model.compoundWords(QString::fromUtf8("学"));
        VERIFY(examples.size() == 5);
        QSet<QString> words;
        bool school = false;
        for (const QVariant &value : examples) {
            const auto example = value.toMap();
            const QString word = example.value("word").toString();
            VERIFY(word.contains(QString::fromUtf8("学")));
            VERIFY(!example.value("reading").toString().isEmpty());
            VERIFY(!example.value("meaning").toString().isEmpty());
            words.insert(word);
            if (word == QString::fromUtf8("学校")) {
                VERIFY(example.value("reading").toString() == QString::fromUtf8("がっこう"));
                VERIFY(example.value("meaning").toString() == QStringLiteral("school"));
                school = true;
            }
        }
        VERIFY(school && words.size() == examples.size());
        VERIFY(model.compoundWords(QString::fromUtf8("学校")).isEmpty());
        VERIFY(model.compoundWords(QString::fromUtf8("💻")).isEmpty());
        qInfo() << "PASS: packaged dictionary, five bounded compounds and valid readings";

        const QString kanji = QString::fromUtf8("漢");
        const QString sun = QString::fromUtf8("日");
        listId = model.createList("Runtime smoke");
        VERIFY(listId > 0);
        VERIFY(model.addToList(listId, sun));
        VERIFY(model.addToList(listId, kanji));
        VERIFY(model.startReview(listId, false));
        model.moveNext();
        VERIFY(model.position() == 2);
        VERIFY(model.addToList(listId, sun));
        VERIFY(model.listItems(listId).size() == 2);
        VERIFY(model.position() == 2);
        VERIFY(model.current().value("literal").toString() == kanji);
        VERIFY(!model.compoundWords(kanji).isEmpty());
        model.search(kanji);
        VERIFY(!model.results().isEmpty());
        qInfo() << "PASS: lists, idempotent membership, navigation and search";
    }
    {
        AppModel resumed;
        VERIFY(resumed.initialize(dictionary, study.path()));
        VERIFY(resumed.startReview(listId, true));
        VERIFY(resumed.position() == 2 && resumed.count() == 2);
        VERIFY(resumed.current().value("literal").toString() == QString::fromUtf8("漢"));
        VERIFY(resumed.deleteList(listId));
        VERIFY(resumed.reviewLists().isEmpty());
    }
    VERIFY(digest(dictionary) == before);
    qInfo() << "PASS: persisted resume, deletion and unchanged read-only dictionary";
    qInfo() << "RUNTIME_SMOKE_PASSED (backend only; not a Sailfish UI test)";
    return 0;
}
