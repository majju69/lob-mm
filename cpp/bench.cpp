#include <algorithm>
#include <chrono>
#include <iostream>
#include <random>
#include <string>

#include "book_fast.hpp"
#include "book_map.hpp"

using Clock=std::chrono::steady_clock;

struct Cmd
{
    bool cancel;
    uint64_t id;
    char side;
    uint32_t px,qty;
};

std::vector<Cmd> synthetic(size_t n,uint64_t seed)
{
    std::mt19937_64 rng(seed);
    std::vector<Cmd> cmds;
    std::vector<uint64_t> live;
    uint64_t next_id=1;
    int mid=2900000;
    for(size_t i=0;i<n;++i)
    {
        if(!live.empty()&&rng()%100<45)
        {
            size_t k=rng()%live.size();
            cmds.push_back({1,live[k],0,0,0});
            live[k]=live.back();
            live.pop_back();
        }
        else
        {
            char side=rng()%2?'B':'S';
            int off=int(rng()%23)-2;
            uint32_t px=uint32_t(side=='B'?mid-off*100:mid+off*100);
            cmds.push_back({0,next_id,side,px,uint32_t(100*(1+rng()%5))});
            live.push_back(next_id);
            ++next_id;
        }
        if(rng()%1000==0)
        {
            mid+=rng()%2?100:-100;
        }
    }
    return cmds;
}

constexpr int REPS=10;

struct Result
{
    double seconds;
    std::vector<uint32_t> lat_ns;
};

template<class Book,class Items,class Step>
Result measure(const Items &items,Step step)
{
    Result r;
    r.seconds=1e100;
    for(int rep=0;rep<REPS;++rep)
    {
        Book b;
        auto t0=Clock::now();
        for(const auto &it:items)
        {
            step(b,it);
        }
        r.seconds=std::min(r.seconds,std::chrono::duration<double>(Clock::now()-t0).count());
    }
    Book b;
    r.lat_ns.reserve(items.size());
    for(const auto &it:items)
    {
        auto t0=Clock::now();
        step(b,it);
        r.lat_ns.push_back(uint32_t(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-t0).count()));
    }
    std::sort(r.lat_ns.begin(),r.lat_ns.end());
    return r;
}

void report(const std::string &book,const std::string &work,size_t n,const Result &r)
{
    auto pct=[&](double p){return r.lat_ns[size_t(p*double(r.lat_ns.size()-1))];};
    std::cout<<book<<','<<work<<','<<n<<','<<r.seconds<<','<<n/r.seconds/1e6<<','
             <<pct(0.50)<<','<<pct(0.99)<<','<<pct(0.999)<<'\n';
}

int main(int argc,char** argv)
{
    if(argc!=2)
    {
        std::cerr<<"usage: "<<argv[0]<<" data/SPY.itch\n";
        return 1;
    }
    std::vector<Msg> msgs=load_messages(argv[1]);
    std::vector<Cmd> cmds=synthetic(10'000'000,42);

    auto itch_step=[](auto &b,const Msg &m)
    {
        Resting tr;
        apply(b,m,tr);
    };
    std::vector<Fill> fills;
    auto match_step=[&fills](auto &b,const Cmd &c)
    {
        if(c.cancel)
        {
            b.reduce(c.id,UINT32_MAX);
        }
        else
        {
            fills.clear();
            b.limit(c.id,c.side,c.px,c.qty,fills);
        }
    };

    std::cout<<"book,workload,messages,seconds,million_msgs_per_s,p50_ns,p99_ns,p999_ns\n";
    report("map","itch",msgs.size(),measure<MapBook>(msgs,itch_step));
    report("fast","itch",msgs.size(),measure<FastBook>(msgs,itch_step));
    report("map","match",cmds.size(),measure<MapBook>(cmds,match_step));
    report("fast","match",cmds.size(),measure<FastBook>(cmds,match_step));
    return 0;
}
