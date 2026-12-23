"""Prepare a two-number refresh from the latest verified observation. No network or order calls."""
import argparse, ast, difflib, json, math, os, re, subprocess, sys, tempfile
from datetime import datetime
from pathlib import Path
from track import ROOT, IST, HALT
LIVE=ROOT.parent/'auction.py'

def check(s):
    h=0
    for c in s:
        h=(h*131+ord(c))%1000000007
    return h

def plan(source, row, now):
    at=datetime.fromisoformat(row['at'])
    if not at.tzinfo or not 0 <= (now-at).total_seconds() <= 900 or now>=HALT:
        raise ValueError('Check requires a current observation before the final halt')
    if row['bot'] != 'on': raise ValueError('Bot is off or status unknown')
    if not all(math.isfinite(row[x]) for x in ['leader','rival','pnl']):raise ValueError('Non-finite mark')
    if not (1 <= row['rank'] <= row['field']) or row['rival']>row['leader']:
        raise ValueError('Inconsistent standings')
    if row['rank']>1 and row['rival']!=row['leader']:
        raise ValueError('Check leader and best other score')
    if row['rank']==1 and abs(row['leader']-row['pnl'])>1:
        raise ValueError('Reconcile leader and personal P&L units or refresh first place')
    stamp=int(at.timestamp())
    rival=row['rival']
    prior={x.targets[0].id:ast.literal_eval(x.value) for x in ast.parse(source).body if isinstance(x,ast.Assign) and x.targets[0].id in ['LEAD','ASOF']}
    if stamp<prior['ASOF']:raise ValueError('Older than current input')
    if stamp==prior['ASOF'] and rival!=prior['LEAD']:raise ValueError('Conflicting observation')
    updated=source
    for key,val in (('LEAD',rival),('ASOF',stamp)):
        updated,n=re.subn('^'+key+r' = -?[0-9]+(?:\.[0-9]+)?(?=\s|$)',key+' = '+format(val,'.15g'),updated,flags=re.M)
        if n!=1:raise ValueError('Expected one numeric constant '+key)
    compile(updated,'candidate.py','exec')
    return updated,prior

def validate(code):
    # Simulate a normal observation, a large deficit, and eventual release of a lead.
    with tempfile.TemporaryDirectory() as folder:
        Path(folder,'auction.py').write_text(code)
        # Test harnesses are in this trusted project. Preload the candidate to make
        # the tests independent of the working copy.
        for test in (LIVE.parent/'verify.py',ROOT/'test_live.py'):
            subprocess.run([sys.executable,'-B','-c',
                'import auction,runpy,sys;runpy.run_path(sys.argv[1])',str(test)],cwd=folder,check=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirmed',type=int,help='Only after the saved running editor matches this candidate checksum')
    args=parser.parse_args()
    row=json.loads(sorted((ROOT/'observations').glob('*.json'))[-1].read_text())
    source=LIVE.read_text()
    new,old=plan(source,row,datetime.now(IST))
    print('Current',len(source),check(source),'candidate',len(new),check(new),flush=True)
    validate(new)
    if source==new:
        print('Already current')
        return
    print(''.join(difflib.unified_diff(source.splitlines(True),new.splitlines(True),n=0)))
    folder=ROOT/'versions'
    folder.mkdir(exist_ok=True)
    path=folder/(str(old['ASOF'])+'-'+str(check(source))+'.py')
    if not path.exists():path.write_text(source)
    if path.read_text()!=source:raise ValueError('Conflicting saved version')
    candidate=ROOT/'candidate.py'
    if args.confirmed is None:
        candidate.write_text(new)
        print('Candidate only. No change to deployed or local active bot.')
    else:
        if args.confirmed!=check(new) or candidate.read_text()!=new or LIVE.read_text()!=source:
            raise ValueError('Mismatch between confirmed, proposed or local versions')
        os.replace(candidate,LIVE)
        print('Updated local record of verified save.')
if __name__=='__main__':main()
