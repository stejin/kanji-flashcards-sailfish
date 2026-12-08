#include "appmodel.h"

#include <QDir>
#include <QFileInfo>
#include <QJsonArray>
#include <QJsonDocument>
#include <QRegularExpression>
#include <QSet>
#include <QSqlError>
#include <QSqlQuery>
#include <QUuid>
#include <QVector>
#include <algorithm>
#include <random>

namespace {
const QString columns = QStringLiteral("id,literal,on_yomi,kun_yomi,meaning,jlpt,strokes");

bool execute(QSqlDatabase database, const QString &sql)
{
    QSqlQuery query(database);
    return query.exec(sql);
}
}

AppModel::AppModel(QObject *parent) : QObject(parent) {}

AppModel::~AppModel()
{
    const QString dictionaryConnection = m_dictionary.connectionName();
    const QString userConnection = m_user.connectionName();
    m_dictionary.close();
    m_user.close();
    m_dictionary = QSqlDatabase();
    m_user = QSqlDatabase();
    if (!dictionaryConnection.isEmpty())
        QSqlDatabase::removeDatabase(dictionaryConnection);
    if (!userConnection.isEmpty())
        QSqlDatabase::removeDatabase(userConnection);
}

bool AppModel::fail(const QString &message)
{
    m_error = message;
    emit errorChanged();
    return false;
}

void AppModel::clearError()
{
    m_error.clear();
    emit errorChanged();
}

