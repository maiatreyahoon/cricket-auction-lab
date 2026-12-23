# Offline decisions. No network, order API, or account mutations.
from math import floor, ceil

def eligible(lots, days, traders, registered, university_verified):
    return bool(registered and university_verified and lots >= 15 and days >= 2 and traders >= 3)

def goal(lots, days, traders):
    """Number of *new* one-lot entries to allow at the start of this IST date.
    Stop adding risk when the lot, participant and day targets are met.
    """
    if lots >= 15 and days >= 2 and traders >= 3:
        return 0
    if days == 0:
        return 4
    return min(4, max(ceil((15-lots)/2), 3-traders, int(days < 2)))

def plan(marks, reference, band, positions, used, cap, slot, to_halt,
         drawdown, free, tick=1, hold=4, cushion=2, reduce=2, spread=3):
    """Prior-bar prices, integer quarter-hour clock. Plan one interval at a time.
    positions maps player numbers to (entry slot, price). No short positions.
    Orders expire each interval. Existing exposure always has priority.
    """
    reductions, bids = [], []
    halted = drawdown >= 60
    for i,cl in marks.items():
        lo,hi = band[i]
        if i in positions:
            k,buy=positions[i]
            urgent=slot-k>hold or to_halt<=60 or halted
            price=max(lo,cl-reduce) if urgent else max(cl+tick,buy+spread)
            if lo<=price<=hi:
                reductions.append((i,-1,price,urgent))
        elif (i not in used and to_halt>120 and not halted):
            px=min(cl-tick,floor(reference[i]-cushion))
            if lo<=px<=hi and cl-px<=tick+1:
                bids.append((px-reference[i],i,px))
    room=max(0,min(4-len(positions),cap-len(used)))
    orders=list(reductions)
    for _,i,px in sorted(bids)[:room]:
        if free-px-2>=15000:
            orders.append((i,1,px,False))
            free-=px+2
    return orders

def rank_gate(lots, days, traders, verified, registered, flat, open_orders,
              fresh, drawdown, minutes_to_halt, phase):
    return (eligible(lots, days, traders, registered, verified) and flat and
            not open_orders and fresh and drawdown<1500 and minutes_to_halt>10 and phase=='open')
