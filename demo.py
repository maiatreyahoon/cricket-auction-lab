"""Generate fictional league data and a paper market, refusing to replace inputs."""
import csv
import random
from pathlib import Path

base = Path(__file__).resolve().parent / "championship"
data = base / "data"
fixture = base / "preview/fixture.csv"
rng = random.Random(613)
if fixture.exists() or (data.exists() and any(data.iterdir())):
    raise SystemExit("Inputs already exist. Use a fresh checkout for the demo.")
data.mkdir(exist_ok=True)
fixture.parent.mkdir(exist_ok=True)
(base / "results").mkdir(exist_ok=True)

def write(path, fields, rows):
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields.split())
        writer.writerows(rows)

players, history, market, quotes, examples, tape = [], [], [], [], [], []
for i in range(1, 13):
    team = "ABCD"[(i-1)//3]
    name = f"Demo {i:02}"
    role = "Batter"
    players.append([i, name, team, team, role])
    bid = {1:156, 8:232}.get(i, 149)
    desk = bid+1
    low, high, cap = (7*desk+9)//10, 13*desk//10, 10000//desk
    bids, asks = f"{bid}:40", f"{bid+1}:40"
    market.append([i,name,team,role,desk/5,1,0,desk,low,high,cap,bids,asks])
    quotes.append([i,bids,asks])
    examples.append([i,team,desk,cap,low,high,desk,bid,40,bid+1,40,0])
    for year in range(2024,2027):
        for j in range(14):
            date = f"{year}-04-{j+1:02}"
            played = int(rng.random() < .94)
            mean = {2:40,8:61,10:39,12:41}.get(i,24)
            runs = max(0,round(rng.gauss(mean,14)))*played
            points = runs+8*(runs>=50)+8*(runs>=100)
            history.append([year,"League",date,i,name,team,"XYZ"[j%3],["Home","Away"][j%2],played,runs,0,0,points])
    for j in range(44):
        close = desk+rng.randint(-3,3)
        tape.append(["bar",1797984000+900*j,i,desk,max(desk,close)+2,min(desk,close)-2,close])

write(fixture,"id team desk cap low high ridge bid bq ask aq target",examples)
write(data/"players.csv","id name team team_code role",players)
write(data/"snapshot.csv","id name team role per_match plays out desk low high cap bids asks",market)
write(data/"book.csv","id bids asks",quotes)
write(data/"day-02.csv","kind time player_id open high low close",sorted(tape))
write(data/"history.csv","season competition date player_id player team opponent venue played runs wickets catches points",history)
with (data/"standings.txt").open("x") as stream:
    for j in range(50):
        print(4500-80*j,file=stream)
