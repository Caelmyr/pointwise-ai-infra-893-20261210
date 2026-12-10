"""Trace ingredient lot movement and estimate stock availability limits."""

from collections import defaultdict

from ..cups import integer, key


def reservations(pantry, batches):
    if not isinstance(batches,list) or not 1<=len(batches)<=100:
        raise ValueError('request 1–100 packing batches')
    batches = sorted({key(batch,'production batch') for batch in batches})
    portions = defaultdict(int)
    by_order = {}
    for order in batches:
        table = list(pantry.db.execute('SELECT lot,taken FROM stash WHERE batch=? ORDER BY lot',(order,)))
        by_order[order] = [dict(lot=lot,grams=amount) for lot,amount in table]
        for lot,amount in table:
            portions[lot] += amount
    summary = [pantry.single(lot) | dict(selected_grams=grams) for lot,grams in sorted(portions.items())]
    return dict(orders=by_order,lots=summary,total=sum(portions.values()))


def reorder_list(pantry,floors):
    if not isinstance(floors,dict) or len(floors)>100:
        raise ValueError('floor list must be an object with up to 100 ingredients')
    stocks = pantry.totals()
    warnings = []
    for name,floor in sorted(floors.items()):
        key(name,'ingredient')
        floor = integer(floor,'minimum pantry grams',0,100000000)
        available = stocks.get(name,{}).get('grams',0)
        if available<floor:
            warnings.append(dict(ingredient=name,available=available,floor=floor,order=floor-available))
    return dict(materials=len(floors),reorder=warnings,total=sum(row['order'] for row in warnings))


def usage_by_ingredient(pantry,ingredient):
    ingredient = key(ingredient,'ingredient')
    parts = pantry.inventory(ingredient)
    returned = []
    for row in parts:
        uses = pantry.statement(row['lot'])['picks']
        returned.append(row | dict(batches=len(uses),latest=uses[-1]['batch'] if uses else None))
    return dict(ingredient=ingredient,lots=returned,usable=sum(row['left'] for row in parts))


def by_lot_usage(pantry,cutoff):
    cutoff = integer(cutoff,'low lot threshold',0,100000000)
    rows = [row for row in pantry.inventory() if row['left']<=cutoff]
    return dict(cutoff=cutoff,stranded=[row['lot'] for row in rows if row['left']>0],
                empty=[row['lot'] for row in rows if not row['left']],grams=sum(row['left'] for row in rows))
