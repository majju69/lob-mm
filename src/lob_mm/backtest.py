import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from lob_mm.events import ROOT,load_events

OPEN=34_200
START=36_000
CLOSE=57_600
LOT=100
RESULTS=ROOT/"results"


def mid_per_second(quotes,seconds):
    ok=quotes[(quotes["bid"]>0)&(quotes["ask"]>0)]
    i=np.searchsorted(ok["ts"],seconds*1_000_000_000,side="right")-1
    return ok["bid"][i]/1e4,ok["ask"][i]/1e4


def calibrate(quotes,trades):
    sec=np.arange(OPEN,START)
    bid,ask=mid_per_second(quotes,sec)
    sigma=np.diff((bid+ask)/2).std()
    t=trades[(trades["ts"]>=OPEN*1e9)&(trades["ts"]<START*1e9)]
    b,a=mid_per_second(quotes,t["ts"]//1_000_000_000)
    dist=np.abs(t["px"]/1e4-(b+a)/2)
    deltas=np.array([0.005,0.01,0.015,0.02,0.025,0.03])
    counts=[]
    for d in deltas:
        counts.append((dist>=d-1e-9).sum())
    lam=np.array(counts)/(2*len(sec))
    use=lam>0
    slope,intercept=np.polyfit(deltas[use],np.log(lam[use]),1)
    return {"sigma":sigma,'k':-slope,'A':float(np.exp(intercept)),"deltas":deltas,"lam":lam}


def run(quotes,trades,cal,gamma,strict=False,markout=60):
    sec=np.arange(START,CLOSE+markout)
    best_bid,best_ask=mid_per_second(quotes,sec)
    mid=(best_bid+best_ask)/2
    n=CLOSE-START
    t=trades[(trades["ts"]>=START*1e9)&(trades["ts"]<CLOSE*1e9)]
    first=np.searchsorted(t["ts"]//1_000_000_000,sec[:n])
    first=np.append(first,len(t))
    s2=cal["sigma"]**2
    k=cal['k']
    inv=0
    cash=0.0
    fills=[]
    inv_path=np.zeros(n)
    pnl_path=np.zeros(n)
    for i in range(n):
        tau=CLOSE-sec[i]
        q=inv/LOT
        if gamma>0:
            r=mid[i]-q*gamma*s2*tau
            half=gamma*s2*tau/2+np.log(1+gamma/k)/gamma
        else:
            r=mid[i]
            half=1/k
        bid=min(np.floor((r-half)*100+1e-9)/100,best_ask[i]-0.01)
        ask=max(np.ceil((r+half)*100-1e-9)/100,best_bid[i]+0.01)
        for j in range(first[i],first[i+1]):
            px=t["px"][j]/1e4
            size=min(int(t["qty"][j]),LOT)
            if t["buy_side"][j]:
                if bid>px+1e-9 or (not strict and abs(bid-px)<1e-9):
                    inv+=size
                    cash-=size*bid
                    fills.append((i,1,bid,size))
            elif ask<px-1e-9 or (not strict and abs(ask-px)<1e-9):
                inv-=size
                cash+=size*ask
                fills.append((i,-1,ask,size))
        inv_path[i]=inv
        pnl_path[i]=cash+inv*mid[i]
    f=np.array(fills,dtype=float).reshape(-1,4)
    i=f[:,0].astype(int)
    sign=f[:,1]
    px=f[:,2]
    size=f[:,3]
    if len(f):
        edge=100*np.average(sign*(mid[i]-px),weights=size)
        mark=100*np.average(sign*(mid[i+markout]-px),weights=size)
    else:
        edge=0.0
        mark=0.0
    minute_pnl=np.diff(pnl_path[::60])
    return {"gamma":gamma,"pnl":pnl_path[-1],"fills":len(f),"shares":int(size.sum()),
            "edge":edge,"markout":mark,"max_inv":np.abs(inv_path).max(),"inv_std":inv_path.std(),
            "pnl_min_std":minute_pnl.std(),"inv_path":inv_path,"pnl_path":pnl_path,"sec":sec[:n]}


def main(itch=ROOT/"data"/"SPY.itch"):
    quotes,trades=load_events(itch)
    cal=calibrate(quotes,trades)
    print(f"calibration on 9:30-10:00: sigma = {cal['sigma']:.4f} $/sqrt(s), k = {cal['k']:.1f} 1/$, A = {cal['A']:.3f} /s")
    for d,l in zip(cal["deltas"],cal["lam"]):
        print(f"  lambda({d:.3f}) = {l:.4f} per second per side")
    RESULTS.mkdir(exist_ok=True)
    rows=[]
    print(f"\n{'queue':>10} {'gamma':>6} {'pnl $':>8} {'fills':>6} {'shares':>7} {'edge c':>6} {'60s mk c':>8}"
          f" {'max|q|':>7} {'std(q)':>7} {'std 1m pnl':>10}")
    for strict in (False,True):
        for g in (0.0,0.001,0.005,0.02):
            r=run(quotes,trades,cal,g,strict)
            rows.append((strict,r))
            if strict:
                queue="strict"
            else:
                queue="optimistic"
            print(f"{queue:>10} {g:>6} {r['pnl']:8.2f} {r['fills']:6d} {r['shares']:7d}"
                  f" {r['edge']:6.2f} {r['markout']:8.2f} {r['max_inv']:7.0f} {r['inv_std']:7.1f} {r['pnl_min_std']:10.2f}")

    fig,ax=plt.subplots(2,1,figsize=(10,6),sharex=True)
    for strict,r in rows:
        if not strict and r["gamma"] in (0.0,0.005):
            if r["gamma"]==0:
                label="symmetric"
            else:
                label=f"A–S, γ = {r['gamma']}"
            hours=r["sec"]/3600
            ax[0].plot(hours,r["inv_path"],label=label,lw=0.8)
            ax[1].plot(hours,r["pnl_path"],label=label,lw=0.8)
    ax[0].set(ylabel="inventory (shares)",title="SPY on Nasdaq BX, 30 Dec 2019 (optimistic queue)")
    ax[1].set(ylabel="P&L ($, marked to mid)",xlabel="hour of day")
    ax[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS/"backtest_spy.png",dpi=150)
    print("saved",RESULTS/"backtest_spy.png")


if __name__=="__main__":
    if len(sys.argv)>1:
        main(Path(sys.argv[1]))
    else:
        main()