bool AppModel::initialize(const QString &dictionaryPath, const QString &dataDirectory)
{
    if (m_ready || m_dictionary.isValid())
        return fail(tr("The dictionary has already been initialized."));
    if (!QFileInfo::exists(dictionaryPath))
        return fail(tr("Dictionary is missing. Reinstall the application."));
    if (!QDir().mkpath(dataDirectory))
        return fail(tr("Cannot create the application data directory."));

    const QString connection = QUuid::createUuid().toString();
    m_dictionary = QSqlDatabase::addDatabase(QStringLiteral("QSQLITE"), connection + "-dict");
    m_dictionary.setConnectOptions(QStringLiteral("QSQLITE_OPEN_READONLY"));
    m_dictionary.setDatabaseName(dictionaryPath);
    if (!m_dictionary.open())
        return fail(tr("Cannot open the dictionary: %1").arg(m_dictionary.lastError().text()));
    QSqlQuery version(m_dictionary);
    if (!version.exec(QStringLiteral("PRAGMA user_version")) || !version.next()
            || version.value(0).toInt() != 2)
        return fail(tr("Unsupported dictionary version."));
    QSqlQuery compoundSchema(m_dictionary);
    if (!compoundSchema.exec(QStringLiteral(
            "SELECT w.word,w.reading,w.meaning FROM compound_words w "
            "JOIN kanji_compounds k ON w.id=k.compound_id ORDER BY k.rank LIMIT 0")))
        return fail(tr("Compound dictionary is missing or damaged. Reinstall the application."));
    QSqlQuery total(m_dictionary);
    if (!total.exec(QStringLiteral("SELECT count(*) FROM kanji")) || !total.next()
            || total.value(0).toInt() == 0)
        return fail(tr("The dictionary is empty or damaged."));
    m_dictionaryCount = total.value(0).toInt();

    m_user = QSqlDatabase::addDatabase(QStringLiteral("QSQLITE"), connection + "-user");
    m_user.setDatabaseName(QDir(dataDirectory).filePath(QStringLiteral("study.sqlite")));
    if (!m_user.open())
        return fail(tr("Cannot open saved study data: %1").arg(m_user.lastError().text()));
    if (!execute(m_user, QStringLiteral("PRAGMA foreign_keys=ON"))
            || !execute(m_user, QStringLiteral("PRAGMA busy_timeout=3000")))
        return fail(tr("Cannot configure saved study data."));
    QSqlQuery userVersion(m_user);
    if (!userVersion.exec(QStringLiteral("PRAGMA user_version")) || !userVersion.next()
            || userVersion.value(0).toInt() > 1)
        return fail(tr("Saved data was created by a newer application version."));
    const QStringList schema = {
        QStringLiteral("CREATE TABLE IF NOT EXISTS review_lists ("
                       "id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE)"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS list_items ("
                       "list_id INTEGER NOT NULL REFERENCES review_lists(id) ON DELETE CASCADE,"
                       "literal TEXT NOT NULL,position INTEGER NOT NULL,"
                       "PRIMARY KEY(list_id,literal))"),
        QStringLiteral("CREATE TABLE IF NOT EXISTS sessions ("
                       "key TEXT PRIMARY KEY,sequence TEXT NOT NULL,"
                       "position INTEGER NOT NULL,completed INTEGER NOT NULL)"),
        QStringLiteral("PRAGMA user_version=1")
    };
    if (!m_user.transaction())
        return fail(tr("Cannot initialize saved study data."));
    for (const QString &sql : schema) {
        if (!execute(m_user, sql)) {
            m_user.rollback();
            return fail(tr("Cannot initialize saved study data."));
        }
    }
    if (!m_user.commit())
        return fail(tr("Cannot save study database schema."));
    m_settings.reset(new QSettings(QDir(dataDirectory).filePath(QStringLiteral("settings.ini")),
                                   QSettings::IniFormat));
    m_ready = true;
    emit readyChanged();
    emit listsChanged();
    emit settingsChanged();
    emit dailyChanged();
    return true;
}

QVariantMap AppModel::row(const QSqlQuery &query) const
{
    QVariantMap result;
    result.insert(QStringLiteral("id"), query.value(0));
    result.insert(QStringLiteral("literal"), query.value(1));
    result.insert(QStringLiteral("onYomi"), query.value(2));
    result.insert(QStringLiteral("kunYomi"), query.value(3));
    result.insert(QStringLiteral("meaning"), query.value(4));
    result.insert(QStringLiteral("jlpt"), query.value(5).isNull() ? 0 : query.value(5).toInt());
    result.insert(QStringLiteral("strokes"), query.value(6).isNull() ? 0 : query.value(6).toInt());
    result.insert(QStringLiteral("codepoint"),
                  QStringLiteral("U+%1").arg(query.value(0).toUInt(), 4, 16, QLatin1Char('0'))
                  .toUpper());
    return result;
}

QVariantMap AppModel::entry(const QString &literal) const
{
    if (!m_ready)
        return {};
    QSqlQuery query(m_dictionary);
    query.prepare(QStringLiteral("SELECT ") + columns + QStringLiteral(" FROM kanji WHERE literal=?"));
    query.addBindValue(literal);
    return query.exec() && query.next() ? row(query) : QVariantMap();
}

QVariantMap AppModel::current() const
{
    return m_session.isEmpty() ? QVariantMap() : entry(m_session.at(m_position));
}

QVariantList AppModel::compoundWords(const QString &literal) const
{
    QVariantList result;
    const auto codepoints = literal.toUcs4();
    if (!m_ready || codepoints.size() != 1)
        return result;
    QSqlQuery query(m_dictionary);
    query.prepare(QStringLiteral(
        "SELECT w.word,w.reading,w.meaning FROM kanji_compounds k "
        "JOIN compound_words w ON w.id=k.compound_id "
        "WHERE k.kanji_id=? ORDER BY k.rank LIMIT 5"));
    query.addBindValue(uint(codepoints.first()));
    if (!query.exec())
        return result;
    while (query.next()) {
        QVariantMap item;
        item.insert(QStringLiteral("word"), query.value(0));
        item.insert(QStringLiteral("reading"), query.value(1));
        item.insert(QStringLiteral("meaning"), query.value(2));
        result.append(item);
    }
    return result;
}

int AppModel::levelMask() const
{
    return m_settings ? m_settings->value(QStringLiteral("levelMask"), 28).toInt() : 28;
}

bool AppModel::studyShuffle() const
{
    return m_settings && m_settings->value(QStringLiteral("studyShuffle"), false).toBool();
}

bool AppModel::reviewShuffle() const
{
    return m_settings && m_settings->value(QStringLiteral("reviewShuffle"), false).toBool();
}

void AppModel::saveSetting(const QString &key, const QVariant &value)
{
    if (!m_ready)
        return;
    m_settings->setValue(key, value);
    m_settings->sync();
    if (m_settings->status() != QSettings::NoError)
        fail(tr("Cannot save settings."));
    emit settingsChanged();
}

void AppModel::setLevelMask(int mask) { saveSetting(QStringLiteral("levelMask"), mask & 31); }
void AppModel::setStudyShuffle(bool value) { saveSetting(QStringLiteral("studyShuffle"), value); }
void AppModel::setReviewShuffle(bool value)
{
    saveSetting(QStringLiteral("reviewShuffle"), value);
    emit listsChanged();
}

void AppModel::setLevelEnabled(int level, bool enabled)
{
    if (level < 0 || level > 4)
        return;
    const int bit = 1 << level;
    setLevelMask(enabled ? levelMask() | bit : levelMask() & ~bit);
}

bool AppModel::loadSession(const QString &key, const QString &title, const QStringList &items,
                          bool shuffle, bool resume, int listId)
{
    if (!m_ready)
        return false;
    clearError();
    if (items.isEmpty())
        return fail(tr("No kanji available. Select a level or add kanji to this list."));
    QStringList sequence = items;
    int position = 0;
    bool completed = false;
    bool restored = false;
    if (resume && !key.isEmpty()) {
        QSqlQuery query(m_user);
        query.prepare(QStringLiteral("SELECT sequence,position,completed FROM sessions WHERE key=?"));
        query.addBindValue(key);
        if (!query.exec())
            return fail(tr("Cannot restore the saved session."));
        if (query.next()) {
            const QJsonDocument json = QJsonDocument::fromJson(query.value(0).toByteArray());
            QStringList saved;
            for (const QJsonValue &value : json.array())
                saved.append(value.toString());
            QSet<QString> expected;
            QSet<QString> actual;
            for (const QString &literal : items)
                expected.insert(literal);
            for (const QString &literal : saved)
                actual.insert(literal);
            if (json.isArray() && saved.size() == items.size() && expected == actual) {
                sequence = saved;
                position = qBound(0, query.value(1).toInt(), int(sequence.size()) - 1);
                completed = query.value(2).toBool();
                restored = true;
            }
        }
    }
    if (shuffle && !restored) {
        std::mt19937 generator(std::random_device{}());
        std::shuffle(sequence.begin(), sequence.end(), generator);
    }
    m_session = sequence;
    m_position = position;
    m_completed = completed;
    m_sessionKey = key;
    m_sessionTitle = title;
    m_activeListId = listId;
    const bool saved = saveSession();
    emit sessionChanged();
    emit listsChanged();
    return saved;
}

bool AppModel::startFlashcards(bool resume)
{
    if (!m_ready)
        return false;
    QSqlQuery query(m_dictionary);
    query.prepare(QStringLiteral("SELECT literal FROM kanji "
                                 "WHERE (? & (1 << coalesce(jlpt,0))) != 0 ORDER BY id"));
    query.addBindValue(levelMask());
    if (!query.exec())
        return fail(tr("Cannot load flashcards."));
    QStringList items;
    while (query.next())
        items.append(query.value(0).toString());
    return loadSession(QStringLiteral("study:%1:%2").arg(levelMask()).arg(studyShuffle()),
                       tr("Flashcards"), items, studyShuffle(), resume);
}

QString AppModel::listName(int id) const
{
    if (!m_ready)
        return {};
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("SELECT name FROM review_lists WHERE id=?"));
    query.addBindValue(id);
    return query.exec() && query.next() ? query.value(0).toString() : QString();
}

