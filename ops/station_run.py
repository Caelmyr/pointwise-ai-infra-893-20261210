"""End-to-end station run for the dual-temperature candidate review.

Run twice against the same database to prove retries and a restart never
re-deduct stock or duplicate receipts:

    PYTHONPATH=/workspace/src python3 -I /workspace/ops/station_run.py
    PYTHONPATH=/workspace/src python3 -I /workspace/ops/station_run.py

All evidence, release, packing and gift-box artefacts are written under
/workspace/ops/output.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, '/workspace/src')

from steeppanel.workbench import open_room

ROOT = Path('/workspace/ops/output')
DB = ROOT / 'station.db'
CANDIDATE_LOT = 'leaf-11'
OLD_LOT = 'leaf-10'
THRESHOLD = 3


def card(order, delta, number, water, session):
    base = 10
    a, b = base, base + delta
    first, second = (a, b) if order == 'AB' else (b, a)
    return dict(slip=f'{water}-{number:04d}', session=session, person=f'jury-{number:04d}',
                material=CANDIDATE_LOT, water=water, order=order, first=first,
                second=second, quality=1)


def flight_payload(venue):
    """Four hot + four cold rounds; each water has two AB and two BA cards."""
    if venue == 'alpha':
        session, cold = 'sip-A', [6, 6, -2, -2]
        alarm_lot = CANDIDATE_LOT
    elif venue == 'beta':
        session, cold = 'sip-B', [6, -2, 6, -2]
        alarm_lot = OLD_LOT
    else:
        raise ValueError('unknown venue')
    forms = []
    index = 0
    for order, delta in zip(('AB', 'AB', 'BA', 'BA'), [2, 2, 2, 2]):
        forms.append(card(order, delta, index, 'hot', session))
        index += 1
    for order, delta in zip(('AB', 'AB', 'BA', 'BA'), cold):
        forms.append(card(order, delta, index, 'cold', session))
        index += 1
    blanks = [
        dict(slip='cold-blank', session=session, material=alarm_lot, water='cold',
             observer='marshal', trace=5),
        dict(slip='cold-recheck', session=session, material=CANDIDATE_LOT, water='cold',
             observer='marshal', trace=1),
        dict(slip='hot-blank', session=session, material=CANDIDATE_LOT, water='hot',
             observer='marshal', trace=0),
    ]
    return dict(forms=forms, blanks=blanks)


def expect_error(work, route, payload, fragment):
    try:
        work(route, payload)
    except ValueError as exc:
        assert fragment in str(exc), (route, str(exc))
        return str(exc)
    raise AssertionError(f'{route} should have been refused: {fragment}')


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    report = {}
    with open_room(str(DB)) as work:
        # ---- 0. normal sample: candidate hot, two pouches, leaf-11 = 12 g ----
        from steeppanel.scenarios import demo
        try:
            before_leaf = work('/pantry/lot', dict(lot='leaf-11'))['taken']
        except ValueError:
            before_leaf = 0
        normal = demo(work)
        # the demo batch is idempotent: on a replay it is reused and charges nothing again
        normal_replay = demo(work)
        after_leaf = work('/pantry/lot', dict(lot='leaf-11'))['taken']
        first_run = before_leaf == 0
        report['normal_sample'] = dict(
            batch='small-order', grams=normal['packed']['grams'],
            leaf11_charge_on_first_run=after_leaf - before_leaf,
            leaf11_taken_now=after_leaf,
            replay_pouches=normal_replay['packed']['count'],
            replay_leaf11_taken=normal_replay['inventory']['taken'],
            audit_correct=normal['audit']['correct'], collection=normal['collection'],
            first_run=first_run)
        assert after_leaf - before_leaf == (12 if first_run else 0)
        assert normal_replay['inventory']['taken'] == normal['inventory']['taken']
        assert normal['audit']['correct']

        # ---- 1. register stock for the 12-set work order ----
        for lot, material, grams in [('leaf-11', 'newleaf', 270), ('house-5', 'oldleaf', 270),
                                     ('zest-2', 'peel', 270)]:
            work('/pantry/add', dict(lot=lot, material=material, grams=grams))
        from steeppanel.scenarios import formulas
        for recipe in formulas():
            work('/blend/register', recipe)

        # ---- 2. submit both flights, keeping raw records ----
        alpha_raw, beta_raw = flight_payload('alpha'), flight_payload('beta')
        alpha = work('/flight/submit',
                     dict(name='alpha-flight', trial='orchard', **alpha_raw))
        beta = work('/flight/submit',
                    dict(name='beta-flight', trial='orchard', **beta_raw))
        # identical record re-submitted: no new archive
        replayed = work('/flight/submit',
                        dict(name='alpha-flight', trial='orchard', **alpha_raw))
        conflict = expect_error(
            work, '/flight/submit',
            dict(name='alpha-flight', trial='orchard', **beta_raw),
            'different source evidence')
        overlap = work('/flight/overlap', dict(first='alpha-flight', last='beta-flight'))

        # raw evidence exports (original identifiers preserved)
        for flight in ('alpha-flight', 'beta-flight'):
            for kind in ('flight', 'blank'):
                export = work('/flight/csv', dict(name=flight, kind=kind))
                (ROOT / f'{flight}-{kind}.csv').write_text(export['csv'], encoding='utf-8')

        # ---- 3. surface board vs scoped evidence ----
        dossier_alpha = work('/flight/dossier', dict(name='alpha-flight'))['score']
        dossier_beta = work('/flight/dossier', dict(name='beta-flight'))['score']
        board_compare = work('/flight/compare',
                             dict(first='alpha-flight', second='beta-flight'))
        alpha_evidence = work('/flight/lot-evidence',
                              dict(name='alpha-flight', lot=CANDIDATE_LOT, threshold=THRESHOLD))
        beta_evidence = work('/flight/lot-evidence',
                             dict(name='beta-flight', lot=CANDIDATE_LOT, threshold=THRESHOLD))

        # ---- 4. dossier approval already exists from the normal sample; the scoped
        # release is what narrows the orchard recipe to the evidence it actually has.
        # Beta remains an evidence-only comparison flight (approval is immutable).
        existing_approval = work('/blend/approval', dict(name='orchard'))
        approval_conflict = expect_error(
            work, '/blend/approve', dict(name='orchard', flight='beta-flight'),
            'other evidence')
        release = work('/release/publish',
                       dict(blend='orchard', flight='alpha-flight', lot=CANDIDATE_LOT,
                            threshold=THRESHOLD))
        release_retry = work('/release/publish',
                             dict(blend='orchard', flight='alpha-flight', lot=CANDIDATE_LOT,
                                  threshold=THRESHOLD))
        assert release_retry['created'] is False

        # ---- 5. actual production for 12 originally dual-temperature sets ----
        hot_request = dict(name='candidate-hot-12', blend='orchard', water='hot', count=12,
                           allowed=['leaf-11', 'zest-2'])
        hot = work('/packing/pack', hot_request)
        hot_retry = work('/packing/pack', hot_request)
        assert hot_retry['reused'] is True
        cold_refusal = expect_error(
            work, '/packing/pack',
            dict(name='candidate-cold-12', blend='orchard', water='cold', count=12,
                 allowed=['leaf-11', 'zest-2']),
            'no supported evidence')
        # gift box cannot be assembled: no orchard cold batch exists and cold is unsupported
        box_refusal = expect_error(
            work, '/gift/assemble',
            dict(name='gift-12-refused', blend='orchard', hot_batch='candidate-hot-12',
                 cold_batch='candidate-cold-12', count=12),
            'unknown packing batch')
        # independent hot pouches are their own goods and can be collected
        collected = work('/packing/collect',
                         dict(name='candidate-hot-12', recipient='warehouse'))
        label = work('/packing/label', dict(name='candidate-hot-12'))
        audit = work('/packing/audit', dict(name='candidate-hot-12'))
        pickups = work('/packing/pickups', dict(recipient='warehouse'))

        # ---- 6. legacy approved recipe still producible (house prior signoff) ----
        work('/blend/prior', dict(name='house', reference='house-current'))
        legacy = work('/packing/pack',
                      dict(name='legacy-house-hot-4', blend='house', water='hot', count=4))
        work('/packing/collect', dict(name='legacy-house-hot-4', recipient='shop'))

        # ---- 7. reconciliation: boxes, standalone pouches and real grams ----
        account = work('/gift/reconcile', dict(blend='orchard'))
        stock = {lot: work('/pantry/lot', dict(lot=lot))
                 for lot in ('leaf-11', 'zest-2', 'house-5')}
        packing_list = work('/packing/list')
        releases = work('/release/list')
        gifts = work('/gift/list')

        report.update(dict(
            flights=dict(
                alpha_digest=alpha['digest'], beta_digest=beta['digest'],
                replay_created=replayed['created'], same_identity_conflict=conflict,
                overlap=[pair for pair in overlap['overlap']],
                board_identical=board_compare['same_overall'],
                board_water_change=[row['change'] for row in board_compare['water']],
                alpha_blanks=dossier_alpha['blanks'], beta_blanks=dossier_beta['blanks'],
                alpha_water=dossier_alpha['water'], beta_water=dossier_beta['water']),
            scoped_evidence=dict(alpha=alpha_evidence, beta=beta_evidence),
            approvals=dict(existing=existing_approval, beta_approval_refused=approval_conflict),
            release=release,
            production=dict(
                hot_batch=hot, hot_retry_reused=hot_retry['reused'],
                cold_refusal=cold_refusal, gift_refusal=box_refusal,
                collection=collected['collection'], label_digest=label['digest'],
                audit=audit, warehouse_pickups=pickups,
                legacy_batch=legacy),
            reconciliation=dict(account=account, gift_orders=gifts, releases=releases,
                                pantry=stock, packing_batches=[row['batch'] for row in packing_list])))

    # ---- 8. restart read-back: same factory orders, no extra deduction ----
    with open_room(str(DB)) as reopened:
        reread_hot = reopened('/packing/read', dict(name='candidate-hot-12'))
        retry_after_restart = reopened('/packing/pack', hot_request)
        leaf_after = reopened('/pantry/lot', dict(lot='leaf-11'))
        audit_after = reopened('/packing/audit', dict(name='candidate-hot-12'))
        cold_after = expect_error(
            reopened, '/packing/pack',
            dict(name='candidate-cold-12', blend='orchard', water='cold', count=12,
                 allowed=['leaf-11', 'zest-2']),
            'no supported evidence')
        release_after = reopened('/release/read', dict(blend='orchard'))
        gifts_after = reopened('/gift/list')
        account_after = reopened('/gift/reconcile', dict(blend='orchard'))
        statement = reopened('/pantry/statement', dict(lot='leaf-11'))
        report['restart_readback'] = dict(
            batch=reread_hot['batch'], purpose=reread_hot['water'],
            retry_reused=retry_after_restart['reused'],
            leaf11=leaf_after, audit_correct=audit_after['correct'],
            cold_still_refused=cold_after, release_scope=release_after['scope'],
            gift_orders=gifts_after, reconcile=account_after,
            ledger_picks=statement['picks'])

    (ROOT / 'station_report.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(
        board_identical=report['flights']['board_identical'],
        alpha_scope=report['scoped_evidence']['alpha']['scope'],
        beta_scope=report['scoped_evidence']['beta']['scope'],
        hot_grams=report['production']['hot_batch']['grams'],
        gift_boxes=report['reconciliation']['account']['gift_boxes'],
        standalone=report['reconciliation']['account']['standalone'],
        leaf11_after_restart=report['restart_readback']['leaf11']),
        ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
