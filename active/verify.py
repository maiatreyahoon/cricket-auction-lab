"""Local fixtures for launch. Never connects to the game."""
import csv,json,math
from pathlib import Path
import auction as a
a.get,a.values,a.append,a.floor,a.ceil=dict.get,dict.values,list.append,math.floor,math.ceil
a.log=lambda *x:None
actions=[]
a.paper_buy=lambda *args: actions.append(('buy',)+args)
a.paper_sell=lambda *args: actions.append(('sell',)+args)
a.paper_cancel_all=lambda i: actions.append(('cancel',i))
players=[]
for r in csv.DictReader((Path(__file__).parent/'../championship/preview/fixture.csv').open()):
    players.append(dict(id=int(r['id']),team=r['team'],cap=int(r['cap']),band=[int(r['low']),int(r['high'])],
        points=0,matches_left=5,fair=float(r['desk']),bid=int(r['bid']),ask=int(r['ask']),
        bids=[{'size':int(r['bq'])}],asks=[{'size':int(r['aq'])}]))
clock=dict(now=1797972200,closes_in_minutes=6800)
b=dict(clock=clock,next_halt=1798035900,phase='open',out_tomorrow=[5],players=players)
m=dict(lots=0,days=0,counterparties=0,orders=[],positions={},pnl=0,free=50000)
s={}
def run(events=[]):
    actions.clear()
    a.on_event(dict(since=events),m,b,s)
    assert len(json.dumps(s))<8000 and len(actions)<=48
    for x in actions:
        if x[0]=='cancel':continue
        side,i,px,n=x
        lo,hi=players[i-1]['band']
        assert lo<=px<=hi and 1<=n<=4
        if side=='sell':assert n<=m['positions'][str(i)]
    return actions[:]
op=run()
print('Opening',op)
assert 0<len(op)<=4 and len(set(players[x[1]-1]['team'] for x in op))==len(op)
m.update(lots=1,counterparties=1,days=1,positions={'8':1},orders=[dict(player=1,side='buy',price=156)])
ev=dict(type='fill',side='bought',player=8,qty=1,price=233)
assert ('sell',8,236,1) in run([ev])
assert s['in8'][1]==233
s['in8'][1]=231.7
m['holdings']=[dict(player=8,lots=1,avg=233)]
assert ('sell',8,236,1) in run() and s['in8'][1]==233
m['orders'][0]['script']=False
assert not run()
m['orders'][0]['script']=True
m['holdings']=[]
clock['now']+=7210
assert ('cancel',1) in run() and ('sell',8,232,1) in actions
m.update(positions={},orders=[],lots=8)
assert not run()
b['phase']='collect'
assert not run()
b['phase']='open'
clock['now']+=86400
b['next_halt']+=86400
assert run()
m.update(lots=16,counterparties=2,days=2)
run()
assert not s.get('rank')
m['counterparties']=3
clock['closes_in_minutes']=4600
for _ in range(60):
    clock['now']+=30
    orders=run()
    if not orders:break
    assert len(orders)==1
    side,i,px,n=orders[0]
    assert side=='buy'
    m['positions'][str(i)]=m['positions'].get(str(i),0)+n
    m['free']-=px*n
    assert max(m['positions'].values())<=16 and sum(m['positions'].values())<=48 and m['free']>=40000
    for team in set(p['team'] for p in players):
        assert sum(m['positions'].get(str(p['id']),0) for p in players if p['team']==team)<=20
assert s['rank']==1 and m['positions']
print('Synthetic depth resets each tick. Rank',m['positions'],'free',m['free'])
m['pnl']=-1550
assert all(x[0]=='sell' for x in run()) and s['stop']
m['pnl']=0
assert all(x[0]=='sell' for x in run())
print('Qualification, halt, reconciliation, rollover, sizing and stop checks passed')
