"""Append-only grammar for stocked lots and their gram movement ledger."""

from ..cups import integer, key


class Pantry:
    def __init__(self,db):
        self.db = db
        db.executescript('''
            CREATE TABLE IF NOT EXISTS pantry (lot TEXT PRIMARY KEY,material TEXT NOT NULL,grams INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS stash (batch TEXT NOT NULL,lot TEXT NOT NULL,taken INTEGER NOT NULL,
                 PRIMARY KEY(batch,lot), FOREIGN KEY(lot) REFERENCES pantry(lot));
            CREATE INDEX IF NOT EXISTS stock_ingredient ON pantry(material,lot);
            CREATE INDEX IF NOT EXISTS stash_lot ON stash(lot);
        ''')

    def replenish(self,lot,material,grams):
        lot,material = key(lot,'lot'),key(material,'ingredient')
        grams = integer(grams,'initial grams',1,100000000)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO pantry VALUES(?,?,?)',(lot,material,grams))
            stored = self.single(lot)
            if (stored['material'],stored['initial'])!=(material,grams):
                raise ValueError('lot is already registered at different weight or ingredient')
        return stored

    def single(self,lot):
        key(lot,'lot')
        stored = self.db.execute('''SELECT p.material,p.grams,COALESCE(SUM(s.taken),0) FROM pantry p
            LEFT JOIN stash s ON p.lot=s.lot WHERE p.lot=? GROUP BY p.lot''',(lot,)).fetchone()
        if stored is None:
            raise ValueError('unknown pantry lot')
        material,grams,used = stored
        return dict(lot=lot,material=material,initial=grams,taken=used,left=grams-used)

    def inventory(self,material=None):
        args = () if material is None else (key(material,'ingredient'),)
        where = '' if not args else ' WHERE p.material=?'
        sql = '''SELECT p.lot,p.material,p.grams,COALESCE(SUM(s.taken),0) FROM pantry p
                 LEFT JOIN stash s ON s.lot=p.lot'''+where+' GROUP BY p.lot ORDER BY p.material,p.lot'
        return [dict(lot=lot,material=name,initial=grams,taken=used,left=grams-used)
                for lot,name,grams,used in self.db.execute(sql,args)]

    def debit(self,batch,allocations):
        key(batch,'packing batch')
        for row in allocations:
            self.db.execute('INSERT INTO stash VALUES(?,?,?)',(batch,row['lot'],row['grams']))

    def statement(self,lot):
        current = self.single(lot)
        rows = self.db.execute('SELECT batch,taken FROM stash WHERE lot=? ORDER BY rowid',(lot,))
        return current | dict(picks=[dict(batch=name, grams=amount) for name,amount in rows])

    def totals(self):
        merged = {}
        for row in self.inventory():
            entry = merged.setdefault(row['material'],dict(grams=0,lots=0,taken=0))
            entry['grams'] += row['left']
            entry['taken'] += row['taken']
            entry['lots'] += 1
        return merged
