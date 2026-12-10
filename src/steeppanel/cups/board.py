"""Crew-facing checks for anonymous tasting card administration."""

from collections import Counter
from hashlib import sha256
from itertools import chain

from .records import integer, key


def roster(forms):
    people = {}
    for card in forms:
        entry = people.setdefault(card.person,dict(sessions=set(),materials=set(),cards=0,active=0,orders=Counter()))
        entry['sessions'].add(card.session)
        entry['materials'].add(card.material)
        entry['cards'] += 1
        entry['active'] += bool(card.quality)
        entry['orders'][card.order] += 1
    return [dict(person=person,cards=entry['cards'],active=entry['active'],sessions=sorted(entry['sessions']),
                 materials=sorted(entry['materials']),presented=dict(sorted(entry['orders'].items())))
            for person,entry in sorted(people.items())]


def next_assignment(participants,temperatures,counter,secret):
    secret = key(secret,'prep table label')
    counter = integer(counter,'presentation rotation',0,1000000)
    if not isinstance(participants,list) or len(participants)>1000:
        raise ValueError('use a list of at most 1000 anonymous participants')
    if not isinstance(temperatures,list) or not temperatures or set(temperatures)-{'hot','cold'}:
        raise ValueError('schedule requires valid temperatures')
    if len(set(temperatures))!=len(temperatures):
        raise ValueError('do not repeat a temperature')
    enlisted = {key(person,'person') for person in participants}
    by_hash = sorted(enlisted,key=lambda person:sha256(f'{secret}:{person}'.encode()).digest())
    cards = []
    for index,person in enumerate(by_hash):
        for pos,water in enumerate(temperatures):
            order = ('AB','BA')[(index+pos+counter)%2]
            card_id = sha256(f'{secret}:{person}:{water}'.encode()).hexdigest()[:12]
            cards.append(dict(card=card_id,person=person,water=water,order=order))
    by_water = {water:dict(Counter(card['order'] for card in cards if card['water']==water)) for water in temperatures}
    return dict(table=secret,cards=cards,water=by_water)


def verify_slips(forms,blanks):
    repeated = {}
    for record in chain(forms,blanks):
        previous = repeated.setdefault(record.slip,[])
        previous.append(type(record).__name__)
    tags = [dict(slip=slip,assigned=roles) for slip,roles in sorted(repeated.items()) if len(roles)>1]
    return dict(unique=len(repeated),shared=tags,usable_ids=not tags)
