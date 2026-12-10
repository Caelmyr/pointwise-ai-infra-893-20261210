"""Compute exact marginal scoreboards for an existing tasting flight."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, slots=True)
class Support:
    count: int = 0
    usable: int = 0
    weight: int = 0
    total: int = 0
    squares: int = 0
    low: int | None = None
    high: int | None = None

    def observe(self,form):
        if not form.quality:
            return Support(self.count+1,self.usable,self.weight,self.total,self.squares,self.low,self.high)
        difference = form.delta()
        low = difference if self.low is None else min(self.low,difference)
        high = difference if self.high is None else max(self.high,difference)
        return Support(self.count+1,self.usable+1,self.weight+form.quality,self.total+difference*form.quality,
                       self.squares+difference*difference*form.quality,low,high)

    def measure(self):
        if self.weight:
            mean = Fraction(self.total,self.weight)
            variance = Fraction(self.squares,self.weight)-mean**2
        else:
            mean = variance = None
        return dict(forms=self.count,usable=self.usable,weight=self.weight,weighted_total=self.total,
                    average=rational(mean),spread=rational(variance),range=[self.low,self.high])


def rational(value):
    return [value.numerator,value.denominator] if value is not None else None


def summarize(forms):
    value = Support()
    temperatures = {'hot':Support(),'cold':Support()}
    orders = Counter()
    for form in forms:
        value = value.observe(form)
        temperatures[form.water] = temperatures[form.water].observe(form)
        if form.quality:
            orders[form.order] += 1
    return dict(result=value.measure(),water={name:stats.measure() for name,stats in temperatures.items()},
                presentation=dict(sorted(orders.items())))


def marginal_blanks(blanks,limit):
    summary = Counter()
    for row in blanks:
        summary[row.water] += row.trace>limit
    return dict(rows=len(blanks),above=sum(summary.values()),by_water={key:summary[key] for key in ('hot','cold')})


def rates(forms):
    buckets = {'win':0,'tie':0,'loss':0}
    weight = 0
    for form in forms:
        difference = form.delta()
        weight += form.quality
        tag = 'win' if difference>0 else 'loss' if difference<0 else 'tie'
        buckets[tag] += form.quality
    return dict(weight=weight,outcomes=buckets,win_rate=rational(Fraction(buckets['win'],weight)) if weight else None)