bool AppModel::startReview(int id, bool resume)
{
    const QString name = listName(id);
    if (name.isEmpty())
        return fail(tr("Review list not found."));
    QStringList items;
    for (const QVariant &value : listItems(id))
        items.append(value.toMap().value(QStringLiteral("literal")).toString());
    return loadSession(QStringLiteral("list:%1:%2").arg(id).arg(reviewShuffle()),
                       name, items, reviewShuffle(), resume, id);
}

bool AppModel::startSingle(const QString &literal)
{
    if (entry(literal).isEmpty())
        return fail(tr("Kanji not found."));
    return loadSession(QString(), tr("Kanji details"), {literal}, false, false);
}

bool AppModel::startSearch()
{
    QStringList items;
    for (const QVariant &item : m_results)
        items.append(item.toMap().value(QStringLiteral("literal")).toString());
    return loadSession(QString(), tr("Lookup results"), items, false, false);
}

bool AppModel::saveSession()
{
    if (m_sessionKey.isEmpty())
        return true;
    QJsonArray sequence;
    for (const QString &literal : m_session)
        sequence.append(literal);
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("INSERT OR REPLACE INTO sessions VALUES (?,?,?,?)"));
    query.addBindValue(m_sessionKey);
    query.addBindValue(QString::fromUtf8(QJsonDocument(sequence).toJson(QJsonDocument::Compact)));
    query.addBindValue(m_position);
    query.addBindValue(m_completed);
    return query.exec() || fail(tr("Cannot save study progress."));
}

void AppModel::moveTo(int index)
{
    if (index < 0 || index >= m_session.size())
        return;
    m_position = index;
    saveSession();
    emit sessionChanged();
    if (m_activeListId > 0)
        emit listsChanged();
}

