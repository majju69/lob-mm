#pragma once
#include <algorithm>
#include <functional>
#include <map>
#include <unordered_map>
#include <vector>

#include "itch.hpp"

class MapBook
{
    struct Level;
    struct Order
    {
        uint64_t id;
        uint32_t qty;
        Level *lvl;
        Order *prev=nullptr;
        Order *next=nullptr;
    };
    struct Level
    {
        uint32_t px=0;
        char side=0;
        uint64_t total=0;
        Order *head=nullptr;
        Order *tail=nullptr;
    };

    std::map<uint32_t,Level,std::greater<uint32_t>> bids_;
    std::map<uint32_t,Level> asks_;
    std::unordered_map<uint64_t,Order*> orders_;

    template<class Map,class Crosses>
    uint32_t sweep(Map &book,uint64_t taker,uint32_t qty,Crosses crosses,std::vector<Fill> &fills)
    {
        while(qty>0&&!book.empty()&&crosses(book.begin()->first))
        {
            Level &L=book.begin()->second;
            Order *o=L.head;
            uint32_t q=std::min(qty,o->qty);
            fills.push_back({taker,o->id,L.px,q});
            qty-=q;
            reduce(o->id,q);
        }
        return qty;
    }

public:
    MapBook()=default;
    MapBook(const MapBook&)=delete;
    MapBook& operator=(const MapBook&)=delete;
    ~MapBook()
    {
        for(auto &[id,o]:orders_)
        {
            delete o;
        }
    }

    void add(uint64_t id,char side,uint32_t px,uint32_t qty)
    {
        Level &L=side=='B'?bids_[px]:asks_[px];
        if(!L.head)
        {
            L.px=px;
            L.side=side;
        }
        Order *o=new Order{id,qty,&L};
        o->prev=L.tail;
        if(L.tail)
        {
            L.tail->next=o;
        }
        else
        {
            L.head=o;
        }
        L.tail=o;
        L.total+=qty;
        orders_[id]=o;
    }

    Resting reduce(uint64_t id,uint32_t qty)
    {
        auto it=orders_.find(id);
        if(it==orders_.end())
        {
            return {};
        }
        Order *o=it->second;
        Level *L=o->lvl;
        Resting r{L->side,L->px};
        qty=std::min(qty,o->qty);
        o->qty-=qty;
        L->total-=qty;
        if(o->qty==0)
        {
            if(o->prev)
            {
                o->prev->next=o->next;
            }
            else
            {
                L->head=o->next;
            }
            if(o->next)
            {
                o->next->prev=o->prev;
            }
            else
            {
                L->tail=o->prev;
            }
            orders_.erase(it);
            delete o;
            if(!L->head)
            {
                if(r.side=='B')
                {
                    bids_.erase(r.px);
                }
                else
                {
                    asks_.erase(r.px);
                }
            }
        }
        return r;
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
        uint32_t left;
        if(side=='B')
        {
            left=sweep(asks_,id,qty,[px](uint32_t p){return p<=px;},fills);
        }
        else
        {
            left=sweep(bids_,id,qty,[px](uint32_t p){return p>=px;},fills);
        }
        if(left)
        {
            add(id,side,px,left);
        }
    }

    Top top()const
    {
        Top t;
        if(!bids_.empty())
        {
            t.bid=bids_.begin()->first;
            t.bid_size=bids_.begin()->second.total;
        }
        if(!asks_.empty())
        {
            t.ask=asks_.begin()->first;
            t.ask_size=asks_.begin()->second.total;
        }
        return t;
    }

    size_t size()const
    {
        return orders_.size();
    }
};
