"""Offline policy. All numeric forecasts and marks below are synthetic."""
MU = [35,39,27,29,28,26,27,55,28,36,27,38]
PLAY = [.90] * 12
MED = [35,38,26,27,28,26,26,54,28,35,26,37]
LEAD = 4500
ASOF = 1797984000

def exit_pnl(me, book):
    total = me["cash"] - 50000
    for p in book["players"]:
        qty = get(me["positions"],str(p["id"]),0)
        if qty > 0:
            for level in p["bids"]:
                take = min(qty,level["size"])
                total = total + take * (level["price"] - 1)
                qty = qty - take
                if qty == 0:
                    break
            if qty > 0:
                return None
    return total

def value(p, book, rank):
    j = p["id"] - 1
    n = p["matches_left"]
    games = max(0, n - 1) * PLAY[j]
    if n > 0 and p["id"] not in book["out_tomorrow"]:
        games = games + 1
    mu = MU[j]
    if rank:
        mu = MED[j]
    return p["points"] + games * mu

def on_event(event, me, book, state):
    now = book["clock"]["now"]
    day = floor((now + 19800) / 86400)
    left = book["next_halt"] - now
    lots = me["lots"]
    cp = me["counterparties"]
    days = me["days"]
    done = lots >= 15 and cp >= 3 and days >= 2
    if get(state,"day",0) != day:
        state["day"] = day
        state["used"] = []
        state["base"] = lots
        state["started"] = now
        state["daily"] = me["pnl"]
    used = state["used"]
    peak = max(0, get(state,"peak",0), me["pnl"])
    state["peak"] = peak
    state["daily"] = max(state["daily"],me["pnl"])
    dd = state["daily"] - me["pnl"]
    log("lots traders days pnl", lots, cp, days, me["pnl"])
    for e in event["since"]:
        if e["type"] == "fill":
            k = str(e["player"])
            log("fill", k, e["side"], e["qty"], e["price"])
            if e["side"] == "buy" or e["side"] == "bought":
                state["in"+k] = [now,e["price"]]
                if k not in used:
                    append(used,k)
    if book["phase"] != "open" or left <= 0:
        return
    pos = me["positions"]
    if pos or me["orders"]:
        log("inventory",pos,"resting",len(me["orders"]))
    for order in me["orders"]:
        if not get(order,"script",True):
            log("Review manual order",order["player"])
            return
        key = "o" + str(order["player"])
        if not get(state,key,[]):
            state[key] = [order["side"],now,order["price"]]
    gross = 0
    for x in values(pos):
        if x < 0:
            log("Review short position")
            return
        gross = gross + x
    if done and gross == 0 and not me["orders"]:
        state["rank"] = 1
    rank = done and get(state,"rank",0) == 1
    if rank and peak - me["pnl"] >= 1500:
        state["stop"] = 1
    fresh = now >= ASOF and now - ASOF <= 14400
    if rank:
        log("rival age_minutes",LEAD,floor((now-ASOF)/60))
        if fresh and me["pnl"] <= LEAD + 100:
            state["lock"] = 0
        if fresh and me["pnl"] >= LEAD + 300 and not me["orders"]:
            executable = exit_pnl(me,book)
            if executable is not None and executable >= LEAD + 300:
                state["lock"] = 1
    stop = get(state,"stop",0) or get(state,"lock",0)
    behind = fresh and LEAD - me["pnl"] > 3000 and get(book["clock"],"closes_in_minutes",7000) <= 5040
    guard = me["pnl"] >= LEAD or (not fresh and gross >= 24)
    cutoff = 7200
    if get(book["clock"],"weekday","") == "Sun" and days >= 1:
        cutoff = 1200
    since = lots - state["base"]
    # Give passive orders time. Late in the day, cross only on value.
    pause = done or dd >= 60 or left <= cutoff or since >= 8
    if lots >= 15 and days < 2 and since > 0:
        pause = True
    if lots >= 15 and cp < 3 and days >= 2 and since < 8:
        pause = dd >= 60 or left <= cutoff
    teams = []
    ideas = []
    pending = 0
    budget = me["free"] - 15000
    held = 0
    for p in book["players"]:
        i = p["id"]
        k = str(i)
        q = get(pos,k,0)
        held = held + q * p["fair"]
        if q > 0:
            append(teams,p["team"])
            if k not in used:
                append(used,k)
        work = get(state,"o"+k,[])
        resting = []
        for o in me["orders"]:
            if o["player"] == i:
                append(resting,o["side"])
        lo = p["band"][0]
        hi = p["band"][1]
        fair = value(p,book,rank)
        ref = (fair + p["fair"]) / 2
        focus = value(p,book,True) > p["fair"] + 2
        if not rank and focus and now - state["started"] >= 1800:
            ref = max(ref,value(p,book,True) - 2)
        entry = get(state,"in"+k,[])
        if q > 0 and not entry:
            entry = [now,p["fair"]]
            state["in"+k] = entry
        if q > 0:
            for h in get(me,"holdings",[]):
                if h["player"] == i and h["lots"] > 0:
                    entry = [entry[0],h["avg"]]
                    state["in"+k] = entry
        if q == 0:
            state["in"+k] = []
        urgent = False
        if q > 0:
            urgent = dd >= 60 or left <= cutoff or now - entry[0] >= 7200
        if resting:
            if not work or len(resting) != 1 or resting[0] != work[0]:
                log("Review external order",i)
                return
            age = now - work[1]
            if work[0] == "buy":
                pending = pending + 1
                append(teams,p["team"])
                move = work[2] != p["bid"] or now - state["started"] >= 7200 or left < 18000
                stale = (age >= 300 and move) or work[2] > ref - 1 or pause
                if rank:
                    stale = age >= 60 or stop or guard or left <= 600 or work[2] > fair - 2
            else:
                stale = q < 1 or urgent
                if q > 0 and age >= 300:
                    stale = stale or not p["asks"] or work[2] != max(p["ask"],ceil(entry[1]+3))
                if rank:
                    stale = age >= 60
            if stale:
                paper_cancel_all(i)
            continue
        state["o"+k] = []
        if not p["bids"] or (not p["asks"] and q == 0):
            continue
        bid = p["bid"]
        ask = hi
        if p["asks"]:
            ask = p["ask"]
        if bid < lo or bid > hi:
            continue
        if rank:
            # Revalue using cumulative points and announced absences.
            # Build only on positive remaining value, never short.
            if q > 0 and (stop or bid >= fair + 4):
                paper_sell(i,bid,min(q,4))
                state["o"+k] = ["sell",now,bid]
            elif not stop and not guard and left > 600 and p["matches_left"] > 0 and p["asks"] and lo <= ask and ask <= hi and ask <= fair - 2 and p["fair"] >= ask - 20:
                if focus:
                    append(ideas,[fair-ask,i,ask,p["team"],min(16-q,p["cap"]-q,p["asks"][0]["size"])])
            continue
        if q > 0:
            price = max(ask,ceil(entry[1]+3))
            if urgent or price > hi or not p["asks"]:
                price = bid
                if now - entry[0] >= 8100 or left <= 600:
                    price = max(lo,bid-1)
            if price >= lo and price <= hi:
                paper_sell(i,price,1)
                state["o"+k] = ["sell",now,price]
        elif not pause and k not in used and p["cap"] >= 1 and p["matches_left"] > 0:
            if left <= 7200 and (ask - bid > 2 or ask > ref - 3):
                continue
            px = min(bid,floor(ref-2))
            if (ask <= ref - 8 and ask - bid == 1) or now - state["started"] >= 7200 or left < 18000:
                if ask <= ref - 1 and ask - bid <= 2:
                    px = ask
            if px >= bid - 1 and px >= lo and px <= hi:
                append(ideas,[ref-px,i,px,p["team"],1])
    if rank and me["orders"]:
        return
    room = min(4-gross-pending,4-len(used)-pending)
    if cp >= 3 and days >= 2 and left > 7200:
        room = min(room,ceil((15-lots-gross)/2)-pending)
    if rank:
        room = 36-gross
        if not fresh:
            room = 24-gross
        if behind:
            room = 48-gross
        budget = min(budget,10000-held,me["free"]-40000)
    sent = []
    for step in range(4):
        best = []
        for a in ideas:
            if a[4] > 0 and a[1] not in sent and (rank or a[3] not in teams):
                if not best or a[0] > best[0]:
                    best = a
        if not best or room < 1:
            break
        i = best[1]
        px = best[2]
        n = min(room,best[4],floor(budget/(px+2)),4)
        if rank:
            teamq = sum([get(pos,str(r["id"]),0) for r in book["players"] if r["team"] == best[3]])
            n = min(n,20-teamq)
        append(sent,i)
        if n > 0:
            paper_buy(i,px,n)
            state["o"+str(i)] = ["buy",now,px]
            append(teams,best[3])
            room = room - n
            budget = budget - n*(px+2)
            if rank:
                break
