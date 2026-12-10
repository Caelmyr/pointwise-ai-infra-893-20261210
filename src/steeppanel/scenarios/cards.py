"""Deterministic small tasting flights and an end-to-end packing demonstration."""

from random import Random

from ..cups import Form, integer


def formulas():
    return [dict(name='orchard',formulas=dict(hot=dict(newleaf=6,peel=2),cold=dict(newleaf=8,peel=1))),
            dict(name='house',formulas=dict(hot=dict(oldleaf=6,peel=2),cold=dict(oldleaf=8,peel=1)))]


def card(order,delta,number,water,session='sip-1',material='leaf-11',base=10):
    a,b = base,base+delta
    first,second = (a,b) if order=='AB' else (b,a)
    return dict(slip=f'{water}-{number:04d}',session=session,person=f'jury-{number:04d}',material=material,
                water=water,order=order,first=first,second=second,quality=1)


def example(mode='normal'):
    if mode not in ('normal','sequence','foreign'):
        raise ValueError('unknown sample flight')
    seq = ('AB','AB','BA','BA')
    groups = {'normal':[2,2,2,2],'sequence':[6,6,-2,-2],'foreign':[6,-2,6,-2]}
    forms = [card(order,delta,index,water) for water,values in [('hot',[2]*4),('cold',groups[mode])]
             for index,(order,delta) in enumerate(zip(seq,values))]
    blanks = [dict(slip=f'{water}-blank',session='sip-1',material='leaf-11',water=water,observer='marshal',trace=0)
              for water in ('cold','hot')]
    if mode!='normal':
        blanks[0]['trace'] = 5
        blanks.append(dict(slip='cold-recheck',session='sip-1',material='leaf-11',water='cold',
                           observer='marshal',trace=1))
    if mode=='foreign':
        blanks[0]['material'] = 'leaf-10'
    return dict(forms=forms,blanks=blanks)


def load(work):
    for recipe in formulas():
        work('/blend/register',recipe)
    work('/blend/prior',dict(name='house',reference='house-current'))
    for lot,material in [('leaf-11','newleaf'),('house-5','oldleaf'),('zest-2','peel')]:
        work('/pantry/add',dict(lot=lot,material=material,grams=270))


def demo(work):
    load(work)
    work('/flight/submit',dict(name='sellable',trial='orchard',**example()))
    evidence = work('/flight/dossier',dict(name='sellable'))
    approval = work('/blend/approve',dict(name='orchard',flight='sellable'))
    result = work('/packing/pack',dict(name='small-order',blend='orchard',water='hot',count=2))
    loaded = work('/packing/collect',dict(name='small-order',recipient='shop'))
    return dict(evidence=evidence['score'],approval=approval,packed=result,
                collection=loaded['collection'],inventory=work('/pantry/lot',dict(lot='leaf-11')),
                audit=work('/packing/audit',dict(name='small-order')))


def sample(count,seed):
    count = integer(count,'tasting count',1,20000)
    random = Random(seed)
    records = []
    for index in range(count):
        water = random.choice(['hot','cold'])
        order = random.choice(['AB','BA'])
        entry = card(order,random.randint(-5,5),index,water,session=f'sip-{random.randrange(4)}')
        entry['quality'] = random.randrange(9)
        records.append(Form.read(entry))
    return records
