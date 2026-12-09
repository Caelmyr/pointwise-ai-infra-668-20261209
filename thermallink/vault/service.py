from contextlib import closing, contextmanager
import sqlite3

from .contracts import Entry
from ..affine.service import Invalid


class ArchiveError(RuntimeError):
    pass


def explain(problem):
    code = getattr(problem,'sqlite_errorcode',None)
    category = (code & 255) if code else None
    if category in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
        return 'archive busy'
    if category in (sqlite3.SQLITE_READONLY,sqlite3.SQLITE_FULL):
        return 'archive write unavailable'
    return 'archive operation failed'


class Vault:
    def __init__(self, path):
        self.conn = sqlite3.connect(path,isolation_level=None)
        try:
            self.conn.execute('CREATE TABLE IF NOT EXISTS entries (family TEXT, key TEXT, body TEXT NOT NULL, PRIMARY KEY(family,key))')
        except sqlite3.DatabaseError:
            self.conn.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self,*exc):
        self.conn.close()

    @contextmanager
    def transaction(self):
        try:
            self.conn.execute('BEGIN IMMEDIATE')
        except sqlite3.DatabaseError as error:
            raise ArchiveError(explain(error)) from error
        try:
            yield
            self.conn.commit()
        except sqlite3.DatabaseError as error:
            self.conn.rollback()
            raise ArchiveError(explain(error)) from error
        except BaseException:
            self.conn.rollback()
            raise

    def get(self, family, name):
        with closing(self.conn.execute('SELECT body FROM entries WHERE family=? AND key=?',(family,name))) as rows:
            value = rows.fetchone()
        return Entry.deserialize(family,name,value[0]).body if value else None

    def require(self, family, name):
        value = self.get(family,name)
        if value is None:
            raise Invalid(f'unknown {family}')
        return value

    def save(self, family, name, body):
        if self.contains(family,name):
            raise Invalid(f'{family} already stored')
        self.conn.execute('INSERT INTO entries VALUES(?,?,?)',Entry(family,name,body).row())

    def save_batch(self, family, entries):
        def rows():
            for name, body in entries:
                yield Entry(family,name,body).row()

        try:
            self.conn.executemany('INSERT INTO entries VALUES(?,?,?)',rows())
        except sqlite3.IntegrityError as conflict:
            raise Invalid(f'{family} already stored') from conflict

    def update(self, family, name, body):
        self.conn.execute('INSERT INTO entries VALUES(?,?,?) ON CONFLICT(family,key) DO UPDATE SET body=excluded.body',
                          Entry(family,name,body).row())

    def page(self,family,after,limit):
        with closing(self.conn.execute('SELECT key FROM entries WHERE family=? AND key>? ORDER BY key LIMIT ?',
                                       (family,after,limit+1))) as rows:
            found = [r[0] for r in rows]
        return {'family':family,'keys':found[:limit],'next_after':found[limit-1] if len(found)>limit else None}

    def inventory(self):
        with closing(self.conn.execute('SELECT family,COUNT(*) FROM entries GROUP BY family ORDER BY family')) as rows:
            return dict(rows)

    def contains(self,family,name):
        with closing(self.conn.execute('SELECT 1 FROM entries WHERE family=? AND key=?',(family,name))) as rows:
            return rows.fetchone() is not None
