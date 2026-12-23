"""Conditional, offline rank-targeting experiment. No order submission."""
from forecast import forecast,prices,save,L,p,b,s,Path,np,pd,form
from itertools import product
from policy import rank_gate
table=forecast()
leaders=np.loadtxt('data/standings.txt')
assert len(leaders)==50 and np.isfinite(leaders).all()
depth=[prices(t) for t in b.asks]
# Small search on the concurrent snapshot only. Include a no-position decision.
def grid():
    possible=[]
    for i,a in enumerate(depth):
        cap=min(16,int(s.cap[i]),sum(s.low[i]<=px<=s.high[i] for px in a))
        possible.append(range(0,cap+1,4) if table.candidate[i] else [0])
    W=np.asarray(list(product(*possible)))
    teams=W.reshape(-1,4,3).sum(2)
    return W[(W.sum(1)<=48)&(teams.max(1)<=20)&(((teams>0).sum(1)>=2)|(W.sum(1)==0))]
def spent(W,fee=1):
    return np.array([sum(sum(depth[i][:n])+fee*n for i,n in enumerate(w)) for w in W])
W=grid()
W=W[spent(W)<=10000]
assert (W<=s.cap.to_numpy()).all()
B=spent(W)
index=table.candidate.to_numpy()
# Resample whole historical League dates; conditional forecasts normalize scores per appearance.
appear=L.query('played==1').pivot(index='date',columns='player_id',values='points').to_numpy()
z=appear/np.nanmean(appear,axis=0)
q=form('2026-12-21')[1]
first=1-s.out.to_numpy()
def shocks(rng,n,sd=.15):
    matrix=np.zeros((n,12))
    for day in range(5):
        u=z[rng.integers(len(z),size=n)].copy()
        for i in range(12):
            gap=np.isnan(u[:,i])
            u[gap,i]=rng.choice(z[np.isfinite(z[:,i]),i],gap.sum())
        matrix+=u*(rng.random(u.shape)<(first if day==0 else q))
    return matrix*rng.lognormal(-sd*sd/2,sd,matrix.shape)/(first+4*q)
def rival(rng,n,scale=1000):
    # Scores are public marks. Changes are assumptions, not observed rival trades.
    # For the 142 other unlisted accounts, assume all start at the 50th score.
    extra=193-len(leaders)-1
    base=np.r_[leaders,np.full(extra,leaders[-1])]
    return np.concatenate([(base+scale*rng.standard_normal((min(1000,n-i),len(base)))).max(1)
                           for i in range(0,n,1000)])
def choose(n=40000,start=0,minutes=6800):
    # Flat when ahead of the visible field. Re-solve at each new snapshot after qualification.
    if start>leaders.max():return 0,0,0,0
    rng=np.random.default_rng(353)
    X=shocks(rng,n)
    hurdle=rival(rng,n,1000*np.sqrt(minutes/6800))
    hurdle=np.maximum(hurdle,leaders.max())
    ok=np.ones(len(W),bool)
    average=np.zeros(len(W));chance=np.ones(len(W));ev=np.zeros(len(W))
    for name in ['ridge','weighted','recent_league','desk']:
        pnl=(X[:,index]*table[name].values[index])@W[:,index].T-B
        wins=(pnl+start>hurdle[:,None]).mean(0)
        average+=wins/4
        chance=np.minimum(chance,wins)
        ok &= np.quantile(pnl,.05,axis=0)>=-3000
        ev+=pnl.mean(0)/4
    ok &= (ev>=0)|(W.sum(1)==0)
    ids=np.flatnonzero(ok)
    robust=ids[np.lexsort((ev[ids],chance[ids]))[-1]]
    best=ids[np.lexsort((ev[ids],average[ids]))[-1]]
    greedy=ids[ev[ids].argmax()]
    return best,greedy,len(ids),robust
def evaluate():
    best,greedy,nok,robust=choose()
    print('rank search',len(W),'feasible',nok,'best',W[best],B[best],'EV comparator',W[greedy])
    # Separate seeds for evaluation, including new field and skill stresses.
    rng=np.random.default_rng(54321); n=80000
    x=shocks(rng,n); tight=shocks(rng,n,0); wide=shocks(rng,n,.30)
    hurdles=[np.maximum(leaders.max(),rival(rng,n,v)) for v in (0,1000,2000)]
    out=[]
    for name,w in [('conditional',W[best]),('worst_case',W[robust]),('expected_value',W[greedy]),('half_fill',W[best]//2),('flat',W[0])]:
        for variant in ['median','ridge','weighted','recent_league','desk','tight','wide']:
            value=table[variant if variant not in ('tight','wide') else 'median'].to_numpy()
            U={'tight':tight,'wide':wide}.get(variant,x)
            P=(U*value)@w-spent([w])[0]
            out.append([name,variant,int(w.sum()),spent([w])[0],P.mean(),*np.percentile(P,[5,50,95]),
                        *(np.mean(P>hh) for hh in hurdles),np.mean(P>8000),np.mean(P-50>hurdles[1])])
    cols='policy valuation lots debit mean p05 median p95 still_field moving_field volatile_field above_8000 moving_minus50'.split()
    df=pd.DataFrame(out,columns=cols)
    print(df[df.valuation.isin(['median','desk'])].round(4).to_string(index=False))
    save(df,'rank_scenarios')
    comparison=df[df.valuation.isin(['ridge','weighted','recent_league','desk'])].groupby('policy').agg(
        average=('moving_field','mean'),worst=('moving_field','min'),fixed=('still_field','mean'),
        volatile=('volatile_field','mean'),expected=('mean','mean'),worst_p05=('p05','min')).reset_index()
    print(comparison.to_string(index=False))
    save(comparison,'rank_summary')
    positions=table[['id','name','ask']].copy()
    positions['conditional_lots']=W[best];positions['ev_lots']=W[greedy]
    positions['robust_lots']=W[robust]
    positions['actual_target']=0
    assert not rank_gate(0,0,0,False,True,True,False,True,0,900,'open')
    save(positions,'conditional_weights')
    # Vary the gap and amount of uncertainty still attributed to the field.
    plans=[]
    for profit,minutes in [(0,6800),(3200,6800),(4400,6800),(4400,600),(4700,600)]:
        win,_,_,_=(best,None,None,None) if profit==0 else choose(n=10000,start=profit,minutes=minutes)
        plans.append([profit,minutes,*W[win]])
    save(pd.DataFrame(plans,columns=['start_pnl','minutes_left']+list(p.name)),'gap_sensitivity')
if __name__=='__main__':evaluate()
