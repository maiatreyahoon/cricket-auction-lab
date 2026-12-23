"""Offline scenarios. No network access, credentials, or account writes."""
from pathlib import Path
import sys,math,copy,csv,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import auction as a
a.get,a.values,a.append,a.floor,a.ceil=dict.get,dict.values,list.append,math.floor,math.ceil
a.log=lambda *args:None
ops=[]
a.paper_buy=lambda *args:ops.append(('buy',)+args)
a.paper_sell=lambda *args:ops.append(('sell',)+args)
a.paper_cancel_all=lambda i:ops.append(('cancel',i))
with (Path(__file__).resolve().parents[2]/'championship/preview/fixture.csv').open() as f:
    players=[dict(id=int(r['id']),team=r['team'],cap=int(r['cap']),band=[int(r['low']),int(r['high'])],
        points=0,matches_left=5,fair=float(r['desk']),bid=int(r['bid']),ask=int(r['ask']),
        bids=[{'size':int(r['bq']),'price':int(r['bid'])}],asks=[{'size':int(r['aq']),'price':int(r['ask'])}]) for r in csv.DictReader(f)]
def reset():
    global book,me,state
    a.LEAD=4500
    book=dict(clock=dict(now=a.ASOF+5,closes_in_minutes=4600,weekday='Thu'),next_halt=a.ASOF+50000,phase='open',out_tomorrow=[5],players=copy.deepcopy(players))
    me=dict(lots=15,days=2,counterparties=3,orders=[],positions={},pnl=0,free=50000,cash=50000)
    state={}
def run():
    ops.clear()
    a.on_event(dict(since=[]),me,book,state)
    assert len(json.dumps(state)) <= 8000 and len(ops)<=48
    for o in ops:
        if o[0]=='sell':assert o[3]<=me['positions'][str(o[1])]
    return ops[:]
def buys():return [o for o in run() if o[0]=='buy']
for age,mins,want in [(5,4600,48),(14401,4600,24),(5,6800,36)]:
    reset()
    book['clock'].update(now=a.ASOF+age,closes_in_minutes=mins)
    for _ in range(30):
        x=buys()
        if not x:break
        _,i,p,n=x[0]
        me['positions'][str(i)]=me['positions'].get(str(i),0)+n
        me['free']-=p*n
        me['cash']=me['free']
        book['clock']['now']+=30
    assert sum(me['positions'].values())==want,(want,me)
    print('Timed size limit passed',want)
reset()
assert buys()
me.update(pnl=5200,positions={'8':1},cash=54900)
book['players'][7]['bids']=[]
assert not run() and not state.get('lock')
book['players'][7]['bids']=[dict(price=232,size=10)]
assert run()==[('sell',8,232,1)] and state['lock']==1
me.update(positions={},pnl=5132,cash=55132)
a.LEAD=5000
assert not run() and state['lock']==1
a.LEAD=6500
assert buys() and state['lock']==0
me.update(pnl=3600)
assert not run() and state['stop']==1
a.LEAD=7500
assert not run() and state['stop']==1
reset()
me.update(lots=14)
assert len(buys())==1
me.update(positions={'8':1},holdings=[dict(player=8,lots=1,avg=233)])
assert not buys()
reset()
me.update(lots=10)
book['next_halt']=book['clock']['now']+7100
assert not buys()
book['clock']['weekday']='Sun'
assert buys()
book['next_halt']=book['clock']['now']+1199
assert not buys()
reset()
me.update(lots=2,days=1,counterparties=2,orders=[dict(player=1,price=156,side='buy',script=True)])
run()
book['clock']['now']+=301
assert ('cancel',1) not in run()
book['players'][0]['bid']=157
assert ('cancel',1) in run()
print('Passed full-depth profit protection, reopening, sticky drawdown, near-qualification sizing, Sunday cutoff and queue retention')
