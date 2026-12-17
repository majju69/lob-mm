import struct
from pathlib import Path

ADD=struct.Struct(">cHH6sQcI8sI")
EXEC=struct.Struct(">cHH6sQIQ")
EXEC_PX=struct.Struct(">cHH6sQIQcI")
CANCEL=struct.Struct(">cHH6sQI")
DELETE=struct.Struct(">cHH6sQ")
REPLACE=struct.Struct(">cHH6sQQII")


def decode(m):
    t=chr(m[0])
    if t in "AF":
        _,_,_,ts,ref,side,qty,_,px=ADD.unpack_from(m)
        return t,int.from_bytes(ts),ref,0,side.decode(),qty,px
    if t=='E':
        _,_,_,ts,ref,qty,_=EXEC.unpack_from(m)
        return t,int.from_bytes(ts),ref,0,"",qty,0
    if t=='C':
        _,_,_,ts,ref,qty,_,_,px=EXEC_PX.unpack_from(m)
        return t,int.from_bytes(ts),ref,0,"",qty,px
    if t=='X':
        _,_,_,ts,ref,qty=CANCEL.unpack_from(m)
        return t,int.from_bytes(ts),ref,0,"",qty,0
    if t=='D':
        _,_,_,ts,ref=DELETE.unpack_from(m)
        return t,int.from_bytes(ts),ref,0,"",0,0
    if t=='U':
        _,_,_,ts,ref,new_ref,qty,px=REPLACE.unpack_from(m)
        return t,int.from_bytes(ts),ref,new_ref,"",qty,px
    return None


def read_messages(path,limit=None):
    data=Path(path).read_bytes()
    pos=0
    n=0
    while pos+2<=len(data) and (limit is None or n<limit):
        length=int.from_bytes(data[pos:pos+2])
        msg=decode(data[pos+2:pos+2+length])
        pos+=2+length
        if msg is not None:
            n+=1
            yield msg


def first_messages_raw(path,count):
    data=Path(path).read_bytes()
    pos=0
    for _ in range(count):
        if pos+2>len(data):
            break
        pos+=2+int.from_bytes(data[pos:pos+2])
    return data[:pos]