void AppModel::moveFirst() { moveTo(0); }
void AppModel::movePrevious() { moveTo(m_position - 1); }
void AppModel::moveLast() { moveTo(m_session.size() - 1); }
void AppModel::moveNext()
{
    if (!m_session.isEmpty() && m_position == m_session.size() - 1)
        markCompleted();
    else
        moveTo(m_position + 1);
}

void AppModel::markCompleted()
{
    if (m_session.isEmpty())
        return;
    m_completed = true;
    saveSession();
    emit sessionChanged();
    emit listsChanged();
}

void AppModel::refreshDaily() { emit dailyChanged(); }
QVariantMap AppModel::dailyKanji() const { return dailyForDate(QDate::currentDate()); }

QVariantMap AppModel::dailyForDate(const QDate &date) const
{
    if (!m_ready || !date.isValid())
        return {};
    QSqlQuery total(m_dictionary);
    if (!total.exec(QStringLiteral("SELECT count(*) FROM kanji WHERE jlpt IS NOT NULL"))
            || !total.next() || total.value(0).toInt() == 0)
        return {};
    const int count = total.value(0).toInt();
    const int offset = int((date.toJulianDay() % count + count) % count);
    QSqlQuery query(m_dictionary);
    query.prepare(QStringLiteral("SELECT ") + columns
                  + QStringLiteral(" FROM kanji WHERE jlpt IS NOT NULL ORDER BY id LIMIT 1 OFFSET ?"));
    query.addBindValue(offset);
    return query.exec() && query.next() ? row(query) : QVariantMap();
}

void AppModel::search(const QString &text)
{
    m_results.clear();
    clearError();
    if (!m_ready || text.trimmed().isEmpty()) {
        emit resultsChanged();
        return;
    }
    QSet<QString> found;
    const auto add = [this, &found](const QVariantMap &item) {
        const QString literal = item.value(QStringLiteral("literal")).toString();
        if (!item.isEmpty() && !found.contains(literal)) {
            found.insert(literal);
            m_results.append(item);
        }
    };
    const QRegularExpression token(QStringLiteral("U\\+[0-9a-fA-F]{4,6}|[0-9]+|."),
                                   QRegularExpression::DotMatchesEverythingOption
                                   | QRegularExpression::UseUnicodePropertiesOption);
    auto tokens = token.globalMatch(text.trimmed());
    while (tokens.hasNext() && m_results.size() < 100) {
        const QString value = tokens.next().captured();
        bool numeric = false;
        const uint id = value.startsWith(QStringLiteral("U+"))
                ? value.mid(2).toUInt(&numeric, 16) : value.toUInt(&numeric);
        if (numeric) {
            QSqlQuery query(m_dictionary);
            query.prepare(QStringLiteral("SELECT ") + columns + QStringLiteral(" FROM kanji WHERE id=?"));
            query.addBindValue(id);
            if (query.exec() && query.next())
                add(row(query));
        } else {
            add(entry(value));
        }
    }
    if (m_results.isEmpty()) {
        QSqlQuery query(m_dictionary);
        query.prepare(QStringLiteral("SELECT ") + columns + QStringLiteral(
            " FROM kanji WHERE instr(lower(meaning),lower(?))>0 "
            "OR instr(on_yomi,?)>0 OR instr(kun_yomi,?)>0 ORDER BY id LIMIT 100"));
        query.addBindValue(text.trimmed());
        query.addBindValue(text.trimmed());
        query.addBindValue(text.trimmed());
        if (!query.exec())
            fail(tr("Lookup failed."));
        else
            while (query.next())
                add(row(query));
    }
    emit resultsChanged();
}

QVariantList AppModel::reviewLists() const
{
    QVariantList result;
    if (!m_ready)
        return result;
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral(
        "SELECT l.id,l.name,(SELECT count(*) FROM list_items i WHERE i.list_id=l.id),"
        "coalesce(s.position,0),coalesce(s.completed,0) FROM review_lists l "
        "LEFT JOIN sessions s ON s.key=('list:' || l.id || ':' || ?) ORDER BY l.id"));
    query.addBindValue(reviewShuffle() ? 1 : 0);
    if (query.exec()) {
        while (query.next()) {
            QVariantMap item;
            item.insert(QStringLiteral("id"), query.value(0));
            item.insert(QStringLiteral("name"), query.value(1));
            item.insert(QStringLiteral("count"), query.value(2));
            item.insert(QStringLiteral("position"), query.value(2).toInt() ? query.value(3).toInt() + 1 : 0);
            item.insert(QStringLiteral("completed"), query.value(4).toBool());
            result.append(item);
        }
    }
    return result;
}

