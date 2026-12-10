"""SQLite repository for blind flight submissions and evidence manifests."""

from hashlib import sha256
import json

from ..cups import Blank, Form, clean_batch, integer, key, parse_sheet


def freeze(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'))


class Book:
    def __init__(self,db):
        self.db = db
        db.executescript('''
            CREATE TABLE IF NOT EXISTS flights (name TEXT PRIMARY KEY,trial TEXT NOT NULL,content TEXT NOT NULL,digest TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS flight_trial ON flights(trial,name);
        ''')

    def store(self,name,trial,forms,blanks):
        name,trial = key(name,'flight'),key(trial,'trial blend')
        rows = clean_batch(forms,Form,20000)
        if not rows:
            raise ValueError('flight requires at least one tasting card')
        controls = clean_batch(blanks,Blank,20000)
        snapshot = dict(forms=[item.json() for item in rows],blanks=[item.json() for item in controls])
        content = freeze(snapshot)
        digest = sha256(freeze(dict(trial=trial,**snapshot)).encode()).hexdigest()
        with self.db:
            write = self.db.execute('INSERT OR IGNORE INTO flights VALUES(?,?,?,?)',(name,trial,content,digest))
            saved = self.meta(name)
            if saved['digest']!=digest:
                raise ValueError('flight name already reflects different source evidence')
        return saved | dict(created=bool(write.rowcount))

    def from_csv(self,name,trial,cards,checks):
        return self.store(name,trial,parse_sheet(cards,'flight'),parse_sheet(checks,'blank'))

    def meta(self,name):
        name = key(name,'flight')
        row = self.db.execute('SELECT trial,digest FROM flights WHERE name=?',(name,)).fetchone()
        if not row:
            raise ValueError('unknown tasting flight')
        return dict(flight=name,trial=row[0],digest=row[1])

    def evidence(self,name):
        meta = self.meta(name)
        encoded = self.db.execute('SELECT content FROM flights WHERE name=?',(name,)).fetchone()[0]
        content = json.loads(encoded)
        return meta,list(map(Form.read,content['forms'])),list(map(Blank.read,content['blanks']))

    def listing(self,trial,limit=30):
        trial = key(trial,'trial blend')
        limit = integer(limit,'flight list volume',1,200)
        sql = 'SELECT name,digest FROM flights WHERE trial=? ORDER BY name LIMIT ?'
        return [dict(flight=name,digest=digest,trial=trial) for name,digest in self.db.execute(sql,(trial,limit))]
