#include <cstdlib>
#include <iostream>
#include <string>

#include "book_fast.hpp"
#include "book_map.hpp"

template<class Book>
void run_itch(const std::string &path)
{
    Book b;
    Top last;
    for(const Msg &m:load_messages(path))
    {
        Resting tr;
        if(apply(b,m,tr))
        {
            std::cout<<"T "<<m.ts<<' '<<tr.side<<' '<<tr.px<<' '<<m.qty<<'\n';
        }
        Top t=b.top();
        if(!(t==last))
        {
            std::cout<<"Q "<<m.ts<<' '<<t.bid<<' '<<t.bid_size<<' '<<t.ask<<' '<<t.ask_size<<'\n';
            last=t;
        }
    }
}

template<class Book>
void run_script()
{
    Book b;
    Top last;
    std::vector<Fill> fills;
    std::string cmd;
    uint64_t step=0;
    while(std::cin>>cmd)
    {
        ++step;
        uint64_t id,id2;
        uint32_t px,qty;
        char side;
        if(cmd=="L")
        {
            std::cin>>id>>side>>px>>qty;
            fills.clear();
            b.limit(id,side,px,qty,fills);
            for(const Fill &f:fills)
            {
                std::cout<<"F "<<f.taker<<' '<<f.maker<<' '<<f.px<<' '<<f.qty<<'\n';
            }
        }
        else if(cmd=="X")
        {
            std::cin>>id>>qty;
            b.reduce(id,qty);
        }
        else if(cmd=="D")
        {
            std::cin>>id;
            b.reduce(id,UINT32_MAX);
        }
        else if(cmd=="U")
        {
            std::cin>>id>>id2>>px>>qty;
            b.replace(id,id2,px,qty);
        }
        else
        {
            std::cerr<<"unknown command "<<cmd<<'\n';
            std::exit(1);
        }
        Top t=b.top();
        if(!(t==last))
        {
            std::cout<<"Q "<<step<<' '<<t.bid<<' '<<t.bid_size<<' '<<t.ask<<' '<<t.ask_size<<'\n';
            last=t;
        }
    }
}

int main(int argc,char** argv)
{
    std::ios::sync_with_stdio(0);
    if(argc!=3||(std::string(argv[1])!="map"&&std::string(argv[1])!="fast"))
    {
        std::cerr<<"usage: "<<argv[0]<<" map|fast FILE.itch|-\n";
        return 1;
    }
    bool fast=std::string(argv[1])=="fast";
    std::string path=argv[2];
    if(path=="-")
    {
        if(fast)
        {
            run_script<FastBook>();
        }
        else
        {
            run_script<MapBook>();
        }
    }
    else
    {
        if(fast)
        {
            run_itch<FastBook>(path);
        }
        else
        {
            run_itch<MapBook>(path);
        }
    }
    return 0;
}
