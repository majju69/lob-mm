#include <cstdio>
#include <cstring>
#include <string>

#include "itch.hpp"

int main(int argc,char** argv)
{
    if(argc!=2)
    {
        std::fprintf(stderr,"usage: gunzip -c FILE.gz | %s SYMBOL > OUT.itch\n",argv[0]);
        return 1;
    }
    std::string want=argv[1];
    want.resize(8,' ');
    static char inbuf[1<<20],outbuf[1<<20];
    std::setvbuf(stdin,inbuf,_IOFBF,sizeof inbuf);
    std::setvbuf(stdout,outbuf,_IOFBF,sizeof outbuf);
    uint8_t len2[2],msg[65536];
    uint16_t locate=0;
    unsigned long long total=0,kept=0;
    while(std::fread(len2,1,2,stdin)==2)
    {
        uint16_t n=be16(len2);
        if(std::fread(msg,1,n,stdin)!=n)
        {
            break;
        }
        ++total;
        if(msg[0]=='R'&&std::memcmp(msg+11,want.data(),8)==0)
        {
            locate=be16(msg+1);
        }
        if(locate&&be16(msg+1)==locate&&std::strchr("RAFECXDU",msg[0]))
        {
            std::fwrite(len2,1,2,stdout);
            std::fwrite(msg,1,n,stdout);
            ++kept;
        }
    }
    std::fprintf(stderr,"read %llu messages, kept %llu for %s (locate %u)\n",total,kept,argv[1],locate);
    return locate?0:2;
}
