"""Scope tasting evidence to the candidate lot, session and intended water.

The dossier scoreboard only reports marginal means and a water-level count of
over-limit palate controls. Two flights can share an identical board while the
underlying evidence has very different value: presentation order may be
confounded with the cup position, and a palate alarm registered against an old
raw-material lot says nothing about the candidate lot. These helpers keep the
raw cards and controls visible and attach the reasons a combination can or
cannot support a release.
"""

from collections import Counter, defaultdict
from fractions import Fraction

from ..balancing.totals import Support, rational
from ..cups import integer, key, temperature


def _lot_forms(forms, lot):
    return [row for row in forms if row.material == lot]


def _lot_blanks(blanks, lot, water):
    return [row for row in blanks if row.material == lot and row.water == water]


def water_verdict(forms, blanks, water, lot, threshold=3):
    """Judge one session/water/lot combination using only its own evidence."""
    temperature(water)
    lot = key(lot, 'raw lot')
    threshold = integer(threshold, 'blank threshold', 0, 20)
    relevant = [row for row in _lot_forms(forms, lot)
                if row.water == water]
    controls = _lot_blanks(blanks, lot, water)
    active = [row for row in relevant if row.quality]
    by_order = defaultdict(Support)
    order_deltas = Counter()
    for row in active:
        by_order[row.order] = by_order[row.order].observe(row)
        order_deltas[row.order] += 1
    support = Support()
    for row in relevant:
        support = support.observe(row)
    measure = support.measure()
    means = {order: stats.measure()['average'] for order, stats in by_order.items()}
    alarms = [row.json() for row in controls if row.trace > threshold]
    clean = [row.json() for row in controls if row.trace <= threshold]
    foreign_controls = sorted({row.material for row in blanks
                               if row.water == water and row.material != lot})

    reasons = []
    if not active:
        reasons.append('no usable tasting card for the candidate lot')
    elif set(order_deltas) == {'AB', 'BA'}:
        first, second = means.get('AB'), means.get('BA')
        if first is not None and second is not None and Fraction(*first) != Fraction(*second):
            reasons.append('order means differ (AB {} vs BA {}): cup position is confounded '
                           'with presentation order'.format(first, second))
    else:
        only = next(iter(order_deltas))
        reasons.append('every usable card was presented in one order ({}); position bias '
                       'cannot be separated from blend preference'.format(only))
    if measure['average'] is None:
        reasons.append('no weighted score for this water')
    elif Fraction(*measure['average']) <= 0:
        reasons.append('weighted candidate margin {} is not positive'.format(measure['average']))
    if alarms:
        reasons.append('{} over-limit palate control(s) on the candidate lot for this water '
                       '(threshold {})'.format(len(alarms), threshold))

    return dict(water=water, lot=lot, threshold=threshold, supported=not reasons, reasons=reasons,
                forms=len(relevant), usable=measure['usable'], weight=measure['weight'],
                average=measure['average'], spread=measure['spread'], range=measure['range'],
                order_forms=dict(sorted(order_deltas.items())), order_means=means,
                controls=dict(total=len(controls), clean=clean, above_limit=alarms,
                              foreign_lots=foreign_controls))


def lot_evidence(book, name, lot, threshold=3):
    """Per-session, per-water verdicts plus the flight-wide release scope."""
    meta, forms, blanks = book.evidence(name)
    lot = key(lot, 'raw lot')
    sessions = sorted({row.session for row in _lot_forms(forms, lot)})
    panels = []
    for session in sessions:
        session_forms = [row for row in forms if row.session == session]
        session_blanks = [row for row in blanks if row.session == session]
        panels.append(dict(session=session, waters=[
            water_verdict(session_forms, session_blanks, water, lot, threshold)
            for water in ('hot', 'cold')]))
    if not sessions:
        panels = [dict(session=None, waters=[
            dict(water=water, lot=lot, threshold=threshold, supported=False,
                 reasons=['no tasting card for the candidate lot {} in this flight'.format(lot)],
                 forms=0, usable=0, weight=0, average=None, spread=None, range=[None, None],
                 order_forms={}, order_means={},
                 controls=dict(total=0, clean=[], above_limit=[], foreign_lots=[]))
            for water in ('hot', 'cold')])]
    scope = []
    unsupported = []
    for water in ('hot', 'cold'):
        verdicts = [verdict for panel in panels for verdict in panel['waters']
                    if verdict['water'] == water]
        blockers = [dict(session=panel['session'],
                         reasons=next(item for item in panel['waters']
                                      if item['water'] == water)['reasons'])
                    for panel in panels
                    if not next(item for item in panel['waters']
                                if item['water'] == water)['supported']]
        if blockers:
            unsupported.append(dict(water=water, blockers=blockers))
        else:
            scope.append(water)
    return meta | dict(flight=name, lot=lot, sessions=panels, scope=scope,
                       unsupported=unsupported,
                       foreign_control_lots=sorted({row.material for row in blanks
                                                    if row.material != lot}))
