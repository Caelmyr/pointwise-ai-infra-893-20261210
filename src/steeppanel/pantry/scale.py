"""Plan deterministic small shop weigh-outs using named pantry lots."""

from ..cups import key


def weigh_out(pantry,required,allowed=None):
    if allowed is not None:
        if not isinstance(allowed,list) or len(allowed)>500:
            raise ValueError('allowed lots must be a list with at most 500 IDs')
        pool = set(allowed)
        for lot in pool:
            pantry.single(lot)
    else:
        pool = None
    grouped = {}
    for row in pantry.inventory():
        if pool is None or row['lot'] in pool:
            grouped.setdefault(row['material'],[]).append(row)
    got,short = [],[]
    for item,need in sorted(required.items()):
        remaining = need
        for row in grouped.get(item,[]):
            amount = min(remaining,row['left'])
            if not amount:
                continue
            got.append(dict(ingredient=item,lot=row['lot'],grams=amount))
            remaining -= amount
            if not remaining:
                break
        if remaining:
            short.append(dict(ingredient=item,grams=remaining))
    return dict(allocations=got,short=short,ready=not short,total=sum(row['grams'] for row in got))


def inventory_delta(pantry,first,last):
    first,last = key(first,'first batch'),key(last,'last batch')
    changes = []
    sql = '''SELECT p.lot,p.material,SUM(CASE WHEN s.batch=? THEN s.taken ELSE 0 END),
        SUM(CASE WHEN s.batch=? THEN s.taken ELSE 0 END) FROM stash s JOIN pantry p ON s.lot=p.lot
        WHERE s.batch IN (?,?) GROUP BY p.lot ORDER BY p.material,p.lot'''
    for lot,ingredient,early,late in pantry.db.execute(sql,(first,last,first,last)):
        changes.append(dict(lot=lot,ingredient=ingredient,first=early,last=late,delta=late-early))
    return dict(first=first,last=last,lots=changes)


def feasible(pantry,blend,water,maximum):
    from ..cups import integer

    maximum = integer(maximum,'batch limit',1,20000)
    per_pouch = blend.grams(water,1)
    totals = pantry.totals()
    parts = []
    for item,grams in per_pouch.items():
        available = totals.get(item,{}).get('grams',0)
        parts.append(dict(ingredient=item,grams_each=grams,stock=available,support=available//grams))
    cap = min(maximum,*(row['support'] for row in parts))
    return dict(blend=blend.name,water=water,pouches=cap,limiting=[row['ingredient'] for row in parts if row['support']==cap],materials=parts)
