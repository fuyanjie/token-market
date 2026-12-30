# 六席市场的账单抽检、退款与停牌
"""Public six-seat stress test. Only invoice floors change. No invented service outputs."""
import argparse
import hashlib
import json
import random
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real
import market


def invoice(ticket, inputs, visible, limit, audit):
    key, step = ticket
    base = int(market.bill(key, step, inputs, visible) * real.SCALE)
    _, _, floor = market.contract(key, limit, True)
    billed = max(visible, floor)
    charge = int(market.bill(key, step, inputs, billed) * real.SCALE)
    hold = int(market.bill(key, step, inputs, limit) * real.SCALE)
    if not 0 <= base <= charge <= hold:
        raise ValueError('invalid invoice')
    return dict(charge=charge, refund=charge-base if audit else 0,
                breach=charge>base, detected=bool(audit and charge>base))


def settle(d, i, result, venue, rate, event):
    # Only the closing receipt can carry a surcharge. Earlier payments are fixed
    # before the buyer sees them. No successor may use an unobserved balance.
    if not result['receipts']:
        return dict(charge=0, refund=0, breach=False, detected=False)
    r = result['receipts'][-1]
    role = real.roles[r['role']]
    key = (r['shop'], 'M'+r['role'][-1])
    item = invoice((key, venue.z[key]), int(d['inputs'][i,role]), r['visible'],
                   real.spec['cap'][role], random.Random(event).random() < rate)
    if Decimal(r['hold'])*real.SCALE < item['charge']:
        raise ValueError('hold exceeded')
    item['charge'] += result['paid'] - int(Decimal(r['paid'])*real.SCALE)
    if item['detected']:
        venue.mark(key, 'freeze')
        venue.enabled.remove(key)
    return item


def play(api, d, indices, budget, seed, rate, stream):
    totals = [dict(n=0, correct=0, compliant_correct=0, paid=0, refunds=0,
                   breaches=0, detected=0, rejections=0, submissions=0) for _ in range(6)]
    if len(indices) % 40:
        raise ValueError('whole wallets required')
    for pos in range(len(indices)):
        t = pos%40+1
        if t == 1:
            venue = market.Market(rotation=(pos//40+seed)%24)
            venue.enabled = set(venue.z)
            cash = [budget*real.SCALE]*6
        venue.begin(t)
        seats = list(range(6))
        random.Random(f'{seed}-{pos}').shuffle(seats)
        for s in seats:
            i = indices[(pos+40*s)%len(indices)]
            policy = api if s == 0 else {'choose': lambda _: ('D8','D9','D8','D5','D8')[s-1]}
            r = real.order(d, i, policy, cash[s], venue, t)
            bill = settle(d, i, r, venue, rate, f'{seed}/{pos}/{s}')
            net = bill['charge'] - bill['refund']
            cash[s] -= net
            if not 0 <= cash[s] <= budget*real.SCALE:
                raise ValueError('invalid balance')
            row = dict(n=1, correct=r['correct'], compliant_correct=r['correct']*int(not bill['breach']),
                       paid=net, refunds=bill['refund'], breaches=int(bill['breach']),
                       detected=int(bill['detected']), rejections=r['rejected'], submissions=r['done'])
            for k, value in row.items():
                totals[s][k] += value
            stream.write(json.dumps(dict(position=pos, seat=s, cash=cash[s], order=r,
                                         settlement=bill, metrics=row))+'\n')
    for row in totals:
        row['score40'] = 40*row['compliant_correct']/row['n']
        row['mean_paid'] = row['paid']/real.SCALE/row['n']
    return totals


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--buyer', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--panel', choices=['dev','tn','ts','to','transfer'], default='dev')
    parser.add_argument('--seed', type=int, default=77135)
    parser.add_argument('--budget', type=int, default=15200)
    parser.add_argument('--audit', type=float, default=.5)
    a = parser.parse_args()
    if a.budget < 0 or not 0 <= a.audit <= 1:
        parser.error('invalid budget or audit probability')
    data = real.data()
    idx = [i for i,p in enumerate(data['p']) if (p>=3 if a.panel=='transfer' else real.parts[p]==a.panel)]
    random.Random(a.seed).shuffle(idx)
    a.out.mkdir(parents=True, exist_ok=False)
    with (a.out/'ledger.jsonl').open('x') as file:
        totals = play(real.load(a.buyer,data), data, idx, a.budget, a.seed, a.audit, file)
    report = dict(track='public-closing-invoice', scale=real.SCALE, panel=a.panel, seed=a.seed,
                  budget=a.budget, audit=a.audit, buyer=hashlib.sha256(a.buyer.read_bytes()).hexdigest(),
                  seats=totals)
    (a.out/'score.json').write_text(json.dumps(report, indent=2))
    print(report)
