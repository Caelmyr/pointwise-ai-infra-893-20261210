"""Blend versions and the approvals used by the baseline filling line."""

from fractions import Fraction
import json

from ..cups import key
from .formula import Blend


class Catalog:
    def __init__(self,db,book):
        self.db,self.book = db,book
        db.executescript('''
            CREATE TABLE IF NOT EXISTS blends (name TEXT PRIMARY KEY,recipe TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS approvals (blend TEXT PRIMARY KEY, flight TEXT UNIQUE, evidence TEXT NOT NULL);
        ''')

    def register(self,raw):
        formula = Blend.read(raw)
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO blends VALUES(?,?)',(formula.name,json.dumps(formula.json())))
            if formula!=self.blend(formula.name):
                raise ValueError('recipe differs for registered blend')
        return formula.json()

    def blend(self,name):
        row = self.db.execute('SELECT recipe FROM blends WHERE name=?',(key(name,'blend'),)).fetchone()
        if row is None:
            raise ValueError('unknown blend')
        return Blend.read(json.loads(row[0]))

    def approval(self,name):
        self.blend(name)
        saved = self.db.execute('SELECT evidence FROM approvals WHERE blend=?',(name,)).fetchone()
        return json.loads(saved[0]) if saved else None

    def authorize(self,name,flight,score):
        self.blend(name)
        meta = self.book.meta(flight)
        if meta['trial']!=name:
            raise ValueError('dossier evaluates a different blend')
        average = score['result']['average']
        if average is None or score['result']['usable']<2 or Fraction(*average)<=0:
            raise ValueError('flight does not have enough positive blend support')
        entry = dict(blend=name,flight=flight,scope=['hot','cold'],digest=meta['digest'],average=average)
        return self._adopt(name,flight,entry)

    def prior(self,name,reference):
        self.blend(name)
        reference = key(reference,'prior recipe signoff')
        return self._adopt(name,None,dict(blend=name,prior=reference,scope=['hot','cold']))

    def _adopt(self,name,flight,entry):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO approvals VALUES(?,?,?)',(name,flight,json.dumps(entry)))
            actual = self.approval(name)
            if actual!=entry:
                raise ValueError('blend approval already binds other evidence')
        return actual

    def list(self):
        sql = 'SELECT name,recipe,evidence FROM blends LEFT JOIN approvals ON blends.name=approvals.blend ORDER BY name'
        return [dict(blend=key,formula=json.loads(formula)['formulas'],approval=json.loads(approval) if approval else None)
                for key,formula,approval in self.db.execute(sql)]
