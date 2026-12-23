"""Offline Auction 6 review log. Run with --help. Only record observations from Priors."""
import argparse
from datetime import datetime, timedelta, timezone
from html import escape
import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parent
IST = timezone(timedelta(hours=5, minutes=30))
HALT = datetime(2026, 12, 27, 19, 55, tzinfo=IST)
CLOSE = datetime(2026, 12, 27, 21, tzinfo=IST)
TARGETS = (('lots', 'Filled lots', 15), ('traders', 'Other traders', 3), ('days', 'IST dates', 2))


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--at', required=True, help='ISO observation time with UTC offset')
    for key in ('lots', 'traders', 'days', 'rank', 'field'):
        p.add_argument('--'+key, required=True, type=int)
    for key, desc in [('pnl','Your P&L'), ('leader','Overall leader'), ('rival','Best other account')]:
        p.add_argument('--'+key, required=True, type=float, help=desc+' in points')
    p.add_argument('--verification', choices=['pending', 'verified', 'unknown'], default='unknown')
    p.add_argument('--bot', choices=['on', 'off', 'unknown'], default='unknown')
    p.add_argument('--qual', action='store_true', help='Only if Priors confirms the trading criteria')
    p.add_argument('--note', default='', help='Public or non-sensitive text for the local record')
    row = vars(p.parse_args(argv))
    try:
        t = datetime.fromisoformat(row['at'].replace('Z','+00:00'))
    except ValueError:
        p.error('Use ISO 8601 date and time')
    if not t.tzinfo:
        p.error('Supply the timezone, e.g. +05:30')
    t = t.astimezone(IST)
    if t < datetime(2026,12,21,tzinfo=IST) or t > datetime.now(IST) + timedelta(minutes=2):
        p.error('Use a past or current Auction 6 timestamp')
    row['at'] = t.isoformat()
    if not all(math.isfinite(row[k]) for k in ('pnl','leader','rival')):
        p.error('P&L and standings must be finite numbers')
    if not (1 <= row['rank'] <= row['field'] and row['field'] >= 2):
        p.error('Rank must be inside a field of at least two accounts')
    if row['rival'] > row['leader']:
        p.error('The best other account cannot outrank the overall leader in points')
    if any(not (0 <= row[k] <= row['lots']) for k in ('traders','days')) or row['days'] > 6:
        p.error('Invalid counts for filled lots, counterparties or dates')
    if row['qual'] and any(row[k] < n for k,_,n in TARGETS):
        p.error('Trading qualification conflicts with the counters')
    if len(row['note']) > 2000:
        p.error('Shorten the note to 2000 characters')
    return row


def n(x, signed=False):
    return format(x, '+,.2f' if signed else ',.2f').rstrip('0').rstrip('.')


def stamp(row):
    return datetime.fromisoformat(row['at']).strftime('%d %b %Y · %H:%M:%S')


def gap(row):
    return row['leader'] - row['pnl']


