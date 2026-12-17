import subprocess
import sys
from pathlib import Path

import numpy as np

from lob_mm.book import RefBook
from lob_mm.itch import read_messages

ROOT=Path(__file__).resolve().parents[2]
REPLAY=ROOT/"build"/"replay"


def python_events(path,limit=None):
    book=RefBook()
    last=(0,0,0,0)
    out=[]
    for t,ts,ref,new_ref,side,qty,px in read_messages(path,limit):
        if t in "AF":
            book.add(ref,side,px,qty)
        elif t in "EC":
            r=book.reduce(ref,qty)
            if r:
                if t=='C':
                    price=px
                else:
                    price=r[1]
                out.append(f"T {ts} {r[0]} {price} {qty}")
        elif t=='X':
            book.reduce(ref,qty)
        elif t=='D':
            book.reduce(ref,1<<32)
        elif t=='U':
            book.replace(ref,new_ref,px,qty)
        top=book.top()
        if top!=last:
            out.append(f"Q {ts} {top[0]} {top[1]} {top[2]} {top[3]}")
            last=top
    return out


def cpp_events(path,book="fast"):
    if not REPLAY.exists():
        raise FileNotFoundError(f"{REPLAY} not found: run `make` first")
    res=subprocess.run([str(REPLAY),book,str(path)],capture_output=True,text=True,check=True,timeout=120)
    return res.stdout.splitlines()


def cpp_script(commands,book="fast"):
    res=subprocess.run([str(REPLAY),book,'-'],input='\n'.join(commands)+'\n',capture_output=True,text=True,check=True,timeout=120)
    return res.stdout.splitlines()


def load_events(path,book="fast"):
    quotes=[]
    trades=[]
    for line in cpp_events(path,book):
        f=line.split()
        if f[0]=='Q':
            quotes.append((int(f[1]),int(f[2]),int(f[3]),int(f[4]),int(f[5])))
        else:
            trades.append((int(f[1]),f[2]=='B',int(f[3]),int(f[4])))
    q=np.array(quotes,dtype=[("ts","i8"),("bid","i8"),("bid_size","i8"),("ask","i8"),("ask_size","i8")])
    t=np.array(trades,dtype=[("ts","i8"),("buy_side",'?'),("px","i8"),("qty","i8")])
    return q,t


def python_script(commands):
    book=RefBook()
    last=(0,0,0,0)
    out=[]
    step=0
    for line in commands:
        step+=1
        cmd,*a=line.split()
        if cmd=='L':
            for taker,maker,px,qty in book.limit(int(a[0]),a[1],int(a[2]),int(a[3])):
                out.append(f"F {taker} {maker} {px} {qty}")
        elif cmd=='X':
            book.reduce(int(a[0]),int(a[1]))
        elif cmd=='D':
            book.reduce(int(a[0]),1<<32)
        elif cmd=='U':
            book.replace(int(a[0]),int(a[1]),int(a[2]),int(a[3]))
        top=book.top()
        if top!=last:
            out.append(f"Q {step} {top[0]} {top[1]} {top[2]} {top[3]}")
            last=top
    return out


if __name__=="__main__":
    print('\n'.join(python_events(sys.argv[1])))
