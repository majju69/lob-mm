#pragma once
#include <cstdint>
#include <fstream>
#include <stdexcept>
#include <string>
#include <vector>

struct Top
{
    uint32_t bid=0;
    uint64_t bid_size=0;
    uint32_t ask=0;
    uint64_t ask_size=0;
    bool operator==(const Top&)const=default;
};

struct Fill
{
    uint64_t taker,maker;
    uint32_t px,qty;
};

struct Resting
{
    char side=0;
    uint32_t px=0;
};

inline uint16_t be16(const uint8_t *p)
{
    return uint16_t(p[0]<<8|p[1]);
}

inline uint32_t be32(const uint8_t *p)
{
    return uint32_t(p[0])<<24|uint32_t(p[1])<<16|uint32_t(p[2])<<8|uint32_t(p[3]);
}

inline uint64_t be_n(const uint8_t *p,int n)
{
    uint64_t v=0;
    for(int i=0;i<n;++i)
    {
        v=v<<8|p[i];
    }
    return v;
}

struct Msg
{
    char type;
    uint64_t ts;
    uint64_t ref;
    uint64_t new_ref;
    char side;
    uint32_t qty;
    uint32_t px;
};

inline bool decode(const uint8_t *m,Msg &o)
{
    o.type=char(m[0]);
    o.ts=be_n(m+5,6);
    o.ref=be_n(m+11,8);
    switch(o.type)
    {
        case 'A':
        case 'F':
            o.side=char(m[19]);
            o.qty=be32(m+20);
            o.px=be32(m+32);
            return 1;
        case 'E':
            o.qty=be32(m+19);
            return 1;
        case 'C':
            o.qty=be32(m+19);
            o.px=be32(m+32);
            return 1;
        case 'X':
            o.qty=be32(m+19);
            return 1;
        case 'D':
            return 1;
        case 'U':
            o.new_ref=be_n(m+19,8);
            o.qty=be32(m+27);
            o.px=be32(m+31);
            return 1;
        default:
            return 0;
    }
}

inline std::vector<Msg> load_messages(const std::string &path)
{
    std::ifstream in(path,std::ios::binary);
    if(!in)
    {
        throw std::runtime_error("cannot open "+path);
    }
    std::vector<uint8_t> raw((std::istreambuf_iterator<char>(in)),std::istreambuf_iterator<char>());
    std::vector<Msg> msgs;
    size_t pos=0;
    while(pos+2<=raw.size())
    {
        uint16_t len=be16(&raw[pos]);
        if(pos+2+len>raw.size())
        {
            throw std::runtime_error("truncated file");
        }
        Msg m{};
        if(decode(&raw[pos+2],m))
        {
            msgs.push_back(m);
        }
        pos+=2+len;
    }
    return msgs;
}

template<class Book>
bool apply(Book &b,const Msg &m,Resting &trade)
{
    switch(m.type)
    {
        case 'A':
        case 'F':
            b.add(m.ref,m.side,m.px,m.qty);
            return 0;
        case 'E':
            trade=b.reduce(m.ref,m.qty);
            return trade.side!=0;
        case 'C':
            trade=b.reduce(m.ref,m.qty);
            trade.px=m.px;
            return trade.side!=0;
        case 'X':
            b.reduce(m.ref,m.qty);
            return 0;
        case 'D':
            b.reduce(m.ref,UINT32_MAX);
            return 0;
        case 'U':
            b.replace(m.ref,m.new_ref,m.px,m.qty);
            return 0;
    }
    return 0;
}
