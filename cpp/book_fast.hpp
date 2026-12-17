#pragma once
#include <algorithm>
#include <stdexcept>
#include <vector>

#include "itch.hpp"

constexpr uint32_t NIL=UINT32_MAX;

class IdMap
{
    static constexpr uint64_t EMPTY=UINT64_MAX;
    std::vector<uint64_t> keys_;
    std::vector<uint32_t> vals_;
    size_t mask_=0,size_=0;
    int shift_=0;

    size_t home(uint64_t k)const
    {
        return size_t((k*0x9E3779B97F4A7C15ull)>>shift_);
    }

    void rehash(size_t cap)
    {
        std::vector<uint64_t> old_keys=std::move(keys_);
        std::vector<uint32_t> old_vals=std::move(vals_);
        keys_.assign(cap,EMPTY);
        vals_.assign(cap,0);
        mask_=cap-1;
        shift_=64-__builtin_ctzll(cap);
        size_=0;
        for(size_t i=0;i<old_keys.size();++i)
        {
            if(old_keys[i]!=EMPTY)
            {
                insert(old_keys[i],old_vals[i]);
            }
        }
    }

public:
    IdMap()
    {
        rehash(1<<16);
    }

    void insert(uint64_t k,uint32_t v)
    {
        if(2*(size_+1)>keys_.size())
        {
            rehash(keys_.size()*2);
        }
        size_t i=home(k);
        while(keys_[i]!=EMPTY)
        {
            i=(i+1)&mask_;
        }
        keys_[i]=k;
        vals_[i]=v;
        ++size_;
    }

    uint32_t find(uint64_t k)const
    {
        for(size_t i=home(k);;i=(i+1)&mask_)
        {
            if(keys_[i]==k)
            {
                return vals_[i];
            }
            if(keys_[i]==EMPTY)
            {
                return NIL;
            }
        }
    }

    void erase(uint64_t k)
    {
        size_t i=home(k);
        while(keys_[i]!=k)
        {
            if(keys_[i]==EMPTY)
            {
                return;
            }
            i=(i+1)&mask_;
        }
        for(size_t j=(i+1)&mask_;keys_[j]!=EMPTY;j=(j+1)&mask_)
        {
            size_t h=home(keys_[j]);
            bool stays=i<=j?(i<h&&h<=j):(i<h||h<=j);
            if(!stays)
            {
                keys_[i]=keys_[j];
                vals_[i]=vals_[j];
                i=j;
            }
        }
        keys_[i]=EMPTY;
        --size_;
    }

    size_t size()const
    {
        return size_;
    }
};

class FastBook
{
    static constexpr uint32_t TICK=100;
    static constexpr uint32_t MAX_LEVELS=1u<<22;

    struct Order
    {
        uint64_t id;
        uint32_t qty;
        uint32_t level;
        uint32_t prev,next;
        char side;
    };
    struct Level
    {
        uint64_t total=0;
        uint32_t head=NIL,tail=NIL;
    };

    std::vector<Order> pool_;
    std::vector<uint32_t> free_;
    std::vector<Level> bids_,asks_;
    int64_t best_bid_=-1,best_ask_=-1;
    IdMap ids_;

    static uint32_t index(uint32_t px)
    {
        if(px%TICK||px/TICK>=MAX_LEVELS)
        {
            throw std::runtime_error("price not on the $0.01 grid");
        }
        return px/TICK;
    }

    Resting take(uint32_t o,uint32_t qty)
    {
        Order &O=pool_[o];
        std::vector<Level> &side=O.side=='B'?bids_:asks_;
        Level &L=side[O.level];
        Resting r{O.side,O.level*TICK};
        qty=std::min(qty,O.qty);
        O.qty-=qty;
        L.total-=qty;
        if(O.qty==0)
        {
            if(O.prev!=NIL)
            {
                pool_[O.prev].next=O.next;
            }
            else
            {
                L.head=O.next;
            }
            if(O.next!=NIL)
            {
                pool_[O.next].prev=O.prev;
            }
            else
            {
                L.tail=O.prev;
            }
            ids_.erase(O.id);
            free_.push_back(o);
            if(L.head==NIL)
            {
                if(O.side=='B'&&O.level==best_bid_)
                {
                    while(best_bid_>=0&&bids_[best_bid_].head==NIL)
                    {
                        --best_bid_;
                    }
                }
                if(O.side=='S'&&O.level==best_ask_)
                {
                    while(best_ask_<int64_t(asks_.size())&&asks_[best_ask_].head==NIL)
                    {
                        ++best_ask_;
                    }
                    if(best_ask_==int64_t(asks_.size()))
                    {
                        best_ask_=-1;
                    }
                }
            }
        }
        return r;
    }

public:
    FastBook()
    {
        pool_.reserve(1<<16);
    }

    void add(uint64_t id,char side,uint32_t px,uint32_t qty)
    {
        uint32_t li=index(px);
        std::vector<Level> &levels=side=='B'?bids_:asks_;
        if(li>=levels.size())
        {
            levels.resize(li+1);
        }
        Level &L=levels[li];
        uint32_t o;
        if(!free_.empty())
        {
            o=free_.back();
            free_.pop_back();
        }
        else
        {
            o=uint32_t(pool_.size());
            pool_.emplace_back();
        }
        pool_[o]={id,qty,li,L.tail,NIL,side};
        if(L.tail!=NIL)
        {
            pool_[L.tail].next=o;
        }
        else
        {
            L.head=o;
        }
        L.tail=o;
        L.total+=qty;
        ids_.insert(id,o);
        if(side=='B'&&int64_t(li)>best_bid_)
        {
            best_bid_=li;
        }
        if(side=='S'&&(best_ask_<0||int64_t(li)<best_ask_))
        {
            best_ask_=li;
        }
    }

    Resting reduce(uint64_t id,uint32_t qty)
    {
        uint32_t o=ids_.find(id);
        if(o==NIL)
        {
            return {};
        }
        return take(o,qty);
    }

    void replace(uint64_t old_id,uint64_t new_id,uint32_t px,uint32_t qty)
    {
        Resting r=reduce(old_id,UINT32_MAX);
        if(r.side)
        {
            add(new_id,r.side,px,qty);
        }
    }

    void limit(uint64_t id,char side,uint32_t px,uint32_t qty,std::vector<Fill> &fills)
    {
        if(side=='B')
        {
            while(qty>0&&best_ask_>=0&&best_ask_*TICK<=px)
            {
                uint32_t o=asks_[best_ask_].head;
                uint32_t q=std::min(qty,pool_[o].qty);
                fills.push_back({id,pool_[o].id,uint32_t(best_ask_*TICK),q});
                qty-=q;
                take(o,q);
            }
        }
        else
        {
            while(qty>0&&best_bid_>=0&&best_bid_*TICK>=px)
            {
                uint32_t o=bids_[best_bid_].head;
                uint32_t q=std::min(qty,pool_[o].qty);
                fills.push_back({id,pool_[o].id,uint32_t(best_bid_*TICK),q});
                qty-=q;
                take(o,q);
            }
        }
        if(qty)
        {
            add(id,side,px,qty);
        }
    }

    Top top()const
    {
        Top t;
        if(best_bid_>=0)
        {
            t.bid=uint32_t(best_bid_*TICK);
            t.bid_size=bids_[best_bid_].total;
        }
        if(best_ask_>=0)
        {
            t.ask=uint32_t(best_ask_*TICK);
            t.ask_size=asks_[best_ask_].total;
        }
        return t;
    }

    size_t size()const
    {
        return ids_.size();
    }
};

