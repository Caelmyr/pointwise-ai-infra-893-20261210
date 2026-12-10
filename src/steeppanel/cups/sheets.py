"""CSV interchange for tasting cards and control observations."""

import csv
import io

from .records import Blank, Form, clean_batch

FORM_COLUMNS = ('slip','session','person','material','water','order','first','second','quality')
BLANK_COLUMNS = ('slip','session','material','water','observer','trace')


def parse_sheet(text,kind):
    if kind not in ('flight','blank'):
        raise ValueError('choose flight or blank sheet')
    if not isinstance(text,str) or len(text)>2097152:
        raise ValueError('CSV must fit within 2 MiB')
    required = FORM_COLUMNS if kind=='flight' else BLANK_COLUMNS
    numbers = ('first','second','quality') if kind=='flight' else ('trace',)
    table = csv.DictReader(io.StringIO(text.removeprefix('\ufeff'),newline=''))
    if set(table.fieldnames or ())!=set(required) or len(table.fieldnames)!=len(required):
        raise ValueError('CSV columns do not match sheet')
    result = []
    for line,row in enumerate(table,2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f'CSV row {line} has the wrong width')
        try:
            row.update({field:int(row[field]) for field in numbers})
        except ValueError as exc:
            raise ValueError(f'CSV row {line} requires integers') from exc
        result.append(row)
    model = Form if kind=='flight' else Blank
    return [item.json() for item in clean_batch(result,model,20000)]


def to_csv(rows,kind):
    if kind not in ('flight','blank'):
        raise ValueError('choose flight or blank sheet')
    output = io.StringIO(newline='')
    table = csv.DictWriter(output,fieldnames=FORM_COLUMNS if kind=='flight' else BLANK_COLUMNS,lineterminator='\n')
    table.writeheader()
    table.writerows(row.json() for row in rows)
    return output.getvalue()


def attendance(rows):
    sessions = {}
    for row in rows:
        group = sessions.setdefault(row.session,dict(people=set(),temperatures=set(),materials=set(),forms=0,unscored=0))
        group['forms'] += 1
        group['people'].add(row.person)
        group['temperatures'].add(row.water)
        group['materials'].add(row.material)
        group['unscored'] += row.quality==0
    return [dict(session=session, people=len(item['people']),temperatures=sorted(item['temperatures']),
                 materials=sorted(item['materials']),forms=item['forms'],unscored=item['unscored'])
            for session,item in sorted(sessions.items())]


def blank_register(rows):
    observers = {}
    for row in rows:
        record = observers.setdefault(row.observer,dict(controls=0,peak=None,water=set()))
        record['controls'] += 1
        record['peak'] = max(row.trace,record['peak']) if record['peak'] is not None else row.trace
        record['water'].add(row.water)
    return [dict(observer=key,controls=item['controls'],peak=item['peak'],water=sorted(item['water']))
            for key,item in sorted(observers.items())]
