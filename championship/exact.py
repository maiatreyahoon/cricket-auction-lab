"""Compute integer joint historical counts; verify against independent convolution."""
from optimize import *
from rank import L
import subprocess,tempfile
M=L.pivot(index='date',columns='player_id',values='points').iloc[:,ids]
A=L.pivot(index='date',columns='player_id',values='played').iloc[:,ids].all(axis=1)
w=grid()
c=debit(w)
pnl=w@M.loc['2026-04-07':'2026-04-23'].sum().values-debit(w,0)
print('April zero-cost outcome range',pnl.min(),pnl.max(),len(pnl))

baseline=pd.read_csv('results/exact_grid.csv')
with tempfile.TemporaryDirectory() as folder:
    exe=folder+'/count'
    subprocess.run(['cc','-O3','-std=c11','count.c','-o',exe],check=True)
    for y in ['all','2026']:
        mask=M.index.str.startswith('' if y=='all' else y)
        with open(folder+'/input','w') as fp:
            print(mask.sum(),int(leaders.max()),file=fp)
            np.savetxt(fp,np.column_stack((M.values[mask],A.values[mask])),fmt='%d')
            np.savetxt(fp,np.column_stack((w,c)),fmt='%d')
        output='results/integer_'+y+'.csv'
        with open(folder+'/input') as fp,open(output,'w') as f:
            subprocess.run([exe],stdin=fp,stdout=f,check=True)
        t=pd.read_csv(output)
        assert np.array_equal(t.values[:,:4],w)
        assert (t.losses>0).all() and (t.above_leader<t.paths).all()
        keys=[' '.join(f'{i+1}:{n}' for i,n in zip(ids,row) if n) for row in w]
        t.index=keys
        k='all' if y=='all' else 'recent'
        chk=baseline.set_index('weights').loc[baseline.weights.isin(keys).to_numpy()]
        assert len(chk)>100
        assert np.array_equal(t.loc[chk.index,['losses','above_leader']].values,chk[[k+'_losses',k+'_wins']].values)
        print(y,'crosschecks',len(chk),'paths each',t.paths.iloc[0],'total',t.paths.sum(),'least loss',t.losses.min()/t.paths.iloc[0],'max static clearance',t.above_leader.max()/t.paths.iloc[0])
