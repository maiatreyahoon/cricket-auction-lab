"""Integer-grid challenger. Offline only. No trading calls."""
from rank import table,s,depth,index,leaders,product,np,pd,save
import math
ids=np.where(index)[0]
assert ids.tolist()==[1,7,9,11]
P=table[['ridge','weighted','recent_league','desk']].to_numpy()[ids].T
# Integrate independent changes in rival scores out of the search. CDF indexed by integer profit.
def cdf(sd):
    if sd==0:return (np.arange(30001)>leaders.max()).astype(float)
    phi=np.fromiter((.5*math.erfc(-u/sd/math.sqrt(2)) for u in range(30001)),float)
    C=np.ones(len(phi))
    for v in leaders.astype(int):
        C[v:]*=phi[:len(C)-v]
    v=int(leaders[-1]);C[v:]*=phi[:len(C)-v]**142
    C[:int(leaders.max()+1)]=0
    return C
from rank import z,q,first
def sample(rng,n,sd=.15):
    S=np.zeros((n,len(ids)))
    for j in range(5):
        dates=rng.integers(len(z),size=n)
        u=z[dates[:,None],ids]
        for k,i in enumerate(ids):
            missing=np.isnan(u[:,k])
            u[missing,k]=rng.choice(z[np.isfinite(z[:,i]),i],missing.sum())
        if j:u*=rng.random(S.shape)<q[ids]
        S+=u
    return S*rng.lognormal(-sd*sd/2,sd,S.shape)/(first[ids]+4*q[ids])
def debit(W,fee=1):
    return sum((np.cumsum([0]+depth[i])[W[:,j]]+W[:,j]*fee for j,i in enumerate(ids)))
def grid():
    W=np.asarray(list(product(range(17),repeat=4)))
    cost=debit(W)
    teams=np.column_stack((W[:,0],W[:,1],W[:,2]+W[:,3]))
    valid=(cost<=10000)&(W.sum(1)<=48)&(teams.max(1)<=20)&((teams>0).sum(1)>=2)
    valid&=(W@P.mean(0)>=cost)&(W<=s.cap.to_numpy()[ids]).all(axis=1)
    return W[valid]
def evaluate_grid(W,n,seed):
    rng=np.random.default_rng(seed)
    X=sample(rng,n).astype('f')
    D=cdf(1000)
    out=[]
    for a in range(0,len(W),max(1,min(1024,1500000//n))):
        w=W[a:a+max(1,min(1024,1500000//n))]
        cost=debit(w)
        # Stratified by valuation, common random numbers.
        win=[];risk=[];loss=[]
        for fair in P:
            y=(w.astype('f')*fair.astype('f'))@X.T-cost.astype('f')[:,None]
            risk.append((y<-3000).mean(1))
            loss.append((y<0).mean(1))
            ix=np.minimum(y.astype('i'),30000)
            win.append(np.where(ix>leaders.max(),D[ix],0).mean(1))
        out.extend(np.column_stack([w,cost,np.mean(win,0),np.min(win,0),np.max(risk,0),np.mean(loss,0)]))
    return pd.DataFrame(out,columns=['slot1','slot2','slot3','slot4','debit','win','min_win','bad_tail','loss']).sort_values('win',ascending=False)
def search():
    W=grid()
    print('screen',len(W),flush=True)
    a=evaluate_grid(W,2048,117)
    save(a,'grid')
    # Leave room for sampling error on preliminary risk estimates.
    b=a[a.bad_tail<=.065]
    candidates=pd.concat([b.head(300),b.nlargest(80,'min_win'),b[b.bad_tail<=.047].head(80)]).drop_duplicates()
    print('refinement',len(candidates),flush=True)
    c=evaluate_grid(candidates.iloc[:,:4].to_numpy(int),65536,218)
    save(c,'finalists')
    safe=c[c.bad_tail<=.048]
    print(safe.head(8),flush=True)
    assert len(safe)>0
    np.savetxt('results/selected.txt',safe.iloc[:1,:4].values,fmt='%d')
if __name__=='__main__':search()
