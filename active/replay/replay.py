"""Run the paper policy offline on a single day. No order or network API is used."""
import csv
import hashlib
import math
from pathlib import Path
import random
from statistics import median, mean
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / 'championship' / 'data'
sys.path.insert(0, str(HERE.parent))
import auction as bot

def read(name):
    with (DATA / (name + '.csv')).open() as f:
        return list(csv.DictReader(f))

hist = {int(row['id']):row for row in read('snapshot')}
desk = {i:float(r['per_match']) * float(r['plays']) * 5 for i,r in hist.items()}
raw = [row for row in read('day-02') if row['kind'] == 'bar']
start = min(int(x['time']) for x in raw)
bars = [{} for _ in range(44)]
assert raw
for x in raw:
    j = (int(x['time']) - start) // 900
    bars[j][int(x['player_id'])] = tuple(int(x[k]) for k in ('open','high','low','close'))
books = {}
for j in range(1,44):
    players = []
    for i,r in hist.items():
        cl = bars[j-1].get(i, (0,0,0,0))[3]
        players.append(dict(id=i, cap=math.floor(10000/desk[i]), fair=desk[i],
                 points=0, matches_left=5, team=r['team'], name=r['name'],
                 band=[math.ceil(.7*desk[i]), math.floor(1.3*desk[i])],
                 bid=cl-1, ask=cl+1, bids=[{'size':1,'price':cl-1}] if cl else [],
                 asks=[{'size':1,'price':cl+1}] if cl else []))
    books[j] = dict(clock=dict(now=start+900*j),next_halt=start+39300,
                    phase='open',players=players,out_tomorrow=[])
bot.get,bot.values,bot.floor,bot.ceil,bot.append = dict.get,dict.values,math.floor,math.ceil,list.append
bot.log = lambda *a: None

def trial(seed,rate,cost,adverse,trace=False):
    rng = random.Random(seed)
    state,positions,mark,orders = {},{},{},{}
    pending_fills = []
    cash = lots = pnl = peak = drawdown = 0
    ledger = []
    def place(i,side,price,qty):
        assert qty == 1 and i not in orders
        assert (side=='buy') == (str(i) not in positions)
        lo,hi = book['players'][i-1]['band']
        assert lo <= price <= hi and int(price) == price
        orders[i] = dict(player=i,side=side,price=price,qty=qty)
    bot.paper_buy = lambda i,p,q: place(i,'buy',p,q)
    bot.paper_sell = lambda i,p,q: place(i,'sell',p,q)
    bot.paper_cancel_all = lambda i: orders.pop(i,None)
    for j in range(1+seed%16,44):
        book = books[j]
        for retry in range(2):
            pending = {i for i in orders}
            me = dict(lots=lots,days=int(lots>0),counterparties=0,pnl=pnl,
                      free=50000+cash-sum(o['price'] for o in orders.values() if o['side']=='buy'),
                      orders=list(orders.values()),positions=positions)
            bot.on_event({'since':pending_fills},me,book,state)
            pending_fills = []
            if not pending.difference(orders):
                break
            # Approximate one 30-second delay to requote a canceled order.
            book = dict(book,clock={'now':book['clock']['now']+30})
        assert sum(o['side']=='buy' for o in orders.values())+len(positions) <= 4
        for i,o in list(orders.items()):
            if i not in bars[j]: continue
            op,hi,lo,cl = bars[j][i]
            player = book['players'][i-1]
            px = o['price']
            buy = o['side']=='buy'
            crossing = px >= player['ask'] if buy else px <= player['bid']
            if crossing:
                hit = op <= px if buy else op >= px
            else:
                hit = lo < px if buy else hi > px
            sign = 1 if buy else -1
            prob = rate/2 if adverse and (cl-px)*sign >= 0 else rate
            if not hit or rng.random() >= prob: continue
            if buy:
                positions[str(i)] = 1
            else:
                del positions[str(i)]
            cash -= px*sign+cost
            lots += 1
            pending_fills.append(dict(o,type='fill'))
            del orders[i]
            if trace: ledger.append((j,i,sign,px,cost,crossing,op,hi,lo,cl))
        mark.update({str(i):a[3] for i,a in bars[j].items()})
        pnl = cash+sum(mark[k] for k in positions)
        peak = max(peak,pnl)
        drawdown = max(drawdown,peak-pnl)
        assert len(positions) <= 4 and lots <= 8 and cash >= -35000
    return lots,pnl,drawdown,len(positions),ledger

def main(n):
    assert n>=16 and n%16 == 0
    source_digest = hashlib.sha256(Path(bot.__file__).read_bytes()).hexdigest()
    rows = []
    for rate,cost,bad in [(0,1,False),(.25,1,False),(.5,0,False),(.5,1,False),(.75,1,False),(1,1,False),(.5,2,True)]:
        count = n if rate not in (0,1) else 16
        a,b,c,e,_ = zip(*(trial(i+16112,rate,cost,bad) for i in range(count)))
        row = [rate,cost,bad,count,sum(x>=8 for x in a),median(a),sum(x>0 for x in b),
               sum(x<0 for x in b),round(mean(b),4),median(b),sorted(b)[count//20],
               min(b),max(c),sum(x>0 for x in e)]
        rows.append(row)
        print(*row,flush=True)
    assert source_digest == hashlib.sha256(Path(bot.__file__).read_bytes()).hexdigest(), 'Policy changed. Rerun this study.'
    with (HERE/'replay.csv').open('w',newline='') as f:
        wr = csv.writer(f)
        wr.writerow('rate cost adverse trials eight_lots median_lots profit_count loss_count mean median p05 worst peak_drawdown nonflat'.split())
        wr.writerows(rows)
    with (HERE/'example.csv').open('w',newline='') as f:
        wr = csv.writer(f)
        wr.writerow('slot player signed_qty price cost crossing open high low close'.split())
        wr.writerows(trial(16112,1,1,False,True)[-1])
    (HERE/'source.sha256').write_text(source_digest+'  ../auction.py\n')
if __name__=='__main__': main(int(sys.argv[1]) if len(sys.argv)>1 else 1024)
