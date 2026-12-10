"""Inspect generated forms during dry runs without persistent stock changes."""

from dataclasses import replace
from fractions import Fraction

from ..balancing import summarize
from ..cups import integer
from .cards import sample


def weight_mask(count,seed,period):
    period = integer(period,'mask interval',1,20000)
    items = sample(count,seed)
    masked = [replace(item,quality=0) if i%period==0 else item for i,item in enumerate(items)]
    active = [row for row in masked if row.quality]
    output = summarize(masked)['result']
    result = summarize(active)['result']
    exact = ['average','spread','range','weighted_total','weight']
    return dict(total=len(items),masked=len(items)-len(active),period=period,active=len(active),
                average=output['average'],equivalent=all(output[field]==result[field] for field in exact))


def score_span(count,seed,windows):
    width = integer(windows,'preview window width',1,20000)
    entries = sample(count,seed)
    partitions = []
    for index in range(0,len(entries),width):
        form = entries[index:index+width]
        result = summarize(form)['result']
        partitions.append(dict(first=index,size=len(form),mean=result['average'],weight=result['weight']))
    weighted = sum(Fraction(*row['mean'])*row['weight'] for row in partitions if row['mean'] is not None)
    weight = sum(row['weight'] for row in partitions)
    mean = None
    if weight:
        reduced = weighted/weight
        mean = [reduced.numerator,reduced.denominator]
    return dict(forms=count,width=width,windows=partitions,joined=mean,whole=summarize(entries)['result']['average'])