int AppModel::createList(const QString &name)
{
    if (!m_ready)
        return 0;
    const QString trimmed = name.trimmed();
    if (trimmed.isEmpty() || trimmed.size() > 100) {
        fail(tr("Use a list name between 1 and 100 characters."));
        return 0;
    }
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("INSERT INTO review_lists(name) VALUES (?)"));
    query.addBindValue(trimmed);
    if (!query.exec()) {
        fail(tr("Cannot create list. The name may already exist."));
        return 0;
    }
    clearError();
    emit listsChanged();
    return query.lastInsertId().toInt();
}

bool AppModel::renameList(int id, const QString &name)
{
    if (listName(id).isEmpty())
        return fail(tr("Review list not found."));
    if (name.trimmed().isEmpty() || name.trimmed().size() > 100)
        return fail(tr("Use a list name between 1 and 100 characters."));
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("UPDATE review_lists SET name=? WHERE id=?"));
    query.addBindValue(name.trimmed());
    query.addBindValue(id);
    if (!query.exec())
        return fail(tr("Cannot rename list. The name may already exist."));
    if (m_activeListId == id) {
        m_sessionTitle = name.trimmed();
        emit sessionChanged();
    }
    clearError();
    emit listsChanged();
    return true;
}

void AppModel::invalidateListSession(int id)
{
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("DELETE FROM sessions WHERE key IN (?,?)"));
    query.addBindValue(QStringLiteral("list:%1:0").arg(id));
    query.addBindValue(QStringLiteral("list:%1:1").arg(id));
    if (!query.exec())
        fail(tr("Cannot reset saved list progress."));
    if (m_activeListId == id) {
        // Stop the stale session rather than resurrect deleted memberships on save.
        m_session.clear();
        m_sessionKey.clear();
        m_sessionTitle.clear();
        m_position = 0;
        m_completed = false;
        m_activeListId = 0;
        emit sessionChanged();
    }
}

bool AppModel::deleteList(int id)
{
    if (listName(id).isEmpty())
        return fail(tr("Review list not found."));
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("DELETE FROM review_lists WHERE id=?"));
    query.addBindValue(id);
    if (!query.exec())
        return fail(tr("Cannot delete review list."));
    invalidateListSession(id);
    emit listsChanged();
    return true;
}

bool AppModel::addToList(int id, const QString &literal)
{
    if (listName(id).isEmpty() || entry(literal).isEmpty())
        return fail(tr("Review list or kanji not found."));
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("INSERT OR IGNORE INTO list_items(list_id,literal,position) "
                                 "SELECT ?,?,coalesce(max(position),-1)+1 FROM list_items WHERE list_id=?"));
    query.addBindValue(id);
    query.addBindValue(literal);
    query.addBindValue(id);
    if (!query.exec())
        return fail(tr("Cannot add kanji to the list."));
    if (query.numRowsAffected() > 0)
        invalidateListSession(id);
    clearError();
    emit listsChanged();
    return true;
}

bool AppModel::removeFromList(int id, const QString &literal)
{
    if (listName(id).isEmpty())
        return fail(tr("Review list not found."));
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("DELETE FROM list_items WHERE list_id=? AND literal=?"));
    query.addBindValue(id);
    query.addBindValue(literal);
    if (!query.exec())
        return fail(tr("Cannot remove kanji from the list."));
    if (query.numRowsAffected() > 0)
        invalidateListSession(id);
    clearError();
    emit listsChanged();
    return true;
}

bool AppModel::listContains(int id, const QString &literal) const
{
    if (!m_ready)
        return false;
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("SELECT 1 FROM list_items WHERE list_id=? AND literal=?"));
    query.addBindValue(id);
    query.addBindValue(literal);
    return query.exec() && query.next();
}

QVariantList AppModel::listItems(int id) const
{
    QVariantList result;
    if (!m_ready)
        return result;
    QSqlQuery query(m_user);
    query.prepare(QStringLiteral("SELECT literal FROM list_items WHERE list_id=? ORDER BY position"));
    query.addBindValue(id);
    if (query.exec()) {
        while (query.next()) {
            const QVariantMap item = entry(query.value(0).toString());
            if (!item.isEmpty())
                result.append(item);
        }
    }
    return result;
}