def render(rows, missed=None):
    a = rows[-1]
    when = datetime.fromisoformat(a['at'])
    alert = ''
    if missed and datetime.fromisoformat(missed['at']) > when:
        alert = (f'<aside role="status"><b>Live check unavailable · {stamp(missed)} IST</b>'
                 f'<p>{escape(missed["note"])}</p>All figures below are from the last successful check.</aside>')
    remaining = [f'{n-a[k]} more {name.lower()}' for k,name,n in TARGETS if a[k] < n]
    status = ' · '.join(remaining) or ('Trading criteria confirmed by Priors' if a['qual'] else
                                        'Counters met · Awaiting official confirmation')
    verify = 'University email verified' if a['verification']=='verified' else (
        'University email status unknown' if a['verification']=='unknown' else 'University email pending')
    phase = 'Trading window ended' if when>=HALT else 'Final trading halt on 27 Dec at 19:55 IST'
    phase += ' · Settlement scheduled for 27 Dec at 21:00 IST'
    trend = 'First recorded observation'
    if len(rows)>1:
        b = rows[-2]
        trend = (f'Since {stamp(b)} IST · P&L {n(a["pnl"]-b["pnl"],True)} points · '
                 f'Leader gap {n(gap(a)-gap(b),True)} points · Filled lots {a["lots"]-b["lots"]:+d}')
    cards = ''.join(f'<div>{title}<strong>{value}</strong></div>' for title,value in [
        ('Bot',a['bot'].upper()),('Place',f'{a["rank"]} / {a["field"]}'),
        ('Marked P&L',n(a['pnl'],True)),('Leader',n(a['leader'])),
        ('Gap to leader',n(gap(a))),('Best rival minus you',n(a['rival']-a['pnl'],True))])
    bars = ''.join(f'<label>{name}<strong>{a[k]} / {target}</strong>'
                   f'<progress value="{min(target,a[k])}" max="{target}"></progress></label>'
                   for k,name,target in TARGETS)
    history = []
    for r in reversed(rows):
        vals = [stamp(r),r['bot'],f'{r["rank"]}/{r["field"]}',n(r['pnl'],True),n(r['leader']),
                n(gap(r)),n(r['rival']),r['lots'],r['traders'],r['days'],r['verification'],r['note']]
        history.append('<tr>'+''.join('<td>'+escape(str(x))+'</td>' for x in vals)+'</tr>')
    headings = ''.join('<th scope="col">'+title+'</th>' for title in
        ['Observed · IST','Bot','Rank','P&L','Leader','Gap','Rival','Lots','Traders','Dates','Email','Notes'])
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Auction 6 · Monitoring snapshots</title>
<style>
*{{box-sizing:border-box}}body{{font:16px/1.5 system-ui;color:#14393b;background:#eef4f3;margin:0}}
main{{max-width:1200px;margin:auto;padding:3vw}}header,article,aside{{padding:1.4rem;border-radius:16px;margin:1rem 0}}
header{{background:#0a353b;color:white}}h1,h2{{margin:0 0 .7rem}}h1{{font-size:clamp(23px,4vw,36px)}}
section,nav{{display:flex;flex-wrap:wrap;gap:1rem}}section>*{{flex:1;min-width:135px}}
strong{{font-size:1.35rem;display:block}}progress{{width:100%;accent-color:#14736a}}
article{{background:white}}aside{{background:#fff1cb}}a{{color:#075e61}}.scroll{{overflow:auto}}
table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}
td,th{{white-space:nowrap;text-align:right;padding:10px;border-bottom:1px solid #dae6e4;font-size:14px}}
td:last-child{{white-space:pre-wrap;min-width:210px;overflow-wrap:anywhere;text-align:left}}
th{{background:#e1efec}}caption{{text-align:left;font-weight:bold;margin-bottom:.5rem}}
</style><main><nav><a href="https://priorslab.com/#/markets/auction-6">Live standings and eligibility</a>
<a href="https://priorslab.com/#/markets/script/players">Bot controls and runs</a>
<a href="https://priorslab.com/#/profile#college">University verification</a></nav>
{alert}<header>AUCTION 6 · PRIVATE SNAPSHOT · {stamp(a)} IST<h1>Championship progress</h1>
<section>{cards}</section><p>{trend}</p>
Simulated points · ₹10,000 per point. This offline view only changes when another observation is recorded.</header>
<article><h2>Trading qualification</h2><section>{bars}</section><p>{status}</p>
{phase}</article><aside>{verify} Prize eligibility is determined by Priors.</aside>
<article class="scroll" tabindex="0" aria-label="Scrollable observation table">
<table><caption>Observation history · newest first</caption><thead><tr>{headings}</tr></thead>
<tbody>{''.join(history)}</tbody></table></article></main></html>"""


def record(row, root=ROOT):
    folder = root/'observations'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder/(datetime.fromisoformat(row['at']).strftime('%Y%m%dT%H%M%S%f')+'.json')
    if target.exists():
        if json.loads(target.read_text()) != row:
            raise ValueError('This timestamp is already recorded. Use a fresh observation time.')
    else:
        with target.open('x', encoding='utf-8') as f:
            json.dump(row,f,ensure_ascii=False,indent=2)
    return refresh(root)


def refresh(root=ROOT):
    rows = [json.loads(path.read_text()) for path in sorted((root/'observations').glob('*.json'))]
    gaps = sorted((root/'missed').glob('*.json'))
    missed = json.loads(gaps[-1].read_text()) if gaps else None
    with NamedTemporaryFile('w', encoding='utf-8', dir=root, delete=False) as f:
        f.write(render(rows, missed))
    os.replace(f.name,root/'index.html')
    return root/'index.html'


def record_missed(note, root=ROOT):
    if not note.strip() or not any((root/'observations').glob('*.json')):
        raise ValueError('Provide a reason and a previous verified observation')
    now = datetime.now(IST)
    folder = root/'missed'
    folder.mkdir(exist_ok=True)
    with (folder/(now.strftime('%Y%m%dT%H%M%S%f')+'.json')).open('x', encoding='utf-8') as f:
        json.dump({'at':now.isoformat(), 'note':note}, f, ensure_ascii=False, indent=2)
    return refresh(root)


if __name__=='__main__':
    try:
        print(record(parse()))
    except (ValueError,OSError) as exc:
        raise SystemExit(str(exc))
