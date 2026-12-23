from optimize import *
import subprocess,tempfile,io
from concurrent.futures import ThreadPoolExecutor
def execute():
    policies=['depth_checked','integer','coarse','ev','prior_V3','defensive']
    weights=np.array([[16,1,4,15],[15,2,2,16],[16,0,0,16],[0,16,0,16],[0,16,4,16],[4,16,16,0]])
    assert np.all(weights[0]<=[depth[i].count(depth[i][0]) for i in ids])
    with tempfile.TemporaryDirectory() as tmp:
        exe=tmp+'/mc'
        subprocess.run(['cc','-O3','-std=c11','billion.c','-o',exe,'-lm'],check=True)
        buf=io.StringIO()
        print(int(leaders.max()),file=buf)
        for arr in [q[ids],np.nan_to_num(z[:,ids],nan=-1),P,np.array([np.cumsum([0]+depth[i][:16]) for i in ids]),weights,cdf(1000),cdf(2000)]:
            np.savetxt(buf,arr.reshape(-1))
        payload=buf.getvalue().encode()
        def worker(j):
            seed=779305101+100000000000*j
            return np.loadtxt(io.BytesIO(subprocess.check_output([exe,str(seed),'50000000'],input=payload)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            for j,data in enumerate(pool.map(worker,range(20))):
                if j==0:total=data.copy()
                else:total[:,3:]+=data[:,3:]
                print(50*(j+1),'million paths complete',flush=True)
    scenarios=['baseline','partial','adverse','volatile']
    names=['ridge','weighted','recent_league','desk']
    records=[]
    for a,b,c,n,l,p1,w,t,f,s1 in total:
        records.append([scenarios[int(a)],names[int(b)],policies[int(c)],int(n),int(l),int(p1),int(w),int(t),int(f),s1])
    df=pd.DataFrame(records,columns='scenario model portfolio draws losses profits first below_minus3000 above_leader pnl_sum'.split())
    save(df,'billion_by_model')
    summarize()
def summarize():
    df=pd.read_csv("results/billion_by_model.csv")
    stats=df.drop(columns='model').groupby(['scenario','portfolio']).sum().reset_index()
    for k in ['losses','profits','first','below_minus3000','above_leader','pnl_sum']:
        stats[k+'_per_path']=stats[k]/stats.draws
    assert (stats.draws==250000000).all() and (stats["first"]<=stats.above_leader).all()
    assert (stats.losses>0).all() and (stats["first"]<stats.draws).all()
    stats.to_csv('results/billion.csv',index=False,float_format='%.9f')
    print(stats[['scenario','portfolio','losses','first','pnl_sum_per_path']].to_string(index=False))
if __name__=='__main__':execute()
