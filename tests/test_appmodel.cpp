#include <QtTest>
#include <QCryptographicHash>
#include <QDir>
#include <QFile>
#include <QSet>
#include <QSqlQuery>
#include <QTemporaryDir>
#include <memory>

#include "appmodel.h"

class ModelTests : public QObject
{
    Q_OBJECT
private:
    std::unique_ptr<QTemporaryDir> directory;
    std::unique_ptr<AppModel> model;
    QByteArray dictionaryHash;

    QByteArray hash() const
    {
        QFile file(QString::fromUtf8(DICTIONARY_PATH));
        if (!file.open(QIODevice::ReadOnly))
            return {};
        return QCryptographicHash::hash(file.readAll(), QCryptographicHash::Sha256);
    }
    void reopen()
    {
        model.reset(new AppModel);
        QVERIFY2(model->initialize(QString::fromUtf8(DICTIONARY_PATH), directory->path()),
                 qPrintable(model->error()));
    }
    QString literal() const { return model->current().value("literal").toString(); }
    QStringList collect()
    {
        QStringList result;
        model->moveFirst();
        for (int i = 0; i < model->count(); ++i) {
            result.append(literal());
            model->moveNext();
        }
        return result;
    }
private slots:
    void init()
    {
        directory.reset(new QTemporaryDir);
        QVERIFY(directory->isValid());
        dictionaryHash = hash();
        QVERIFY(!dictionaryHash.isEmpty());
        reopen();
    }
    void cleanup()
    {
        model.reset();
        QCOMPARE(hash(), dictionaryHash);
        directory.reset();
    }
    void dictionaryAndDaily()
    {
        QVERIFY(model->ready());
        QVERIFY(model->dictionaryCount() >= 13108);
        const QDate date(2026, 12, 7);
        const QVariantMap a = model->dailyForDate(date);
        QVERIFY(!a.isEmpty());
        QCOMPARE(a, model->dailyForDate(date));
        QVERIFY(a != model->dailyForDate(date.addDays(1)));
        QVERIFY(model->dailyForDate(QDate()).isEmpty());
    }
    void lookup()
    {
        model->search(QString::fromUtf8("漢 漢 日 28450 U+65E5 💻"));
        QCOMPARE(model->results().size(), 2);
        QCOMPARE(model->results().at(0).toMap().value("literal").toString(),
                 QString::fromUtf8("漢"));
        QCOMPARE(model->results().at(1).toMap().value("literal").toString(),
                 QString::fromUtf8("日"));
        model->search(QStringLiteral("sun"));
        QVERIFY(!model->results().isEmpty());
        model->search(QString::fromUtf8("カン"));
        QVERIFY(!model->results().isEmpty());
        model->search(QStringLiteral("U+20BB7"));
        // Supplementary-plane characters must be a single lookup token.
        const auto numeric = model->results();
        model->search(QString::fromUtf8("𠮷"));
        QCOMPARE(model->results(), numeric);
        model->search(QStringLiteral("' OR 1=1; --"));
        QVERIFY(model->results().isEmpty());
        QVERIFY(!model->startSearch());
        model->search(QString());
        QVERIFY(model->results().isEmpty());
    }
    void filtersAndBoundaries()
    {
        model->setLevelMask(1 << 4);
        QVERIFY(model->startFlashcards(false));
        QVERIFY(model->count() > 0);
        const int count = model->count();
        model->movePrevious();
        QCOMPARE(model->position(), 1);
        for (int i = 0; i < count; ++i) {
            QCOMPARE(model->current().value("jlpt").toInt(), 4);
            model->moveNext();
        }
        QCOMPARE(model->position(), count);
        QVERIFY(model->completed());
        model->moveNext();
        QCOMPARE(model->position(), count);
        model->moveFirst();
        QCOMPARE(model->position(), 1);
        model->moveLast();
        QCOMPARE(model->position(), count);
        model->setLevelMask(0);
        QVERIFY(!model->startFlashcards());
        QVERIFY(!model->error().isEmpty());
        model->setLevelEnabled(0, true);
        QVERIFY(model->startFlashcards(false));
        QCOMPARE(model->current().value("jlpt").toInt(), 0);
    }
    void shuffleAndPersistence()
    {
        model->setLevelMask(16);
        model->setStudyShuffle(true);
        model->setReviewShuffle(true);
        QVERIFY(model->startFlashcards(false));
        const QStringList sequence = collect();
        QSet<QString> unique;
        for (const auto &item : sequence)
            unique.insert(item);
        QCOMPARE(unique.size(), sequence.size());
        model->moveFirst();
        model->moveNext();
        const QString second = literal();
        model.reset();
        reopen();
        QCOMPARE(model->levelMask(), 16);
        QVERIFY(model->studyShuffle());
        QVERIFY(model->reviewShuffle());
        QVERIFY(model->startFlashcards(true));
        QCOMPARE(model->position(), 2);
        QCOMPARE(literal(), second);
        QCOMPARE(collect(), sequence);
        QVERIFY(model->startFlashcards(false));
        QCOMPARE(model->position(), 1);
        QVERIFY(!model->completed());
    }
    void reviewLists()
    {
        const QString sun = QString::fromUtf8("日");
        const QString kanji = QString::fromUtf8("漢");
        QCOMPARE(model->createList(" "), 0);
        const int id = model->createList(" My list ");
        QVERIFY(id > 0);
        QCOMPARE(model->createList("My list"), 0);
        QVERIFY(!model->startReview(id));
        QVERIFY(model->addToList(id, sun));
        QVERIFY(model->addToList(id, sun));
        QVERIFY(model->addToList(id, kanji));
        QCOMPARE(model->listItems(id).size(), 2);
        QCOMPARE(model->listItems(id).first().toMap().value("literal").toString(), sun);
        QVERIFY(model->listContains(id, sun));
        QVERIFY(!model->addToList(id, "missing"));
        QVERIFY(model->startReview(id, false));
        QSignalSpy bookmarkChanged(model.get(), &AppModel::listsChanged);
        model->moveNext();
        QCOMPARE(bookmarkChanged.count(), 1);
        QCOMPARE(model->reviewLists().first().toMap().value("position").toInt(), 2);
        QCOMPARE(literal(), kanji);
        QVERIFY(model->renameList(id, "Renamed"));
        QCOMPARE(model->sessionTitle(), QStringLiteral("Renamed"));
        model.reset();
        reopen();
        QVERIFY(model->startReview(id, true));
        QCOMPARE(model->position(), 2);
        QCOMPARE(literal(), kanji);
        model->moveNext();
        QVERIFY(model->reviewLists().first().toMap().value("completed").toBool());
        QVERIFY(model->removeFromList(id, sun));
        QCOMPARE(model->count(), 0);
        QVERIFY(!model->listContains(id, sun));
        QVERIFY(model->startReview(id, true));
        QCOMPARE(model->position(), 1);
        QCOMPARE(model->count(), 1);
        QVERIFY(!model->completed());
        QVERIFY(model->deleteList(id));
        QCOMPARE(model->count(), 0);
        QVERIFY(model->reviewLists().isEmpty());
        QVERIFY(model->listItems(id).isEmpty());
        QVERIFY(!model->startReview(id));
    }
    void duplicateListMembershipIsIdempotent()
    {
        const QString sun = QString::fromUtf8("日");
        const QString kanji = QString::fromUtf8("漢");
        const int a = model->createList("A");
        const int b = model->createList("B");
        QVERIFY(a > 0 && b > 0);
        QVERIFY(model->addToList(a, sun));
        QVERIFY(model->addToList(a, kanji));
        const QVariantList original = model->listItems(a);
        QCOMPARE(original.size(), 2);
        QVERIFY(model->startReview(a, false));
        model->moveNext();
        QCOMPARE(model->position(), 2);
        QSignalSpy sessionChanged(model.get(), &AppModel::sessionChanged);
        for (int i = 0; i < 5; ++i) {
            QVERIFY(model->addToList(a, sun));
            QVERIFY(model->addToList(a, kanji));
        }
        QCOMPARE(model->listItems(a), original);
        QCOMPARE(model->count(), 2);
        QCOMPARE(model->position(), 2);
        QCOMPARE(literal(), kanji);
        QCOMPARE(sessionChanged.count(), 0);

        // Membership is unique within a list, not across different lists.
        QVERIFY(model->addToList(b, sun));
        QVERIFY(model->addToList(b, sun));
        QCOMPARE(model->listItems(b).size(), 1);
        QCOMPARE(model->listItems(a), original);
        model->moveNext();
        QVERIFY(model->completed());
        QVERIFY(model->addToList(a, kanji));
        QVERIFY(model->completed());

        model.reset();
        reopen();
        QCOMPARE(model->listItems(a), original);
        QCOMPARE(model->listItems(b).size(), 1);
        QVERIFY(model->addToList(a, sun));
        QCOMPARE(model->listItems(a), original);
        QVERIFY(model->startReview(a, true));
        QCOMPARE(model->count(), 2);
        QCOMPARE(model->position(), 2);
        QVERIFY(model->completed());
    }
    void compoundExamples()
    {
        AppModel uninitialized;
        QVERIFY(uninitialized.compoundWords(QString::fromUtf8("学")).isEmpty());
        QVERIFY(model->compoundWords(QString()).isEmpty());
        QVERIFY(model->compoundWords(QString::fromUtf8("学校")).isEmpty());
        QVERIFY(model->compoundWords(QStringLiteral("' OR 1=1")).isEmpty());
        QVERIFY(model->compoundWords(QString::fromUtf8("💻")).isEmpty());
        const auto examples = model->compoundWords(QString::fromUtf8("学"));
        QCOMPARE(examples.size(), 5);
        QSet<QString> words;
        bool hasSchool = false;
        for (const QVariant &value : examples) {
            const auto item = value.toMap();
            const QString word = item.value("word").toString();
            QVERIFY(word.contains(QString::fromUtf8("学")));
            QVERIFY(!item.value("reading").toString().isEmpty());
            QVERIFY(!item.value("meaning").toString().isEmpty());
            words.insert(word);
            if (word == QString::fromUtf8("学校")) {
                hasSchool = true;
                QCOMPARE(item.value("reading").toString(), QString::fromUtf8("がっこう"));
                QCOMPARE(item.value("meaning").toString(), QStringLiteral("school"));
            }
        }
        QVERIFY(hasSchool);
        QCOMPARE(words.size(), examples.size());
        const int id = model->createList("Compounds do not change progress");
        QVERIFY(model->addToList(id, QString::fromUtf8("学")));
        QVERIFY(model->addToList(id, QString::fromUtf8("漢")));
        QVERIFY(model->startReview(id, false));
        QSignalSpy sessionChanged(model.get(), &AppModel::sessionChanged);
        QSignalSpy listsChanged(model.get(), &AppModel::listsChanged);
        QCOMPARE(model->compoundWords(literal()), examples);
        QCOMPARE(sessionChanged.count(), 0);
        QCOMPARE(listsChanged.count(), 0);
        model->moveNext();
        const auto nextExamples = model->compoundWords(literal());
        QVERIFY(!nextExamples.isEmpty());
        for (const QVariant &value : nextExamples)
            QVERIFY(value.toMap().value("word").toString().contains(literal()));
        QCOMPARE(model->position(), 2);
        QCOMPARE(model->count(), 2);
        model.reset();
        reopen();
        QVERIFY(model->startReview(id, true));
        QCOMPARE(model->position(), 2);
        QCOMPARE(model->compoundWords(literal()), nextExamples);

        const QString connection = QStringLiteral("compound-coverage-test");
        QString missing, supplementary;
        {
            auto db = QSqlDatabase::addDatabase("QSQLITE", connection);
            db.setConnectOptions("QSQLITE_OPEN_READONLY");
            db.setDatabaseName(QString::fromUtf8(DICTIONARY_PATH));
            QVERIFY(db.open());
            QSqlQuery query(db);
            QVERIFY(query.exec("SELECT literal FROM kanji WHERE id NOT IN "
                               "(SELECT kanji_id FROM kanji_compounds) LIMIT 1"));
            QVERIFY(query.next());
            missing = query.value(0).toString();
            QVERIFY(query.exec("SELECT k.literal FROM kanji k JOIN kanji_compounds c "
                               "ON k.id=c.kanji_id WHERE k.id>65535 LIMIT 1"));
            QVERIFY(query.next());
            supplementary = query.value(0).toString();
        }
        QSqlDatabase::removeDatabase(connection);
        QVERIFY(model->compoundWords(missing).isEmpty());
        const auto rare = model->compoundWords(supplementary);
        QVERIFY(!rare.isEmpty() && rare.size() <= 5);
        for (const QVariant &value : rare)
            QVERIFY(value.toMap().value("word").toString().contains(supplementary));
    }
    void oldDictionaryRejectedWithoutChangingStudyData()
    {
        const QString oldPath = QDir(directory->path()).filePath("old.sqlite");
        QVERIFY(QFile::copy(QString::fromUtf8(DICTIONARY_PATH), oldPath));
        const QString connection = QStringLiteral("old-dictionary-test");
        {
            auto db = QSqlDatabase::addDatabase("QSQLITE", connection);
            db.setDatabaseName(oldPath);
            QVERIFY(db.open());
            QSqlQuery query(db);
            QVERIFY(query.exec("PRAGMA user_version=1"));
        }
        QSqlDatabase::removeDatabase(connection);
        AppModel old;
        QVERIFY(!old.initialize(oldPath, directory->path()));
        QVERIFY(!old.ready());
        QVERIFY(old.error().contains("dictionary version"));
        QVERIFY(model->ready());
    }
    void singleAndSearchSession()
    {
        QVERIFY(!model->startSingle("missing"));
        QVERIFY(model->startSingle(QString::fromUtf8("漢")));
        QCOMPARE(model->count(), 1);
        QCOMPARE(model->current().value("codepoint").toString(), QStringLiteral("U+6F22"));
        model->search(QString::fromUtf8("日漢"));
        QVERIFY(model->startSearch());
        QCOMPARE(model->count(), 2);
    }
    void corruptedSavedSession()
    {
        model->setLevelMask(16);
        QVERIFY(model->startFlashcards(false));
        model.reset();
        const QString name = QStringLiteral("corruption-test");
        {
            auto db = QSqlDatabase::addDatabase("QSQLITE", name);
            db.setDatabaseName(QDir(directory->path()).filePath("study.sqlite"));
            QVERIFY(db.open());
            QSqlQuery query(db);
            QVERIFY(query.exec("UPDATE sessions SET sequence='[\"missing\"]',position=999999"));
            db.close();
        }
        QSqlDatabase::removeDatabase(name);
        reopen();
        QVERIFY(model->startFlashcards(true));
        QCOMPARE(model->position(), 1);
        QVERIFY(model->count() > 1);
    }
    void missingDictionary()
    {
        AppModel other;
        QVERIFY(!other.initialize(QDir(directory->path()).filePath("missing.sqlite"), directory->path()));
        QVERIFY(!other.ready());
        QVERIFY(!other.error().isEmpty());
    }

