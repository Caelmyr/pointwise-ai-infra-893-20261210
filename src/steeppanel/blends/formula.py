"""Fixed gram recipes for each water temperature and their preparation cards."""

import csv
from dataclasses import dataclass
import io

from ..cups import integer, key, temperature


@dataclass(frozen=True, slots=True)
class Blend:
    name: str
    formulas: dict

    @classmethod
    def read(cls,raw):
        if set(raw['formulas'])!={'hot','cold'}:
            raise ValueError('hot and cold recipes are required')
        recipes = {}
        for water,parts in raw['formulas'].items():
            if not isinstance(parts,dict) or not 1<=len(parts)<=24:
                raise ValueError('each recipe must contain 1–24 ingredients')
            materials = {key(name,'ingredient'):integer(amount,'grams per pouch',1,20000)
                         for name,amount in parts.items()}
            recipes[water] = dict(sorted(materials.items()))
        return cls(key(raw['name'],'blend'),recipes)

    def json(self):
        return dict(name=self.name,formulas=self.formulas)

    def grams(self,water,count):
        temperature(water)
        count = integer(count,'pouch count',1,20000)
        return {name:grams*count for name,grams in self.formulas[water].items()}

    def card(self,water):
        rows = self.grams(water,1)
        text = io.StringIO(newline='')
        out = csv.writer(text,lineterminator='\n')
        out.writerow(['ingredient','grams_per_pouch'])
        out.writerows(rows.items())
        return dict(blend=self.name,water=water,grams=sum(rows.values()),formula=rows,csv=text.getvalue())


def substitution(before,last,water,count):
    a,b = before.grams(water,count),last.grams(water,count)
    parts = []
    for ingredient in sorted(a.keys() | b.keys()):
        first,second = a.get(ingredient,0),b.get(ingredient,0)
        parts.append(dict(ingredient=ingredient,before=first,last=second,change=second-first))
    return dict(first=before.name,last=last.name,water=water,pouches=count,parts=parts,
                net_grams=sum(row['change'] for row in parts))
