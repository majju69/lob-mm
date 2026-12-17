from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

RESULTS=Path(__file__).resolve().parents[2]/"results"


@dataclass
class Params:
    s0:float=100.0
    T:float=1.0
    sigma:float=2.0
    dt:float=0.005
    gamma:float=0.1
    k:float=1.5
    A:float=140.0


def spread(p,tau):
    return p.gamma*p.sigma**2*tau+(2/p.gamma)*np.log(1+p.gamma/p.k)


def simulate(p,strategy,n_paths=1000,seed=1,keep_path=False):
    rng=np.random.default_rng(seed)
    steps=round(p.T/p.dt)
    s=np.full(n_paths,p.s0)
    q=np.zeros(n_paths)
    cash=np.zeros(n_paths)
    sym_spread=spread(p,0.0)
    path={'t':[],'s':[],'r':[],"bid":[],"ask":[],'q':[]}
    for i in range(steps):
        tau=p.T-i*p.dt
        if strategy=="inventory":
            r=s-q*p.gamma*p.sigma**2*tau
            half=spread(p,tau)/2
        else:
            r=s
            half=sym_spread/2
        bid=r-half
        ask=r+half
        p_ask=np.minimum(1,p.A*np.exp(-p.k*(ask-s))*p.dt)
        p_bid=np.minimum(1,p.A*np.exp(-p.k*(s-bid))*p.dt)
        sold=rng.random(n_paths)<p_ask
        bought=rng.random(n_paths)<p_bid
        q+=bought.astype(float)-sold
        cash+=sold*ask-bought*bid
        if keep_path:
            for key,v in zip(path,(i*p.dt,s[0],r[0],bid[0],ask[0],q[0])):
                path[key].append(v)
        s=s+p.sigma*np.sqrt(p.dt)*np.where(rng.random(n_paths)<0.5,1.0,-1.0)
    pnl=cash+q*s
    return {"pnl":pnl,'q':q,"path":path}


def table(p,n_paths=1000,seed=1):
    rows=[]
    for strategy in ("inventory","symmetric"):
        r=simulate(p,strategy,n_paths,seed)
        rows.append((strategy,spread(p,0.0),r["pnl"].mean(),r["pnl"].std(),r['q'].mean(),r['q'].std()))
    return rows


def main():
    RESULTS.mkdir(exist_ok=True)
    print(f"{'gamma':>5} {'strategy':>9} {'spread':>6} {'profit':>7} {'std(P)':>6} {'final q':>7} {'std(q)':>6}")
    for g in (0.1,0.01,0.5):
        for name,spr,pm,ps,qm,qs in table(Params(gamma=g)):
            print(f"{g:>5} {name:>9} {spr:6.2f} {pm:7.2f} {ps:6.2f} {qm:7.2f} {qs:6.2f}")

    p=Params()
    inv=simulate(p,"inventory",seed=7,keep_path=True)
    sym=simulate(p,"symmetric",seed=1)
    fig,ax=plt.subplots(1,2,figsize=(11,4))
    path=inv["path"]
    ax[0].plot(path['t'],path['s'],label="mid s",color="black",lw=1)
    ax[0].plot(path['t'],path['r'],label="reservation r",color="tab:blue",lw=1)
    ax[0].plot(path['t'],path["ask"],label="ask",color="tab:red",lw=0.6,alpha=0.7)
    ax[0].plot(path['t'],path["bid"],label="bid",color="tab:green",lw=0.6,alpha=0.7)
    ax[0].set(title="One simulated path (γ = 0.1)",xlabel="time")
    ax[0].legend(fontsize=8)
    bins=np.linspace(-60,140,60)
    ax[1].hist(sym["pnl"],bins=bins,alpha=0.6,label="symmetric",color="tab:orange")
    ax[1].hist(inv["pnl"],bins=bins,alpha=0.6,label="inventory (A–S)",color="tab:blue")
    ax[1].set(title="Final profit over 1000 paths",xlabel="profit")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS/"as_simulation.png",dpi=150)
    print("saved",RESULTS/"as_simulation.png")


if __name__=="__main__":
    main()
