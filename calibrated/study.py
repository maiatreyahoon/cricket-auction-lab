"""Run from this directory. Offline, deterministic. All currency units are points."""
import numpy as np, pandas as pd, json, math, os
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1]/'championship/data')
h,d,p=[pd.read_csv(f+'.csv') for f in ('history','day-02','players')]
s=pd.read_csv('snapshot.csv')
assert p.name.tolist()==s.name.tolist() and p.id.tolist()==list(range(1,13))
assert not h.duplicated(['date','player_id']).any()
assert (h.player==h.player_id.map(p.set_index('id').name)).all()
r,w=h.runs,h.wickets
assert (h.points==r+25*w+8*h.catches+8*(r>=50)+8*(r>=100)+8*(w>=3)+8*(w>=5)).all()
L=h[h.competition=='League']
L.groupby('player_id').agg(fixtures=('played','size'),appearances=('played','sum'),points=('points','sum')).to_csv('league.csv')
h[h.played==1].groupby(['player_id','competition']).points.agg(['size','mean','std']).to_csv('formats.csv')
print('scores verified',len(h),'League',len(L),'played',L.played.sum())
rng=np.random.default_rng(23122026)
eye=np.eye(12)
def fit(cut,method):
    a=h[h.date<cut]
    l=a[a.competition=='League']
    q=(l.groupby('player_id').played.sum().values+9)/(len(l)/12+10)
    x=l[l.played==1]
    g=x.groupby('player_id').points
    mu=g.mean().values
    var=g.var().values/g.size().values
    if method=='pool':
        b=a[a.played==1].groupby('player_id').points
        return b.mean().values,b.var().values/b.size().values,q,x
    if method=='league':return mu,var,q,x
    # Gaussian partial pooling with role, player, competition, venue and opponent effects
    b=a[(a.played==1)&(a.competition!='T10 Series')].copy()
    i=b.player_id.values-1
    role=pd.get_dummies(p.role,dtype=float).values
    opp=pd.get_dummies(b.opponent.where(b.competition=='League'),dtype=float).values
    X=np.column_stack([np.ones(len(b)),role[i],eye[i],b.competition=='Domestic',b.competition=='Internationals',b.venue.map({'Home':.5,'Away':-.5}),opp])
    Z=np.column_stack([np.ones(12),role,eye,np.zeros((12,3)),np.tile(opp.mean(0)*len(b)/len(x),(12,1))])
    wt=np.ones(len(b))
    if method=='form':
        wt=2**(-(pd.Timestamp(cut)-pd.to_datetime(b.date)).dt.days.values/365)
    prior=np.r_[.001,np.full(role.shape[1],4),8*np.ones(12),4,4,8,20*np.ones(opp.shape[1])]
    A=np.linalg.inv((X.T*wt)@X+np.diag(prior))
    beta=A@(X.T*wt)@b.points.values
    return Z@beta,np.diag(Z@A@Z.T)*np.average((b.points-X@beta)**2,weights=wt),q,x
def draws(mu,var,q,x,first,n):
    # Empirical resampling of joint League dates with player-specific attendance
    tab=x.pivot(index='date',columns='player_id',values='points').to_numpy()
    weights=tab/np.nanmean(tab,axis=0)
    z=np.log1p(var/mu**2)
    skill=rng.lognormal(np.log(mu)-z/2,np.sqrt(z),(n,12))
    y=np.zeros_like(skill)
    for t in range(5):
        u=weights[rng.integers(len(tab),size=n)].copy()
        for i in range(12):
            miss=np.isnan(u[:,i])
            u[miss,i]=rng.choice(weights[np.isfinite(weights[:,i]),i],miss.sum())
        y+=u*skill*(rng.random(skill.shape)<(q if t else first))
    return y
methods=['pool','league','ridge','form']
records=[]
for year in [2025,2026]:
    sub=L[L.season==year]
    dates=sorted(sub.date.unique())
    for j,date in enumerate(dates[:-4]):
        future=sub[sub.date.isin(dates[j:j+5])].groupby('player_id').points.sum().values
        for method in methods:
            m,v,q,x=fit(date,method)
            pred=5*m*q
            lo,hi=np.percentile(draws(m,v,q,x,q,4000),[5,95],axis=0)
            for k in range(12):
                records.append([year,date,k+1,method,pred[k],future[k],lo[k],hi[k]])
f=pd.DataFrame(records,columns='year date id method prediction actual p05 p95'.split())
f['error']=f.prediction-f.actual
f['covered']=f.actual.between(f.p05,f.p95)
f.to_csv('walk_forward.csv',index=False)
metrics=f.groupby(['year','method']).agg(mae=('error',lambda x:x.abs().mean()),rmse=('error',lambda x:np.sqrt((x*x).mean())),bias=('error','mean'),coverage=('covered','mean'))
method=metrics.loc[2025].mae.idxmin()
print(metrics.round(3), 'selected',method)
metrics.to_csv('validation.csv')
m,v,q,x=fit('2026-12-21',method)
pre=5*m*q
first=1-s.out.values
games=first+4*q
fair=m*games
y=draws(m,v,q,x,first,60000)
assert np.max(abs(y.mean(0)-fair)/y.std(0)*np.sqrt(len(y)))<5
lo,med,hi=np.percentile(y,[5,50,95],axis=0)
unc=1.96*np.sqrt(games**2*v+16*m**2*q*(1-q)/53)
vals=p[['id','name','team_code']].rename(columns={'team_code':'team'})
for key in ['bid','ask']:
    arr=np.array([list(map(int,t.split()[0].split(':'))) for t in s[key+'s']])
    vals[key],vals[key[0]+'q']=arr.T
vals=vals.assign(mu=m,plays=q,pre_news=pre,fair=fair,rupees=np.round(fair*10000),p05=np.round(lo),median=np.round(med),p95=np.round(hi),buy=fair-vals.ask,sell=vals.bid-fair,uncertainty=unc,position=0)
vals['signal']=np.where(np.maximum(vals.buy,vals.sell)>unc+1,'Review','Wait')
vals.round(3).to_csv('values.csv',index=False)
print(vals[['name','fair','p05','p95','buy','sell','uncertainty','signal']].round(2).to_string(index=False))
Path("valuation.html").write_text('<meta charset="utf-8"><title>Valuation</title><style>body{font:15px system-ui;margin:4%;color:#134047}td,th{padding:.55em;border-bottom:1px solid #ddd}tr:hover{background:#def}</style><h1>Five-match forecasts</h1><p>Gross edges in points. Review fees and market depth separately.</p>'+vals.round(2).to_html(index=False,border=0))
