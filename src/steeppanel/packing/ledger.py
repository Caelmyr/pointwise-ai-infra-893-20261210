"""Report actual pack availability and match receipts with accurate packing labels."""

from .labels import label


def reconcile_label(line,name,csv_digest,temperature,pouches):
    from ..cups import integer, temperature as heat

    order = line.read(name)
    printout = label(line,name)
    heat(temperature)
    pouches = integer(pouches,'label pouch count',1,20000)
    problems = []
    if csv_digest!=printout['digest']:
        problems.append('different label bytes')
    if temperature!=order['water']:
        problems.append('different brewing temperature')
    if pouches!=order['count']:
        problems.append('different pouch count')
    return dict(batch=name,match=not problems,issues=problems,collection=order['collection'])


def recent_picks(line,recipient,limit=100):
    from ..cups import integer, key

    key(recipient,'recipient')
    limit = integer(limit,'pickup page size',1,500)
    query = 'SELECT name FROM packing WHERE served=? ORDER BY rowid DESC LIMIT ?'
    rows = []
    for (name,) in line.db.execute(query,(recipient,limit)):
        entry = line.read(name)
        rows.append(dict(batch=name,blend=entry['blend'],water=entry['water'],count=entry['count'],grams=entry['total']))
    return dict(recipient=recipient,pouches=sum(row['count'] for row in rows),rows=rows)


def overlap_ingredients(line,first,last):
    a,b = map(line.read,(first,last))
    ao = {row['lot']:row['grams'] for row in a['allocations']}
    bo = {row['lot']:row['grams'] for row in b['allocations']}
    return dict(first=first,last=last,common=[dict(lot=lot,first=ao[lot],last=bo[lot]) for lot in sorted(ao.keys() & bo.keys())],
                first_only=sorted(ao.keys()-bo.keys()),last_only=sorted(bo.keys()-ao.keys()))


def pickup_summary(line,name):
    from .labels import batch_audit

    actual = batch_audit(line,name)
    plan = line.read(name)
    grams = sum(actual['actual'].values())
    return dict(batch=name,planned=plan['total'],weighed=grams,recipient=actual['collected'],
                warehouse_pouches=0 if actual['collected'] else plan['count'],
                left_shop=plan['count'] if actual['collected'] else 0,
                valid=actual['correct'],water=actual['water'],blend=actual['blend'])


def blend_turnover(line,name,limit):
    line.catalog.blend(name)
    groups = {'hot':dict(closed=0,pending=0),'cold':dict(closed=0,pending=0)}
    for row in line.listing(limit):
        if row['blend']==name:
            state = 'closed' if row['collection'] else 'pending'
            groups[row['water']][state] += row['count']
    return dict(blend=name,water=groups)
