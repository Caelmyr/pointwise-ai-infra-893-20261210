"""Produce batch labels and audit actual take-down against the stored weigh-out."""

from collections import Counter
import csv
from hashlib import sha256
import io


def label(line,name):
    plan = line.read(name)
    text = io.StringIO(newline='')
    columns = ['batch','blend','water','pouches','ingredient','lot','grams']
    table = csv.DictWriter(text,fieldnames=columns,lineterminator='\n')
    table.writeheader()
    for row in plan['allocations']:
        table.writerow(dict(batch=name,blend=plan['blend'],water=plan['water'],pouches=plan['count'],**row))
    result = text.getvalue()
    return dict(batch=name,csv=result,digest=sha256(result.encode()).hexdigest(),rows=len(plan['allocations']))


def batch_audit(line,name):
    batch = line.read(name)
    sql = 'SELECT lot,taken FROM stash WHERE batch=? ORDER BY lot'
    booked = dict(line.db.execute(sql,(name,)))
    expected = {row['lot']:row['grams'] for row in batch['allocations']}
    product = Counter()
    for lot,grams in booked.items():
        stock = line.pantry.single(lot)
        product[stock['material']] += grams
    discrepancies = [dict(lot=lot,planned=expected.get(lot,0),deducted=booked.get(lot,0))
                     for lot in sorted(expected.keys() | booked.keys()) if expected.get(lot,0)!=booked.get(lot,0)]
    return dict(batch=name,correct=not discrepancies and product==batch['grams'],lots=discrepancies,actual=dict(product),
                collected=batch['collection'],water=batch['water'],blend=batch['blend'],count=batch['count'])


def daily(line,limit):
    boxes = {}
    for row in line.listing(limit):
        key = row['water'],row['blend']
        product = boxes.setdefault(key,dict(packed=0,collected=0,grams=0,batches=[]))
        product['packed'] += row['count']
        product['grams'] += row['total']
        if row['collection']:
            product['collected'] += row['count']
        product['batches'].append(row['batch'])
    return [dict(water=water,blend=blend,**value) for (water,blend),value in sorted(boxes.items())]
