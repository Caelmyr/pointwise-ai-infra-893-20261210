"""Offline numerical stress checks for the tasting scoreboard."""

from dataclasses import replace
from fractions import Fraction
from math import ceil
from random import Random
from statistics import median
from time import perf_counter_ns
import tracemalloc

from ..balancing import summarize
from ..cups import integer
from .cards import sample


def check(count,cycles,seed):
    cycles = integer(cycles,'replay count',1,150)
    random = Random(seed)
    reports = []
    for cycle in range(cycles):
        next_seed = random.randrange(10**8)
        first = sample(count,next_seed)
        reference = summarize(first)
        shifted = [replace(row,first=row.first+1,second=row.second+1) for row in first]
        masked = [replace(row,first=0,second=20) if row.quality==0 else row for row in shifted]
        random.shuffle(masked)
        result = summarize(masked)
        reports.append(dict(replay=cycle,seed=next_seed,same=reference==result,
                            masked=sum(not row.quality for row in masked)))
    return dict(seed=seed,trials=cycles,passed=sum(row['same'] for row in reports),cases=reports)


def times(count,repeat,seed):
    repeat = integer(repeat,'timing repetitions',3,50)
    cards = sample(count,seed)
    elapsed = []
    for _ in range(repeat):
        started = perf_counter_ns()
        answer = summarize(cards)
        elapsed.append(perf_counter_ns()-started)
        if answer['result']['forms']!=len(cards):
            raise RuntimeError('benchmark lost incoming cards')
    tracemalloc.start()
    try:
        summarize(cards)
        _,peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return dict(rows=count,repeat=repeat,accepted=answer['result']['usable'],peak_bytes=peak,
                p95_ms=sorted(elapsed)[ceil(.95*repeat)-1]/1e6,p50_ms=median(elapsed)/1e6,
                rows_per_second=count*repeat*1e9/sum(elapsed),seed=seed)


def reference(count,seed):
    cards = sample(count,seed)
    fitted = summarize(cards)
    results = []
    for group, items in [('result',cards),('hot',[row for row in cards if row.water=='hot']),
                         ('cold',[row for row in cards if row.water=='cold'])]:
        exact_weight = sum(row.quality for row in items)
        mean = variance = None
        if exact_weight:
            average = Fraction(sum(row.delta()*row.quality for row in items),exact_weight)
            squared = sum(row.quality*(row.delta()-average)**2 for row in items)/exact_weight
            mean = [average.numerator,average.denominator]
            variance = [squared.numerator,squared.denominator]
        report = fitted['result'] if group=='result' else fitted['water'][group]
        results.append(dict(group=group,mean=mean,variance=variance,
                            matches=mean==report['average'] and variance==report['spread']))
    return dict(count=count,seed=seed,groups=results)
