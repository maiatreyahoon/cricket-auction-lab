"""Fresh validation paths. Paired comparisons, stratified across valuation models.
Each block uses independent random streams. No accounts or order interface."""
from optimize import *
import argparse
from concurrent.futures import ProcessPoolExecutor
def batch(seed):
    rng=np.random.default_rng(4000000+seed)
    selected=np.loadtxt('results/selected.txt',dtype=int)
    W=np.array([selected,[16,0,0,16],[0,16,0,16],[0,16,4,16],[4,16,16,0],selected//2])
    B=debit(W)
    # For integer net scores, the model leader CDF is exact on this grid.
    d1,d2=cdf(1000),cdf(2000)
    stats=np.zeros((len(W),4,10))
    for j in range(10):
        x=sample(rng,100000)
        unif=rng.random(100000)
        for k in range(4):
            sl=slice(25000*k,25000*(k+1))
            y=(x[sl]*P[k])@W.T-B
            ix=np.clip(np.floor(y).astype(int),0,30000)
            hits=(d1[ix]>unif[sl,None])
            for t,a in enumerate([y,y<0,y>0,y<-3000,y>leaders.max(),hits,d2[ix]>unif[sl,None],y>8000,hits!=hits[:,[3]],y*y]):
                stats[:,k,t]+=a.sum(axis=0)
    return stats
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--millions',type=int,default=100)
    args=parser.parse_args()
    totals=0
    with ProcessPoolExecutor(max_workers=3) as pool:
        for j,row in enumerate(pool.map(batch,range(args.millions)),1):
            totals=totals+row
            if j%10==0: print(j,'million',flush=True)
    N=j*1000000
    names=['integer','coarse','ev','V3','defensive','half']
    res=[]
    for key,group in zip(names,totals):
        for method,r,n in zip(['ridge','weighted','recent_league','desk','combined'],[*group,group.sum(0)],[N//4]*4+[N]):
            res.append([key,method,n,r[0]/n,int(r[1]),int(r[2]),int(r[5]),*(r[1:9]/n)])
    df=pd.DataFrame(res,columns='policy model paths avg_pnl losses profits wins loss_rate profit_rate loss_over_3000 fixed_leader moving_leader volatile_leader over_8000 disagreement_vs_V3'.split())
    df.to_csv('results/validation.csv',index=False,float_format='%.9f')
    print(df.query("model=='combined'").round(6).to_string(index=False))
    assert (df.losses>0).all() and (df.wins<df.paths).all()
