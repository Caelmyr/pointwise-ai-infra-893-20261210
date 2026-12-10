"""Anonymous tasting forms and independently observed palate controls."""

from dataclasses import asdict, dataclass
import re


def key(value, field='identifier'):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,59}',value):
        raise ValueError(f'invalid {field}')
    return value


def integer(value,label,low,high):
    if type(value) is not int or not low<=value<=high:
        raise ValueError(f'{label} must be {low}–{high}')
    return value


def temperature(value):
    if value not in ('hot','cold'):
        raise ValueError('temperature must be hot or cold')
    return value


@dataclass(frozen=True, slots=True)
class Form:
    slip: str
    session: str
    person: str
    material: str
    water: str
    order: str
    first: int
    second: int
    quality: int

    @classmethod
    def read(cls,row):
        if row['order'] not in ('AB','BA'):
            raise ValueError('presentation order must be AB or BA')
        return cls(key(row['slip'],'slip'),key(row['session'],'session'),key(row['person'],'participant'),
                   key(row['material'],'raw lot'),temperature(row['water']),row['order'],
                   integer(row['first'],'first preference',0,20),integer(row['second'],'second preference',0,20),
                   integer(row.get('quality',1),'quality weight',0,25))

    def values(self):
        return (self.first,self.second) if self.order=='AB' else (self.second,self.first)

    def delta(self):
        a,b = self.values()
        return b-a

    def json(self):
        return asdict(self)


@dataclass(frozen=True, slots=True)
class Blank:
    slip: str
    session: str
    material: str
    water: str
    observer: str
    trace: int

    @classmethod
    def read(cls,row):
        return cls(key(row['slip'],'control slip'),key(row['session'],'session'),key(row['material'],'raw lot'),
                   temperature(row['water']),key(row['observer'],'observer'),integer(row['trace'],'blank trace',0,20))

    def json(self):
        return asdict(self)


def clean_batch(source,model,limit):
    if not isinstance(source,list) or len(source)>limit:
        raise ValueError(f'forms must be a list with at most {limit} rows')
    saved = {}
    for raw in source:
        if not isinstance(raw,dict):
            raise ValueError('form must be an object')
        row = model.read(raw)
        previous = saved.setdefault(row.slip,row)
        if previous!=row:
            raise ValueError(f'conflicting form {row.slip}')
    return [saved[slip] for slip in sorted(saved)]
