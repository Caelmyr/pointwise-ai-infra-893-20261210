"""Operations for an offline tasting room and its packing line."""

from contextlib import contextmanager
import sqlite3

from .balancing import by_participant, compare, median_dispersion, difference_table, extremes, histogram, quantiles, split_tables
from .blends import Catalog, check_scale, composition, quote_set, strength_envelope, substitution, yield_sheet
from .cups import next_assignment, roster, verify_slips
from .flights import Book, Notes, dossier, form_lookup, raw_totals, render_forms, repeated_cards, take_sample
from .packing import Line, batch_audit, blend_turnover, daily, label, overlap_ingredients, pickup_summary, recent_picks, reconcile_label
from .pantry import Pantry, by_lot_usage, feasible, inventory_delta, reorder_list, reservations, usage_by_ingredient
from .release import GiftDesk, ReleaseBoard, lot_evidence
from .scenarios import reference, score_span, weight_mask


class Room:
    def __init__(self,connection):
        self.db = connection
        self.book = book = Book(connection)
        self.catalog = blends = Catalog(connection,book)
        self.pantry = pantry = Pantry(connection)
        self.line = line = Line(connection,pantry,blends)
        self.board = board = ReleaseBoard(connection,blends,book)
        self.gifts = gifts = GiftDesk(connection,line,board)
        line.gate = board
        notes = Notes(book)
        self.routes = {
            '/blend/water-doses':lambda name: strength_envelope(blends.blend(name)),
            '/pantry/low-lots':lambda cutoff: by_lot_usage(pantry,cutoff),
            '/packing/pickup':lambda name: pickup_summary(line,name),
            '/packing/turnover':lambda name,limit=250: blend_turnover(line,name,limit),
            '/flight/roster':lambda name: roster(book.evidence(name)[1]),
            '/flight/prepare':next_assignment,
            '/flight/forms-check':lambda name: verify_slips(*book.evidence(name)[1:]),
            '/flight/form':lambda **v: form_lookup(book,**v),
            '/flight/lots':lambda name: raw_totals(book,name),
            '/flight/note':notes.write,
            '/flight/notes':notes.after,
            '/flight/contributors':notes.author_summary,
            '/flight/histogram':lambda name,water=None: histogram(book.evidence(name)[1],water),
            '/flight/percentiles':lambda name,percentages,water=None: quantiles(book.evidence(name)[1],percentages,water),
            '/flight/dispersion':lambda name,water=None: median_dispersion(book.evidence(name)[1],water),
            '/flight/two-cups':lambda name: difference_table(book.evidence(name)[1]),
            '/blend/trays':lambda name,water,count,tray: yield_sheet(blends.blend(name),water,count,tray),
            '/blend/composition':lambda name,water: composition(blends.blend(name),water),
            '/blend/quote-set':lambda first,last,sets: quote_set(blends.blend(first),blends.blend(last),sets),
            '/blend/scale':lambda name,water,observed,tolerance=0: check_scale(blends.blend(name),water,observed,tolerance),
            '/pantry/reservations':lambda batches: reservations(pantry,batches),
            '/pantry/reorder':lambda floors: reorder_list(pantry,floors),
            '/pantry/usage':lambda ingredient: usage_by_ingredient(pantry,ingredient),
            '/packing/check-label':lambda **v: reconcile_label(line,**v),
            '/packing/pickups':lambda **v: recent_picks(line,**v),
            '/packing/overlap':lambda **v: overlap_ingredients(line,**v),
            '/diagnostics/masking':weight_mask,
            '/diagnostics/windows':score_span,
            '/flight/submit':book.store,
            '/flight/import':book.from_csv,
            '/flight/list':book.listing,
            '/flight/dossier':lambda **v: dossier(book,**v),
            '/flight/csv': lambda **v: render_forms(book,**v),
            '/flight/overlap':lambda **v: repeated_cards(book,**v),
            '/flight/session':lambda **v: take_sample(book,**v),
            '/flight/split':lambda name,group: split_tables(book.evidence(name)[1],group),
            '/flight/people':lambda name,water=None: by_participant(book.evidence(name)[1],water),
            '/flight/extremes':lambda name,count=5: extremes(book.evidence(name)[1],count),
            '/flight/compare':lambda first,second: compare(dossier(book,first)['score'],dossier(book,second)['score']),
            '/blend/register':lambda **v: blends.register(v),
            '/blend/list':blends.list,
            '/blend/prior':blends.prior,
            '/blend/read':lambda name: blends.blend(name).json(),
            '/blend/card':lambda name,water: blends.blend(name).card(water),
            '/blend/approval':blends.approval,
            '/blend/approve':lambda name,flight: blends.authorize(name,flight,dossier(book,flight)['score']),
            '/blend/substitute':lambda first,last,water,count: substitution(blends.blend(first),blends.blend(last),water,count),
            '/pantry/add':pantry.replenish,
            '/pantry/stock':pantry.inventory,
            '/pantry/lot':pantry.single,
            '/pantry/total':pantry.totals,
            '/pantry/statement':pantry.statement,
            '/pantry/discrepancy':lambda **v: inventory_delta(pantry,**v),
            '/pantry/capacity':lambda blend,water,maximum=20000: feasible(pantry,blends.blend(blend),water,maximum),
            '/packing/preview':line.plan,
            '/packing/pack':line.pack,
            '/packing/read':line.read,
            '/packing/collect':line.collect,
            '/packing/list':line.listing,
            '/packing/label':lambda name: label(line,name),
            '/packing/audit':lambda name: batch_audit(line,name),
            '/packing/day':lambda limit=50: daily(line,limit),
            '/flight/lot-evidence':lambda **v: lot_evidence(book,**v),
            '/release/publish':board.publish,
            '/release/read':board.read,
            '/release/list':board.listing,
            '/gift/assemble':gifts.assemble,
            '/gift/deliver':gifts.deliver,
            '/gift/read':gifts.read,
            '/gift/list':gifts.list,
            '/gift/reconcile':gifts.reconcile,
            '/diagnostics/reference':reference,
        }

    def __call__(self,route,values=None):
        if route=='/healthz':
            return dict(ready=True)
        if route=='/routes':
            return dict(routes=sorted(self.routes))
        if route not in self.routes:
            raise LookupError('unknown tasting room operation')
        data = values if values is not None else {}
        if not isinstance(data,dict):
            raise ValueError('operation expects a JSON object')
        try:
            return self.routes[route](**data)
        except (TypeError,KeyError,AttributeError) as exc:
            raise ValueError(f'wrong form parameters: {exc}') from exc


@contextmanager
def open_room(path):
    database = sqlite3.connect(path,timeout=10)
    try:
        database.execute('PRAGMA foreign_keys=ON')
        database.execute('PRAGMA journal_mode=WAL')
        yield Room(database)
    finally:
        database.close()
