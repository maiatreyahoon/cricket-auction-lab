"""Fold-by-fold form check. The original ridge forecasts are frozen in data/."""
import pandas as pd, numpy as np
from pathlib import Path
import os
os.chdir(Path(__file__).resolve().parent)
def read(n):return pd.read_csv('data/'+n+'.csv')
def save(x,n):x.to_csv('results/'+n+'.csv',index=False,float_format='%.6f')
h=read('history'); p=read('players'); v=read('values'); s=read('snapshot'); b=read('book')
L=h[h.competition=='League']
F=read('walk_forward').query("method=='ridge'").copy()
assert len(F)==240 and np.all(p.id==v.id) and np.all(s.id==b.id)
def form(cut,league_only=False):
    league=L[L.date<cut]
    a=league if league_only else h[(h.date<cut)&h.competition.isin(['Domestic','League'])]
    a=a[a.played==1].merge(p[['id','role']],left_on='player_id',right_on='id')
    roles=p.role.replace({'Wicketkeeper':'Batter'})
    a.role=a.role.replace({'Wicketkeeper':'Batter'})
    a['w']=2**(-(pd.to_datetime(a.date).max()-pd.to_datetime(a.date)).dt.days/365)
    a['wp']=a.points*a.w
    own=a.groupby('id')[['w','wp']].sum().values
    grp=a.groupby('role')[['w','wp']].sum().loc[roles].values
    prior=0 if league_only else 10
    mu=(own[:,1]+prior*grp[:,1]/grp[:,0])/(own[:,0]+prior)
    q=(league.groupby('player_id').played.sum().values+9)/(len(league)/12+10)
    return mu,q
def validate():
    records=[]
    for date,sub in F.groupby('date'):
        sub=sub.sort_values('id')
        ridge=sub.prediction.values
        mu,q=form(date); pooled=mu*5*q; recent=form(date,True)[0]*5*q
        for label,pred in [('ridge',ridge),('weighted',pooled),('recent_league',recent),('median',np.median([ridge,pooled,recent],axis=0))]:
            for i,y in enumerate(sub.actual):
                records.append([date,int(date[:4]),label,i+1,pred[i],y,pred[i]-y])
    data=pd.DataFrame(records,columns='date season method id forecast actual error'.split())
    save(data,'forecasts')
    metrics=data.groupby(['season','method']).error.agg(mae=lambda x:x.abs().mean(),rmse=lambda x:np.sqrt(np.mean(x*x)),bias='mean').reset_index()
    print(metrics.round(2));save(metrics,'model_test')
def prices(txt):
    return [int(part.split(':')[0]) for part in txt.split() for _ in range(int(part.split(':')[1]))]
def forecast():
    m,q=form('2026-12-21'); l=form('2026-12-21',True)[0]
    count=4*q+1-s.out.values
    ans=p[['id','name','team_code']].copy()
    ans['bid']=b.bids.map(lambda t:prices(t)[0]);ans['ask']=b.asks.map(lambda t:prices(t)[0])
    ans['ridge']=v.fair
    ans['weighted']=m*count
    ans['recent_league']=l*count
    ans['desk']=s.desk
    ans['median']=ans[['ridge','weighted','recent_league']].median(axis=1)
    ans['pre_recent']=5*l*q
    ans['range']=ans[['ridge','weighted','recent_league']].max(axis=1)-ans[['ridge','weighted','recent_league']].min(axis=1)
    ans['candidate']=(ans['median']-ans.ask>=2)&(ans['range']<=.25*ans['median'])
    return ans
if __name__=='__main__':
    validate()
    tbl=forecast()
    print(tbl.round(1).to_string(index=False))
    save(tbl,'signals')
