#ifndef APPMODEL_H
#define APPMODEL_H

#include <QObject>
#include <QDate>
#include <QSettings>
#include <QSqlDatabase>
#include <QStringList>
#include <QVariantList>
#include <QVariantMap>
#include <memory>

class QSqlQuery;

class AppModel : public QObject
{
    Q_OBJECT
    Q_PROPERTY(bool ready READ ready NOTIFY readyChanged)
    Q_PROPERTY(QString error READ error NOTIFY errorChanged)
    Q_PROPERTY(int dictionaryCount READ dictionaryCount NOTIFY readyChanged)
    Q_PROPERTY(QVariantMap current READ current NOTIFY sessionChanged)
    Q_PROPERTY(int position READ position NOTIFY sessionChanged)
    Q_PROPERTY(int count READ count NOTIFY sessionChanged)
    Q_PROPERTY(bool completed READ completed NOTIFY sessionChanged)
    Q_PROPERTY(QString sessionTitle READ sessionTitle NOTIFY sessionChanged)
    Q_PROPERTY(int activeListId READ activeListId NOTIFY sessionChanged)
    Q_PROPERTY(QVariantList reviewLists READ reviewLists NOTIFY listsChanged)
    Q_PROPERTY(QVariantList results READ results NOTIFY resultsChanged)
    Q_PROPERTY(int levelMask READ levelMask WRITE setLevelMask NOTIFY settingsChanged)
    Q_PROPERTY(bool studyShuffle READ studyShuffle WRITE setStudyShuffle NOTIFY settingsChanged)
    Q_PROPERTY(bool reviewShuffle READ reviewShuffle WRITE setReviewShuffle NOTIFY settingsChanged)
    Q_PROPERTY(QVariantMap dailyKanji READ dailyKanji NOTIFY dailyChanged)

public:
    explicit AppModel(QObject *parent = nullptr);
    ~AppModel() override;
    bool initialize(const QString &dictionaryPath, const QString &dataDirectory);
    bool ready() const { return m_ready; }
    QString error() const { return m_error; }
    int dictionaryCount() const { return m_dictionaryCount; }
    QVariantMap current() const;
    int position() const { return m_session.isEmpty() ? 0 : m_position + 1; }
    int count() const { return m_session.size(); }
    bool completed() const { return m_completed; }
    QString sessionTitle() const { return m_sessionTitle; }
    int activeListId() const { return m_activeListId; }
    QVariantList reviewLists() const;
    QVariantList results() const { return m_results; }
    int levelMask() const;
    void setLevelMask(int mask);
    bool studyShuffle() const;
    void setStudyShuffle(bool enabled);
    bool reviewShuffle() const;
    void setReviewShuffle(bool enabled);
    QVariantMap dailyKanji() const;
    QVariantMap dailyForDate(const QDate &date) const;

    Q_INVOKABLE void clearError();
    Q_INVOKABLE void refreshDaily();
    Q_INVOKABLE bool startFlashcards(bool resume = true);
    Q_INVOKABLE bool startReview(int listId, bool resume = true);
    Q_INVOKABLE bool startSingle(const QString &literal);
    Q_INVOKABLE bool startSearch();
    Q_INVOKABLE void moveFirst();
    Q_INVOKABLE void movePrevious();
    Q_INVOKABLE void moveNext();
    Q_INVOKABLE void moveLast();
    Q_INVOKABLE void markCompleted();
    Q_INVOKABLE void search(const QString &text);
    Q_INVOKABLE int createList(const QString &name);
    Q_INVOKABLE bool renameList(int listId, const QString &name);
    Q_INVOKABLE bool deleteList(int listId);
    Q_INVOKABLE bool addToList(int listId, const QString &literal);
    Q_INVOKABLE bool removeFromList(int listId, const QString &literal);
    Q_INVOKABLE bool listContains(int listId, const QString &literal) const;
    Q_INVOKABLE QVariantList listItems(int listId) const;
    Q_INVOKABLE QVariantList compoundWords(const QString &literal) const;
    Q_INVOKABLE void setLevelEnabled(int level, bool enabled);

signals:
    void readyChanged();
    void errorChanged();
    void sessionChanged();
    void listsChanged();
    void resultsChanged();
    void settingsChanged();
    void dailyChanged();

private:
    bool fail(const QString &message);
    QVariantMap entry(const QString &literal) const;
    QVariantMap row(const QSqlQuery &query) const;
    QString listName(int id) const;
    bool loadSession(const QString &key, const QString &title, const QStringList &items,
                     bool shuffle, bool resume, int listId = 0);
    void moveTo(int index);
    bool saveSession();
    void invalidateListSession(int listId);
    void saveSetting(const QString &key, const QVariant &value);

    QSqlDatabase m_dictionary;
    QSqlDatabase m_user;
    std::unique_ptr<QSettings> m_settings;
    bool m_ready = false;
    QString m_error;
    int m_dictionaryCount = 0;
    QStringList m_session;
    int m_position = 0;
    bool m_completed = false;
    QString m_sessionKey;
    QString m_sessionTitle;
    int m_activeListId = 0;
    QVariantList m_results;
};

#endif
