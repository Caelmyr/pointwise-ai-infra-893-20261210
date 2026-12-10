"""Run tasting room operations without a browser."""

import argparse
from pathlib import Path
import json
import sys

from .gateway import listen
from .scenarios import check, demo, times
from .workbench import open_room


def run():
    parser = argparse.ArgumentParser(description='Blind tasting and pouch production')
    parser.add_argument('--store',default='tasting.db')
    action = parser.add_subparsers(dest='action',required=True)
    action.add_parser('demo')
    call = action.add_parser('request')
    call.add_argument('route')
    call.add_argument('data',nargs='?',default='{}')
    bench = action.add_parser('bench')
    bench.add_argument('--count',default=1024,type=int)
    bench.add_argument('--seed',default=43,type=int)
    bench.add_argument('--repeat',default=7,type=int)
    replay = action.add_parser('fault-replay',aliases=['fuzz'])
    replay.add_argument('--count',default=127,type=int)
    replay.add_argument('--seed',default=43,type=int)
    replay.add_argument('--trials',default=15,type=int)
    server = action.add_parser('serve')
    server.add_argument('--host',default='127.0.0.1')
    server.add_argument('--port',default=8080,type=int)
    files = action.add_parser('tasting-sheets')
    files.add_argument('name')
    files.add_argument('trial')
    files.add_argument('cards',type=Path)
    files.add_argument('blanks',type=Path)
    args = parser.parse_args()
    try:
        if args.action=='serve':
            listen(args.store,args.host,args.port)
            return 0
        if args.action=='bench':
            result = times(args.count,args.repeat,args.seed)
        elif args.action in ('fuzz','fault-replay'):
            result = check(args.count,args.trials,args.seed)
        else:
            with open_room(args.store) as service:
                if args.action=='demo':
                    result = demo(service)
                elif args.action=='request':
                    payload = sys.stdin.read(4194305) if args.data=='-' else args.data
                    result = service(args.route,json.loads(payload))
                else:
                    with args.cards.open(encoding='utf-8') as forms, args.blanks.open(encoding='utf-8') as samples:
                        result = service('/flight/import',dict(name=args.name,trial=args.trial,
                                         cards=forms.read(2097153),checks=samples.read(2097153)))
    except (ValueError,LookupError,OSError) as exc:
        print(str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False))
    return int(args.action in ('fuzz','fault-replay') and result['passed']!=result['trials'])


if __name__=='__main__':
    raise SystemExit(run())
