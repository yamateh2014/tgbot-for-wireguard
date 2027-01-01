"""One existing clients database per server, plus personal preferences."""
import calendar
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, datetime, time
from pathlib import Path


def add_months(day, months):
    year, m = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, m + 1, min(day.day, calendar.monthrange(year, m + 1)[1]))


def end_of(day):
    return datetime.combine(day, time.max).isoformat()


@contextmanager
def db(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn, conn:
        yield conn


def init_db(path):
    with db(path) as c:
        c.execute("""CREATE TABLE IF NOT EXISTS clients (
            name TEXT PRIMARY KEY, expiry_date TEXT,
            status TEXT CHECK(status IN ('enabled','disabled')) DEFAULT 'enabled',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        c.execute("""CREATE TABLE IF NOT EXISTS notices (
            user INTEGER, name TEXT, expiry TEXT, stage INTEGER,
            PRIMARY KEY(user,name,expiry,stage))""")


def language(folder, uid, hint=None, choice=None):
    with db(Path(folder) / 'preferences.sqlite3') as c:
        c.execute("CREATE TABLE IF NOT EXISTS languages (user INTEGER PRIMARY KEY, lang TEXT)")
        if choice in ('en', 'ru'):
            c.execute("INSERT OR REPLACE INTO languages VALUES (?,?)", (uid, choice))
        row = c.execute("SELECT lang FROM languages WHERE user=?", (uid,)).fetchone()
        if row:
            return row[0]
        lang = 'ru' if (hint or '').lower().split('-')[0] == 'ru' else 'en'
        c.execute('INSERT OR IGNORE INTO languages VALUES (?,?)', (uid, lang))
        return lang


def clients(path):
    with db(path) as c:
        return dict(c.execute("SELECT name,expiry_date FROM clients ORDER BY name"))


def save(path, name, day):
    with db(path) as c:
        c.execute("INSERT OR REPLACE INTO clients(name,expiry_date,status) VALUES (?,?,'enabled')",
                  (name, end_of(day)))
        c.execute("DELETE FROM notices WHERE name=?", (name,))


def remove(path, name):
    with db(path) as c:
        c.execute("DELETE FROM clients WHERE name=?", (name,))
        c.execute("DELETE FROM notices WHERE name=?", (name,))


def status(path, name, enabled):
    with db(path) as c:
        c.execute("UPDATE clients SET status=? WHERE name=?",
                  ('enabled' if enabled else 'disabled', name))


def extend(path, name, months, today):
    with db(path) as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT expiry_date FROM clients WHERE name=?", (name,)).fetchone()
        if not row or not row[0]:
            return None
        new = add_months(max(today, date.fromisoformat(row[0][:10])), months)
        c.execute("UPDATE clients SET expiry_date=? WHERE name=?", (end_of(new), name))
        c.execute("DELETE FROM notices WHERE name=?", (name,))
        return new


def due(path, uid, today):
    with db(path) as c:
        for name, expiry in clients(path).items():
            if not expiry:
                continue
            try:
                days = (date.fromisoformat(expiry[:10]) - today).days
            except ValueError:
                continue
            if days not in (0, 1, 3):
                continue
            key = (uid, name, expiry, days)
            if not c.execute("SELECT 1 FROM notices WHERE user=? AND name=? AND expiry=? AND stage=?",
                             key).fetchone():
                yield key


def sent(path, key):
    with db(path) as c:
        c.execute("INSERT OR IGNORE INTO notices VALUES (?,?,?,?)", key)


def has_language(folder, uid):
    path = Path(folder) / 'preferences.sqlite3'
    if not path.exists():
        return False
    with db(path) as c:
        return bool(c.execute("SELECT 1 FROM languages WHERE user=?", (uid,)).fetchone())
