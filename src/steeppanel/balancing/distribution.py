"""Provide descriptive weighted shape summaries for the operator."""

from collections import Counter
from fractions import Fraction

from ..cups import integer, temperature
from .totals import rational


def histogram(forms,water=None):
    if water is not None:
        temperature(water)
    frequencies = Counter()
    raw = Counter()
    for row in forms:
        if water is not None and row.water!=water:
            continue
        delta = row.delta()
        frequencies[delta] += row.quality
        raw[delta] += 1
    rows = [dict(score=value,weight=frequencies[value],forms=raw[value]) for value in sorted(raw)]
    return dict(water=water,total_weight=sum(frequencies.values()),rows=rows)


def quantiles(forms,percentages,water=None):
    if not isinstance(percentages,list) or len(percentages)>100:
        raise ValueError('use at most 100 percentiles')
    prepared = [integer(p,'percentile',0,100) for p in percentages]
    weighted = histogram(forms,water)
    occupied = [row for row in weighted['rows'] if row['weight']]
    size = weighted['total_weight']
    values = []
    for p in prepared:
        rank = max(1,(p*size+99)//100)
        count = 0
        result = None
        for row in occupied:
            count += row['weight']
            if count>=rank:
                result = row['score']
                break
        values.append(dict(percentile=p,delta=result))
    return dict(weight=size,water=water,percentiles=values)


def median_dispersion(forms,water=None):
    counts = histogram(forms,water)
    if not counts['total_weight']:
        return dict(water=water,median=None,deviation=None,zero_weight=True)
    center = quantiles(forms,[50],water)['percentiles'][0]['delta']
    values = Counter()
    for point in counts['rows']:
        values[abs(point['score']-center)] += point['weight']
    halfway = (counts['total_weight']+1)//2
    consumed = 0
    for magnitude,weight in sorted(values.items()):
        consumed += weight
        if consumed>=halfway:
            return dict(water=water,median=center,deviation=magnitude,zero_weight=False)
    raise ValueError('missing weighted observations')


def difference_table(forms):
    means = Counter()
    weights = Counter()
    for row in forms:
        if not row.quality:
            continue
        a,b = row.values()
        means['A'] += row.quality*a
        means['B'] += row.quality*b
        weights[row.water] += row.quality
    total = sum(weights.values())
    return dict(weights=dict(weights),means={letter:rational(Fraction(means[letter],total)) if total else None for letter in ('A','B')})
