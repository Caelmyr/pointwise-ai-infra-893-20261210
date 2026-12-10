"""Scale preparation cards and identify practical limits at the trim station."""

from fractions import Fraction

from ..cups import integer, temperature
from .formula import substitution


def yield_sheet(blend, water, count, tray):
    water = temperature(water)
    count = integer(count,'number of pouches',1,20000)
    tray = integer(tray,'tray pouch capacity',1,1000)
    ingredients = blend.grams(water,1)
    full,remainder = divmod(count,tray)
    return dict(blend=blend.name,water=water,pouches=count,full_trays=full,last_tray=remainder,
                mix_total=blend.grams(water,count),per_full_tray={key:value*tray for key,value in ingredients.items()},
                tail={key:value*remainder for key,value in ingredients.items()})


def composition(blend, water):
    weights = blend.grams(water,1)
    total = sum(weights.values())
    rows = []
    for material,amount in sorted(weights.items()):
        share = Fraction(amount,total)
        rows.append(dict(material=material,grams=amount,share=[share.numerator,share.denominator]))
    return dict(water=water,blend=blend.name,mix=rows,grams=total)


def quote_set(before,after,sets):
    sets = integer(sets,'paired set count',1,20000)
    reports = [substitution(before,after,water,sets) for water in ('hot','cold')]
    old_mix,new_mix = {},{}
    for record in reports:
        for row in record['parts']:
            ingredient = row['ingredient']
            old_mix[ingredient] = old_mix.get(ingredient,0)+row['before']
            new_mix[ingredient] = new_mix.get(ingredient,0)+row['last']
    return dict(first=before.name,last=after.name,pairs=sets,old=old_mix,new=new_mix,
                gram_change=sum(new_mix.values())-sum(old_mix.values()),water=reports)


def check_scale(blend,water,observed,tolerance=0):
    expect = blend.grams(water,1)
    tolerance = integer(tolerance,'per material tolerance',0,2000)
    records = []
    for name in sorted(expect.keys() | observed.keys()):
        actual = integer(observed.get(name,0),'weighed grams',0,20000)
        target = expect.get(name,0)
        difference = actual-target
        records.append(dict(ingredient=name,expected=target,observed=actual,delta=difference,
                            ok=abs(difference)<=tolerance and name in expect))
    return dict(blend=blend.name,water=water,stated_grams=sum(expect.values()),actual=sum(row['observed'] for row in records),
                acceptable=all(row['ok'] for row in records),amounts=records)


def strength_envelope(blend):
    flow = {water:blend.grams(water,1) for water in ('hot','cold')}
    overlay = [dict(material=key, hot=flow['hot'].get(key,0),cold=flow['cold'].get(key,0))
               for key in sorted(flow['hot'].keys() | flow['cold'].keys())]
    return dict(blend=blend.name,overlap=overlay,shared=[row['material'] for row in overlay if row['hot'] and row['cold']])
