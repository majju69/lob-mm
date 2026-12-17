import random
import struct
from pathlib import Path

import pytest

from lob_mm.events import cpp_events,cpp_script,python_events,python_script
from lob_mm.itch import decode

DATA=Path(__file__).resolve().parents[1]/"data"


def all_three(commands):
    m=cpp_script(commands,"map")
    f=cpp_script(commands,"fast")
    p=python_script(commands)
    assert m==p
    assert f==p
    return p


def test_decode_add_order():
    ts=(9*3600+30*60)*10**9
    msg=struct.pack(">cHH6sQcI8sI",b'A',7451,0,ts.to_bytes(6),42,b'B',300,b"SPY     ",3214500)
    assert len(msg)==36
    assert decode(msg)==('A',ts,42,0,'B',300,3214500)


def test_price_time_priority():
    out=all_three([
        "L 1 S 1000000 100",
        "L 2 S 1000000 50",
        "L 3 S 1000100 70",
        "L 4 B 1000100 200",
    ])
    assert out==[
        "Q 1 0 0 1000000 100",
        "Q 2 0 0 1000000 150",
        "F 4 1 1000000 100",
        "F 4 2 1000000 50",
        "F 4 3 1000100 50",
        "Q 4 0 0 1000100 20",
    ]


def test_buy_that_does_not_cross_rests():
    out=all_three(["L 1 S 1000100 10","L 2 B 1000000 5"])
    assert out==["Q 1 0 0 1000100 10","Q 2 1000000 5 1000100 10"]


def test_cancel_and_replace():
    out=all_three([
        "L 1 B 1000000 100",
        "L 2 B 1000000 100",
        "X 1 40",
        "U 1 9 1000000 60",
        "L 3 S 1000000 150",
        "D 9",
    ])
    assert "F 3 2 1000000 100" in out and "F 3 9 1000000 50" in out
    assert out.index("F 3 2 1000000 100")<out.index("F 3 9 1000000 50")
    assert out[-1]=="Q 6 0 0 0 0"


@pytest.mark.parametrize("seed",range(20))
def test_random_scripts_agree(seed):
    rng=random.Random(seed)
    live=[]
    next_id=1
    cmds=[]
    for _ in range(3000):
        r=rng.random()
        if live and r<0.25:
            cmds.append(f"D {live.pop(rng.randrange(len(live)))}")
        elif live and r<0.35:
            cmds.append(f"X {rng.choice(live)} {rng.randint(1,300)}")
        elif live and r<0.45:
            old=live.pop(rng.randrange(len(live)))
            cmds.append(f"U {old} {next_id} {1000000+100*rng.randint(-8,8)} {rng.randint(1,300)}")
            live.append(next_id)
            next_id+=1
        else:
            side=rng.choice("BS")
            cmds.append(f"L {next_id} {side} {1000000+100*rng.randint(-8,8)} {rng.randint(1,300)}")
            live.append(next_id)
            next_id+=1
    out=all_three(cmds)
    traded=False
    for line in out:
        if line.startswith('F'):
            traded=True
    assert traded


def test_many_resting_orders():
    cmds=[]
    for i in range(1,70001):
        cmds.append(f"L {i} B {1000000-100*(i%50)} {1+i%7}")
    for i in range(1,70001,2):
        cmds.append(f"D {i}")
    out=all_three(cmds)
    assert out[-1]=="Q 70000 1000000 5600 0 0"


def test_fixture_cross_check():
    path=DATA/"fixture.itch"
    p=python_events(path)
    assert cpp_events(path,"map")==p
    assert cpp_events(path,"fast")==p
    traded=False
    for line in p:
        if line.startswith('T'):
            traded=True
    assert traded


@pytest.mark.skipif(not (DATA/"SPY.itch").exists(),reason="run the download + extract step first")
def test_full_day_cross_check():
    path=DATA/"SPY.itch"
    m=cpp_events(path,"map")
    f=cpp_events(path,"fast")
    assert m==f
    assert m==python_events(path)
    for line in m:
        f=line.split()
        if f[0]=='Q' and int(f[2]) and int(f[4]):
            assert int(f[2])<int(f[4]),line
