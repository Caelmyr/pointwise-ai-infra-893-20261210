"""Produce a regular pouch order from weighed ingredients and preserve the bill."""

import json

from ..cups import integer, key, temperature
from ..pantry import weigh_out


class Line:
    def __init__(self,db,pantry,catalog):
        self.db,self.pantry,self.catalog = db,pantry,catalog
        self.gate = None
        db.executescript('''
            CREATE TABLE IF NOT EXISTS packing (name TEXT PRIMARY KEY,request TEXT NOT NULL,output TEXT NOT NULL,
                served TEXT);
        ''')

    def plan(self,blend,water,count,allowed=None):
        water = temperature(water)
        count = integer(count,'pouch count',1,20000)
        formula = self.catalog.blend(blend)
        approval = self.catalog.approval(blend)
        if not approval or water not in approval['scope']:
            raise ValueError('blend is unavailable for this temperature')
        release = self.gate.require_water(blend,water) if self.gate is not None else None
        required = formula.grams(water,count)
        return dict(blend=blend,water=water,count=count,grams=required,approval=approval,
                    release=release) | weigh_out(self.pantry,required,allowed)

    def pack(self,name,blend,water,count,allowed=None):
        name = key(name,'batch')
        request = dict(blend=blend,water=water,count=count,allowed=allowed)
        if allowed is not None:
            if not isinstance(allowed,list) or len(allowed)>500:
                raise ValueError('allowed lots must be a bounded list')
            request['allowed'] = sorted({key(lot,'allowed lot') for lot in allowed})
        with self.db:
            self.db.execute('UPDATE packing SET output=output WHERE name=?',(name,))
            row = self.db.execute('SELECT request FROM packing WHERE name=?',(name,)).fetchone()
            if row:
                if json.loads(row[0])!=request:
                    raise ValueError('packing batch already binds other input')
                return self.read(name) | dict(reused=True)
            plan = self.plan(**request)
            if not plan['ready']:
                raise ValueError('pantry short for this packing batch')
            self.db.execute('INSERT INTO packing VALUES(?,?,?,NULL)',(name,json.dumps(request),json.dumps(plan)))
            self.pantry.debit(name,plan['allocations'])
        return self.read(name) | dict(reused=False)

    def read(self,name):
        saved = self.db.execute('SELECT output,served FROM packing WHERE name=?',(key(name,'batch'),)).fetchone()
        if saved is None:
            raise ValueError('unknown packing batch')
        return dict(batch=name,collection=saved[1]) | json.loads(saved[0])

    def collect(self,name,recipient):
        recipient = key(recipient,'recipient')
        with self.db:
            self.db.execute('UPDATE packing SET served=COALESCE(served,?) WHERE name=?',(recipient,name))
            row = self.read(name)
            if row['collection']!=recipient:
                raise ValueError('packing batch has been collected elsewhere')
        return row

    def listing(self,limit=50):
        limit = integer(limit,'packing list size',1,500)
        return [self.read(name) for (name,) in self.db.execute('SELECT name FROM packing ORDER BY rowid DESC LIMIT ?',(limit,))]
