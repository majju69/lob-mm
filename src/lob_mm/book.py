import heapq
from collections import deque


class RefBook:

    def __init__(self):
        self.orders={}
        self.levels={'B':{},'S':{}}
        self.totals={'B':{},'S':{}}
        self.heaps={'B':[],'S':[]}

    def add(self,oid,side,px,qty):
        if px not in self.levels[side]:
            self.levels[side][px]=deque()
            self.totals[side][px]=0
            if side=='B':
                heapq.heappush(self.heaps[side],-px)
            else:
                heapq.heappush(self.heaps[side],px)
        self.levels[side][px].append(oid)
        self.totals[side][px]+=qty
        self.orders[oid]=[side,px,qty]

    def reduce(self,oid,qty):
        if oid not in self.orders:
            return None
        o=self.orders[oid]
        side=o[0]
        px=o[1]
        qty=min(qty,o[2])
        o[2]-=qty
        self.totals[side][px]-=qty
        if o[2]==0:
            del self.orders[oid]
            self.levels[side][px].remove(oid)
            if not self.levels[side][px]:
                del self.levels[side][px]
                del self.totals[side][px]
        return side,px

    def replace(self,old,new,px,qty):
        r=self.reduce(old,1<<32)
        if r:
            self.add(new,r[0],px,qty)

    def limit(self,oid,side,px,qty):
        fills=[]
        if side=='B':
            other='S'
        else:
            other='B'
        while qty>0:
            best=self.best(other)
            if best is None or (side=='B' and best>px) or (side=='S' and best<px):
                break
            maker=self.levels[other][best][0]
            q=min(qty,self.orders[maker][2])
            fills.append((oid,maker,best,q))
            qty-=q
            self.reduce(maker,q)
        if qty:
            self.add(oid,side,px,qty)
        return fills

    def best(self,side):
        h=self.heaps[side]
        while h:
            if side=='B':
                px=-h[0]
            else:
                px=h[0]
            if px in self.levels[side]:
                return px
            heapq.heappop(h)
        return None

    def top(self):
        b=self.best('B')
        a=self.best('S')
        bid=0
        bid_size=0
        ask=0
        ask_size=0
        if b:
            bid=b
            bid_size=self.totals['B'][b]
        if a:
            ask=a
            ask_size=self.totals['S'][a]
        return bid,bid_size,ask,ask_size
