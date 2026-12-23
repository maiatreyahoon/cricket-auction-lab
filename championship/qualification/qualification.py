"""Local dry-run study of one input tape. Python >=3.9 stdlib. No live APIs.
Usage: python3 qualification.py [input_folder] [trials_per_cell].
Runs from the working directory with championship/data or a supplied data directory.
"""
import random,csv,math,sys
from statistics import mean,median
from pathlib import Path
from functools import lru_cache
folder=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'data'
dest=Path(__file__).resolve().parent
def load(name):
    with (folder/(name+'.csv')).open() as f:return list(csv.DictReader(f))
desk={int(r['id']):5*float(r['per_match'])*float(r['plays']) for r in load('snapshot')}
ref={int(r['id']):(float(r['pre_news'])+desk[int(r['id'])])/2 for r in load('values')}
band={i:(math.ceil(.70*p),math.floor(1.30*p)) for i,p in desk.items()}
bars=[{} for _ in range(44)]
data=[r for r in load('day-02') if r['kind']=='bar']
assert data
epoch=min(int(r['time']) for r in data)
for r in data:bars[(int(r['time'])-epoch)//900][int(r['player_id'])]=tuple(int(r[k]) for k in ['open','high','low','close'])
# depth, holding bars, passive spread above original entry, passive ask offset from last, aggressive sell offset
policies={'V3':(1,4,3,1,2),'patient':(1,8,3,1,1),'deeper':(2,8,3,1,1),'wide':(2,8,4,1,1),'staged':(1,8,3,1,1)}
@lru_cache(None)
def candidates(slot,depth):
    pool=[]
    for i,(_,_,_,cl) in bars[slot-1].items():
        px=min(cl-depth,math.floor(ref[i]-2))
        if band[i][0]<=px<=band[i][1] and cl-px<=depth+1:
            pool.append((px-ref[i],i,px))
    return sorted(pool)
def run(policy,seed,start,rate,cost=1,delay=0,stress=False,trace=False,cap=4):
    depth,hold,spread,askoffset,exitoffset=policies[policy]
    rng=random.Random(seed)
    inventory={}; used=set(); cash=peak=maxdd=0; marks={}; log=[]; pending=[]; open_cost=0
    for j,bar in enumerate(bars):
        if j<start:continue
        orders=[]
        for i,(entry,px) in inventory.items():
            if i not in bars[j-1]:continue
            cl=bars[j-1][i][3]
            urgent=j-entry>hold or j>=40 or maxdd>=60
            if policy=='staged':
                urgent=urgent or j>=36
                exitoffset=2 if j>=36 or j-entry>hold+1 else 1
            offer=max(band[i][0],cl-exitoffset) if urgent else max(cl+askoffset,px+spread)
            if band[i][0]<=offer<=band[i][1]:orders.append((i,-1,offer,urgent))
        room=min(4-len(inventory),cap-len(used))
        if j<36 and room>0 and maxdd<60:
            for _,i,bid in candidates(j,depth):
                if i not in used:
                    orders.append((i,1,bid,False))
                    room-=1
                if not room:break
        if delay:orders,pending=pending,orders
        for i,side,px,urgent in orders:
            if side==1 and (i in used or j>=36 or len(used)>=cap or len(inventory)>=4 or maxdd>=60):continue
            if side==-1 and i not in inventory:continue
            if i not in bar:continue
            op,hi,lo,cl=bar[i]
            hit=(op>=px) if urgent else ((lo<px) if side==1 else (hi>px))
            # Counterfactual adverse selection: adverse closes twice as likely as favorable ones.
            prob=rate if not stress or (cl-px)*side<0 else rate/2
            if not hit or rng.random()>=prob:continue
            if side==1:
                inventory[i]=(j,px);used.add(i)
            else:del inventory[i]
            cash-=px*side+cost
            if trace: log.append((j,i,side,px,cost,urgent,lo,hi))
        marks.update({i:q[3] for i,q in bar.items()})
        open_cost=sum(marks[i] for i in inventory)
        pnl=cash+open_cost
        peak=max(pnl,peak);maxdd=max(maxdd,peak-pnl)
        assert len(inventory)<=4 and cash>=-35000
    return (2*len(used)-len(inventory),pnl,maxdd,len(inventory),pnl-.3*open_cost,log)
def save(name,header,rows):
    with (dest/name).open("w",newline="") as f:
        w=csv.writer(f);w.writerow(header.split());w.writerows(rows)
def main(N):
    results=[];traces=[]
    for p in policies:
        n,profit,dd,inv,down,log=run(p,0,1,1,trace=True)
        print(p,n,profit,dd,inv)
        traces.extend((p,)+z for z in log)
        for rate,cost,delay,bad in [(0,1,0,False),(.25,1,0,False),(.5,1,0,False),(.75,1,0,False),(1.,1,0,False),(.5,2,0,False),(.5,1,1,False),(.5,1,0,True),(.5,2,1,True)]:
            outcomes=[run(p,33821+k,1+k%16,rate,cost,delay,bad) for k in range(N)]
            n,profit,dd,inv,down,_=zip(*outcomes)
            z=(p,N,rate,cost,delay,bad,mean(x>=8 for x in n),median(n),mean(profit),median(profit),sorted(profit)[N//20],min(profit),mean(x>0 for x in profit),mean(x<0 for x in profit),median(dd),max(dd),mean(x>0 for x in inv),sorted(down)[N//20])
            results.append(z)
            if rate==.5:print(z)
    save("qualification.csv","policy trials rate cost lag adverse reached_eight fills_median mean median p05 worst profit_fraction loss_fraction drawdown_median drawdown_max residual_risk p05_shock",results)
    save("qual_ledger.csv","policy slot id signed_qty limit cost urgent low high",traces)
if __name__=='__main__':main(int(sys.argv[2]) if len(sys.argv)>2 else 3200)
