"""Operator reports based on the scope and display settings of a flight."""

from collections import defaultdict
from fractions import Fraction

from ..cups import integer, temperature
from .totals import Support, marginal_blanks, rational, rates, summarize


def scoreboard(forms,blanks,threshold):
    limit = integer(threshold,'blank threshold',0,20)
    return summarize(forms) | dict(outcomes=rates(forms),blanks=marginal_blanks(blanks,limit),threshold=limit)


def split_tables(forms,group):
    labels = {'water','material','order','session'}
    if group not in labels:
        raise ValueError('unsupported reporting group')
    groups = defaultdict(Support)
    for form in forms:
        field = getattr(form,group)
        groups[field] = groups[field].observe(form)
    return dict(group=group,rows=[dict(value=key,**row.measure()) for key,row in sorted(groups.items())])


def by_participant(forms,water=None):
    if water is not None:
        temperature(water)
    people = defaultdict(Support)
    for form in forms:
        if water is None or form.water==water:
            people[form.person] = people[form.person].observe(form)
    return [dict(person=name,**stats.measure()) for name,stats in sorted(people.items())]


def compare(first,second):
    samples = []
    for label in ('hot','cold'):
        before,after = first['water'][label],second['water'][label]
        change = None
        if before['average'] is not None and after['average'] is not None:
            change = rational(Fraction(*after['average'])-Fraction(*before['average']))
        samples.append(dict(water=label,first=before['average'],last=after['average'],change=change,
                            support=[before['usable'],after['usable']]))
    return dict(water=samples,same_overall=first['result']['average']==second['result']['average'])


def extremes(forms, count=5):
    count = integer(count,'form count',1,1000)
    active = sorted((row for row in forms if row.quality),key=lambda row:(-abs(row.delta()),row.slip))
    return [dict(form=row.slip,water=row.water,material=row.material,difference=row.delta(),weight=row.quality)
            for row in active[:count]]
