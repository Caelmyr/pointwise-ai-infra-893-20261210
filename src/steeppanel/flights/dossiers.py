"""Tasting dossier, raw export and repeat-flight comparison."""

from ..balancing import scoreboard
from ..cups import attendance, blank_register, integer, key, temperature, to_csv


def dossier(book,name,threshold=3):
    meta,panel,blanks = book.evidence(name)
    return meta | dict(score=scoreboard(panel,blanks,threshold),sessions=attendance(panel),
                       control_observers=blank_register(blanks))


def render_forms(book,name,kind,water=None,material=None):
    if kind not in ('flight','blank'):
        raise ValueError('choose flight or blank sheet')
    if water is not None:
        temperature(water)
    if material is not None:
        key(material,'raw lot')
    _,panel,blanks = book.evidence(name)
    selected = panel if kind=='flight' else blanks
    filtered = [row for row in selected if (water is None or row.water==water) and
                (material is None or row.material==material)]
    return dict(flight=name,kind=kind,rows=len(filtered),csv=to_csv(filtered,kind))


def repeated_cards(book,first,last):
    _,before,early = book.evidence(first)
    _,after,late = book.evidence(last)
    pairs = []
    for kind,start,end in [('flight',before,after),('blank',early,late)]:
        left = {row.slip:row for row in start}
        right = {row.slip:row for row in end}
        common = sorted(left.keys() & right.keys())
        pairs.append(dict(kind=kind,exact=[name for name in common if left[name]==right[name]],
                          different=[name for name in common if left[name]!=right[name]],
                          first_only=sorted(left.keys()-right.keys()),last_only=sorted(right.keys()-left.keys())))
    return dict(first=first,last=last,overlap=pairs)


def take_sample(book,name,session,limit=50):
    session = key(session,'session')
    ceiling = integer(limit,'session form preview',1,200)
    meta,panel,controls = book.evidence(name)
    selected = [row.json() for row in panel if row.session==session]
    blank = [row.json() for row in controls if row.session==session]
    return meta | dict(session=session,forms=len(selected),control_count=len(blank),panel=selected[:ceiling],
                       controls=blank[:ceiling])


def raw_totals(book, name):
    from collections import Counter

    meta, forms, blanks = book.evidence(name)
    refreshments = Counter(row.material for row in blanks)
    presentations = Counter(row.material for row in forms)
    return meta | dict(materials=[dict(lot=lot,forms=presentations[lot],blanks=refreshments[lot])
                                 for lot in sorted(presentations.keys() | refreshments.keys())],
                       observers=len({row.observer for row in blanks}),participants=len({row.person for row in forms}))


def form_lookup(book, name, form, kind):
    key(form,'form key')
    meta, forms, blanks = book.evidence(name)
    if kind not in ('flight','blank'):
        raise ValueError('choose flight or blank sheet')
    rows = forms if kind=='flight' else blanks
    found = next((item for item in rows if item.slip==form),None)
    if found is None:
        raise ValueError('form is missing from the flight')
    return meta | dict(kind=kind,record=found.json())