    void supplementaryUnicode()
    {
        const QString connection = QStringLiteral("supplementary-test");
        QString supplementary;
        uint codepoint = 0;
        {
            auto db = QSqlDatabase::addDatabase("QSQLITE", connection);
            db.setConnectOptions("QSQLITE_OPEN_READONLY");
            db.setDatabaseName(QString::fromUtf8(DICTIONARY_PATH));
            QVERIFY(db.open());
            QSqlQuery query(db);
            QVERIFY(query.exec("SELECT id,literal FROM kanji WHERE id>65535 ORDER BY id LIMIT 1"));
            QVERIFY(query.next());
            codepoint = query.value(0).toUInt();
            supplementary = query.value(1).toString();
        }
        QSqlDatabase::removeDatabase(connection);
        QVERIFY(supplementary.size() == 2);
        model->search(supplementary + supplementary);
        QCOMPARE(model->results().size(), 1);
        QCOMPARE(model->results().first().toMap().value("id").toUInt(), codepoint);
        model->search(QStringLiteral("U+%1").arg(codepoint, 0, 16).toUpper());
        QCOMPARE(model->results().size(), 1);
        QCOMPARE(model->results().first().toMap().value("literal").toString(), supplementary);
    }

    void listValidationAndOrder()
    {
        const int a = model->createList("A");
        const int b = model->createList("B");
        QVERIFY(a > 0 && b > 0);
        QVERIFY(!model->renameList(a, "B"));
        QVERIFY(!model->renameList(a, "  "));
        QVERIFY(!model->renameList(9999, "Missing"));
        QVERIFY(model->addToList(a, QString::fromUtf8("日")));
        QVERIFY(model->addToList(a, QString::fromUtf8("月")));
        QVERIFY(model->removeFromList(a, QString::fromUtf8("日")));
        QVERIFY(model->addToList(a, QString::fromUtf8("日")));
        const auto items = model->listItems(a);
        QCOMPARE(items.size(), 2);
        QCOMPARE(items.first().toMap().value("literal").toString(), QString::fromUtf8("月"));
        QCOMPARE(items.last().toMap().value("literal").toString(), QString::fromUtf8("日"));
        model->setLevelMask(255);
        QCOMPARE(model->levelMask(), 31);
        model->setLevelEnabled(-1, false);
        model->setLevelEnabled(5, false);
        QCOMPARE(model->levelMask(), 31);
    }
};

QTEST_GUILESS_MAIN(ModelTests)
#include "test_appmodel.moc"
