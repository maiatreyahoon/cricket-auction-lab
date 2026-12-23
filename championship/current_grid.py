"""Integer-exact resampling of League score vectors, long-only V3 family.
Run with the championship package folder as argv[1]. Uses no account or API."""
from pathlib import Path
import sys,json,itertools
import numpy as np
import pandas as pd
here=Path(__file__).resolve().parent
base=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else here
source=base/'data'
dest=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else base/'results'
dest.mkdir(exist_ok=True,parents=True)
def load(n):return pd.read_csv(source/(n+'.csv'))
hist=load('history').query("competition=='League'")
quotes=load('book').sort_values('id')
signals=pd.read_csv(base/'results'/'signals.csv').sort_values('id')
snap=load('snapshot').sort_values('id')
hurdle=int(np.loadtxt(source/'standings.txt').max())
m=hist.pivot(index='date',columns='player_id',values='points')
a=hist.pivot(index='date',columns='player_id',values='played')
assert np.array_equal(np.array(quotes.id),m.columns)
assert np.array_equal(np.array(signals.id),m.columns)
assert np.array_equal(np.array(snap.id),m.columns)
assert len(m)==42 and np.all(m.values>=0)
depth=[[int(piece.split(':')[0]) for piece in text.split() for _ in range(int(piece.split(':')[1]))] for text in quotes.asks]
ask=np.array([z[0] for z in depth])
mask=(signals['median'].values-ask>=2)&(signals['range'].values<=signals['median'].values*.25)&(snap.out.values==0)
caps=np.minimum(16,snap.cap.values)
caps=np.minimum(caps,np.array([sum(lo<=v<=hi for v in prices) for prices,lo,hi in zip(depth,snap.low,snap.high)]))
caps=np.where(mask,caps,0)
fees=1
vectors=[]
for qty in itertools.product(*[range(0,int(c)+1,4) for c in caps]):
    teams=np.array(qty).reshape(4,3).sum(1)
    if sum(qty)>48 or teams.max()>20 or (teams>0).sum()<2:continue
    paid=sum(sum(prices[:n]) for n,prices in zip(qty,depth))
    if paid+fees*sum(qty)>10000:continue
    vectors.append((qty,paid))
grid=np.asarray([row[0] for row in vectors],dtype=int)
paid=np.asarray([row[1] for row in vectors],dtype=int)
assert len(grid)>0 and (grid%4==0).all()
debits=paid+fees*grid.sum(axis=1)
common=a.values[:,mask].all(1)
def count(day,first):
    dist=np.bincount(day[first]).astype(np.int64)
    scores,freq=np.unique(day,return_counts=True)
    for _ in range(4):
        new=np.zeros(len(dist)+day.max(),dtype=np.int64)
        for score,n in zip(scores,freq):
            new[score:score+len(dist)]+=n*dist
        dist=new
    assert dist.sum()==first.sum()*len(day)**4
    return dist
detailed=[]
for k,(w,debit) in enumerate(zip(grid,debits)):
    row=dict(weights=' '.join(f'{i+1}:{x}' for i,x in enumerate(w) if x),debit=debit)
    for tag,subset in [('all',np.ones(len(m),bool)),('recent',m.index.str.startswith('2026'))]:
        day=m.values[subset]@(w//4)
        dist=count(day,common[subset])
        val=4*np.arange(len(dist))-debit
        n=dist.sum(); loss=dist[val<0].sum(); win=dist[val>hurdle].sum()
        row.update({tag+'_'+name:x for name,x in dict(n=n,losses=loss,wins=win,loss_share=loss/n,beat_share=win/n,mean=(val@dist)/n,p05=val[np.searchsorted(dist.cumsum(),n*.05)]).items()})
    detailed.append(row)
d=pd.DataFrame(detailed)
d.to_csv(dest/'exact_grid.csv',index=False)
blocks=[]
for season in ['2024','2025','2026']:
    ds=[date for date in m.index if date.startswith(season)]
    for j in range(len(ds)-4):
        if not a.loc[ds[j]].values[mask].all():continue
        totals=m.loc[ds[j:j+5]].sum(axis=0).values
        pnl=totals@grid.T-paid
        blocks.append(dict(start=ds[j],end=ds[j+4],min_zero_cost=int(pnl.min()),max_zero_cost=int(pnl.max()),loss_count=int(sum(pnl<0)),win_count=int(sum(pnl>hurdle))))
pd.DataFrame(blocks).to_csv(dest/'exact_blocks.csv',index=False)
summary={'hurdle':hurdle,'ids':list(map(int,quotes.id[mask])),'nonflat':len(d),'blocks':len(blocks),'uniform_losses':[b for b in blocks if b['max_zero_cost']<0]}
for tag in ['all','recent']:
    summary[tag]={'paths_each':int(d[tag+'_n'].iloc[0]),'combinations':int(d[tag+'_n'].sum()),'min_loss':d.loc[d[tag+'_loss_share'].idxmin()].to_dict(),'max_win':d.loc[d[tag+'_beat_share'].idxmax()].to_dict(),'perfect':int((d[tag+'_wins']==d[tag+'_n']).sum())}
text=json.dumps(summary,indent=2)
(dest/'exact_summary.json').write_text(text+'\n')
print(text)
