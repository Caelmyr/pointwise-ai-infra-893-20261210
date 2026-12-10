"""Persisted release gate and same-recipe gift-box commitments.

A release binds a blend to one immutable flight for a specific candidate lot
and records the water temperatures that actually carry usable evidence. The
filling line consults the gate so a water without support cannot receive a
candidate recipe. Gift boxes are booked against already weighed pouch batches
and never move pantry stock themselves; the box rule is that both pouches must
be the same blend (same version, two temperatures).
"""

import json
from collections import Counter

from ..cups import integer, key
from .evidence import lot_evidence


class ReleaseBoard:
    def __init__(self, db, catalog, book):
        self.db, self.catalog, self.book = db, catalog, book
        db.executescript('''
            CREATE TABLE IF NOT EXISTS releases (blend TEXT PRIMARY KEY, flight TEXT NOT NULL,
                lot TEXT NOT NULL, record TEXT NOT NULL);
        ''')

    def publish(self, blend, flight, lot, threshold=3):
        blend, flight, lot = key(blend, 'blend'), key(flight, 'flight'), key(lot, 'raw lot')
        self.catalog.blend(blend)
        meta = self.book.meta(flight)
        if meta['trial'] != blend:
            raise ValueError('flight evaluates a different blend')
        evidence = lot_evidence(self.book, flight, lot, threshold)
        record = dict(blend=blend, flight=flight, lot=lot, threshold=threshold,
                      scope=evidence['scope'], unsupported=evidence['unsupported'],
                      digest=meta['digest'])
        with self.db:
            write = self.db.execute('INSERT OR IGNORE INTO releases VALUES(?,?,?,?)',
                                    (blend, flight, lot, json.dumps(record)))
            saved = self.read(blend)
            if saved != record:
                raise ValueError('release already binds other flight evidence')
        return record | dict(created=bool(write.rowcount))

    def read(self, blend):
        row = self.db.execute('SELECT record FROM releases WHERE blend=?',
                              (key(blend, 'blend'),)).fetchone()
        if row is None:
            raise ValueError('no scoped release for blend')
        return json.loads(row[0])

    def listing(self):
        return [json.loads(record) for (record,) in self.db.execute(
            'SELECT record FROM releases ORDER BY blend')]

    def require_water(self, blend, water):
        """Gate used by the filling line.

        Blends that only carry the legacy dossier approval keep working
        unchanged; once a scoped release exists, the requested water must be
        inside its supported scope.
        """
        row = self.db.execute('SELECT record FROM releases WHERE blend=?', (blend,)).fetchone()
        if row is None:
            return None
        record = json.loads(row[0])
        if water not in record['scope']:
            raise ValueError('water {} has no supported evidence in release for {}'.format(water, blend))
        return record


class GiftDesk:
    def __init__(self, db, line, board):
        self.db, self.line, self.board = db, line, board
        db.executescript('''
            CREATE TABLE IF NOT EXISTS gift_boxes (name TEXT PRIMARY KEY, blend TEXT NOT NULL,
                hot_batch TEXT NOT NULL, cold_batch TEXT NOT NULL, count INTEGER NOT NULL,
                served TEXT);
        ''')

    def assemble(self, name, blend, hot_batch, cold_batch, count):
        name = key(name, 'gift box order')
        blend = key(blend, 'blend')
        hot_batch, cold_batch = key(hot_batch, 'hot batch'), key(cold_batch, 'cold batch')
        count = integer(count, 'gift box count', 1, 20000)
        with self.db:
            existing = self.db.execute('SELECT name FROM gift_boxes WHERE name=?', (name,)).fetchone()
            if existing:
                return self.read(name) | dict(reused=True)
            hot, cold = self.line.read(hot_batch), self.line.read(cold_batch)
            if hot['blend'] != blend or cold['blend'] != blend:
                raise ValueError('same-version gift box requires both pouches from one blend')
            if hot['water'] != 'hot' or cold['water'] != 'cold':
                raise ValueError('gift box needs one hot and one cold pouch batch')
            self.board.require_water(blend, 'hot')
            self.board.require_water(blend, 'cold')
            committed = self.db.execute(
                'SELECT COALESCE(SUM(count),0) FROM gift_boxes WHERE hot_batch=? OR cold_batch=?',
                (hot_batch, cold_batch)).fetchone()[0]
            if committed + count > min(hot['count'], cold['count']):
                raise ValueError('not enough weighed pouches for the gift box order')
            self.db.execute('INSERT INTO gift_boxes VALUES(?,?,?,?,?,NULL)',
                            (name, blend, hot_batch, cold_batch, count))
        return self.read(name) | dict(reused=False)

    def deliver(self, name, recipient):
        name, recipient = key(name, 'gift box order'), key(recipient, 'recipient')
        with self.db:
            self.db.execute('UPDATE gift_boxes SET served=COALESCE(served,?) WHERE name=?',
                            (recipient, name))
            order = self.read(name)
            if order['collection'] != recipient:
                raise ValueError('gift box order has been delivered elsewhere')
        return order

    def read(self, name):
        row = self.db.execute(
            'SELECT blend,hot_batch,cold_batch,count,served FROM gift_boxes WHERE name=?',
            (key(name, 'gift box order'),)).fetchone()
        if row is None:
            raise ValueError('unknown gift box order')
        return dict(order=name, blend=row[0], hot_batch=row[1], cold_batch=row[2],
                    count=row[3], collection=row[4])

    def list(self):
        return [self.read(name) for (name,) in
                self.db.execute('SELECT name FROM gift_boxes ORDER BY rowid')]

    def reconcile(self, blend=None):
        """Account boxes, single-temperature pouches and actual grams together."""
        if blend is not None:
            key(blend, 'blend')
        orders = [self.read(name) for (name,) in
                  self.db.execute('SELECT name FROM gift_boxes ORDER BY rowid')]
        if blend is not None:
            orders = [order for order in orders if order['blend'] == blend]
        box_pouches = Counter()
        box_count = 0
        in_boxes = Counter()
        for order in orders:
            box_count += order['count']
            box_pouches[(order['blend'], 'hot')] += order['count']
            box_pouches[(order['blend'], 'cold')] += order['count']
            in_boxes[order['hot_batch']] += order['count']
            in_boxes[order['cold_batch']] += order['count']
        single = {}
        material_grams = Counter()
        for packed in self.line.listing(500):
            if blend is not None and packed['blend'] != blend:
                continue
            alone = packed['count'] - in_boxes.get(packed['batch'], 0)
            if alone < 0:
                raise ValueError('gift boxes exceed weighed pouches for ' + packed['batch'])
            key_pair = (packed['blend'], packed['water'])
            single[key_pair] = single.get(key_pair, 0) + alone
            for row in packed['allocations']:
                material_grams[row['ingredient']] += row['grams']
        single_rows = [dict(blend=item[0], water=item[1], standalone_pouches=count)
                       for item, count in sorted(single.items()) if count]
        return dict(blend=blend, gift_boxes=box_count,
                    pouches_in_gift_boxes=dict(hot=sum(c for (_, water), c in box_pouches.items()
                                                       if water == 'hot'),
                                               cold=sum(c for (_, water), c in box_pouches.items()
                                                        if water == 'cold')),
                    standalone=single_rows, actual_material_grams=dict(sorted(material_grams.items())),
                    orders=[order['order'] for order in orders])
