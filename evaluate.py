"""Offline simulator for independently downloaded spot archives (not Solana data)."""
import argparse,csv,gzip,json,statistics,zipfile
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
from main import Bot, ASSETS, STEP_MS as STEP
S = 10**12

def monthly(directory):
    bars = {}
    for asset in ("BTC",*ASSETS):
        data = {}
        for path in sorted(Path(directory).glob(f"{asset}-*.zip")):
            with zipfile.ZipFile(path) as z:
                with z.open(z.namelist()[0]) as f:
                    for row in csv.reader(x.decode() for x in f):
                        t = int(row[0]); t = t//1000 if t>10**14 else t
                        data[t+STEP]=(Decimal(row[1]),Decimal(row[4]))
        bars[asset] = data
    return quote(bars)

def practice(directory):
    bars = {}
    for a in ("BTC",*ASSETS):
        with gzip.open(Path(directory)/"candles"/f"{a}.ndjson.gz","rt") as f:
            records = list(map(json.loads,f))
            bars[a] = {int(r["t"]):(int(r["o"]),int(r["c"])) for r in records}
    return quote(bars)

def quote(bars):
    return [(t,[(a,int(bars[a][t][0]*S//bo),int(bars[a][t][1]*S//bc))
                for a in ASSETS if t in bars[a]]) for t,(bo,bc) in sorted(bars["BTC"].items())]

def run(window, agent):
    cash=peak=wn=wd=S
    qty={a:0 for a in ASSETS}
    last={a:0 for a in ASSETS}
    pending=[]
    ntrade=reject=0
    def equity():
        return cash+sum(qty[a]*last[a]//S for a in ASSETS)
    def mark(e):
        nonlocal peak,wn,wd
        peak=max(peak,e)
        if e*wd<wn*peak: wn,wd=e,peak
    for i,(t, candles) in enumerate(window):
        opens={a:o for a,o,c in candles}
        for a,buy,q in pending:
            if a not in opens:
                reject+=1
                continue
            o=opens[a]
            if buy:
                lots=(q*9970//10000)*S//o
                if not lots:
                    reject+=1
                    continue
                cash-=q
                qty[a]+=lots
            else:
                cash+=(q*o//S)*9970//10000
                qty[a]-=q
            ntrade+=1
        pending=[]
        waiting=0
        for a,o,c in candles:
            last[a]=c
            d=agent.decide(a,t,o,c)
            if d["action"]=="hold": continue
            if i+1==len(window):
                reject+=1; continue
            amt=equity()*d["pct"]//100
            if d["action"]=="buy":
                if amt>cash-waiting:
                    reject+=1; continue
                waiting+=amt
                pending.append((a,True,amt))
            else:
                q=min(qty[a],amt*S//c)
                if not q:
                    reject+=1; continue
                pending.append((a,False,q))
        mark(equity())
    final=cash+sum((qty[a]*last[a]//S)*9970//10000 for a in ASSETS)
    mark(final)
    return final*wn//wd, final, (wd-wn)*10**6//wd, ntrade, reject

def blocks(candles,start,end):
    start,end=[int(datetime.fromisoformat(x).replace(tzinfo=timezone.utc).timestamp()*1000) for x in (start,end)]
    for anchor in range(start,end-288*STEP+1,288*STEP):
        block=[(t,c) for t,c in candles if anchor<t<=anchor+288*STEP]
        if len(block)==288 and all(t==anchor+(i+1)*STEP and len(c)==3 for i,(t,c) in enumerate(block)):
            yield block

def metrics(rows):
    scores=[r[0]/S for r in rows]
    return dict(mean=statistics.mean(scores), median=statistics.median(scores),
                min=min(scores), max=max(scores), above_cash=sum(x>1 for x in scores),
                traded=sum(r[3]>0 for r in rows), n=len(rows), rejected=sum(r[4] for r in rows))

def score_windows(windows,factory):
    return metrics([run(w,factory()) for w in windows])

def main():
    p=argparse.ArgumentParser()
    p.add_argument("data")
    p.add_argument("--practice")
    p.add_argument("--previous",help="path to an original main.py extracted from Git")
    args=p.parse_args()
    candles=monthly(args.data)
    training=list(blocks(candles,"2026-07-01","2026-10-01"))
    testing=list(blocks(candles,"2026-10-01","2026-12-01"))
    candidates=[("risk-adjusted",Bot)]
    if args.previous:
        import ast, types
        path = Path(args.previous)
        tree = ast.parse(path.read_text(), filename=str(path))
        # Previous revision ended in a bare main() call; suppress that call
        # when importing it as a comparator, without rewriting the source.
        if (tree.body and isinstance(tree.body[-1],ast.Expr) and
                isinstance(tree.body[-1].value,ast.Call) and
                isinstance(tree.body[-1].value.func,ast.Name) and
                tree.body[-1].value.func.id=="main"):
            tree.body.pop()
        old = types.ModuleType("previous")
        exec(compile(tree,str(path),"exec"),old.__dict__)
        candidates.append(("original",old.Bot))
    for name,factory in candidates:
        print(name, "development",score_windows(training,factory))
        print(name, "holdout",score_windows(testing,factory))
        if args.practice:
            print(name,"practice (independent replay)",run(practice(args.practice),factory()))
if __name__=="__main__":
    main()
