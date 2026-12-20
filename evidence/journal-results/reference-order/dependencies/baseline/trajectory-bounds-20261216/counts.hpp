#pragma once
#include "membership.hpp"
#include <unordered_map>
#include <sstream>
using Mask=unsigned long long;
struct Ideals {
    vector<Mask> need;
    std::unordered_map<Mask,I> cache;
    I cap;
    Ideals(const Actor& p,int a,int b,I ceiling):need(b-a),cap(ceiling){
        check(b-a<=63,"wide ideal");
        for(int i=a;i<b;i++) for(int j=a;j<i;j++)
            if(p.precedes(p.x[j].tx,p.x[i].tx)) need[i-a]|=1ULL<<(j-a);
    }
    Mask full()const{return (1ULL<<need.size())-1;}
    I count(Mask left){
        if(!left) return 1;
        auto it=cache.find(left);
        if(it!=cache.end()) return it->second;
        if(cache.size()>=1000000) return cap+1;
        return cache[left]=total(left);
    }
    I total(Mask left){
        I n=0;
        for(Mask u=left;u && n<=cap;u&=u-1)
            if(!(need[__builtin_ctzll(u)]&left)) n+=count(left^(u&-u));
        return std::min(cap+1,n);
    }
};
inline I sizeOfOrders(const Actor& a,int lo,int hi,I cap){
    if(hi-lo>63) return cap+1;
    Ideals dp(a,lo,hi,cap);
    return dp.count(dp.full());
}
inline I orderCount(const Actor& a,I cap){
    Order g(a,a.groups.front());
    I n=1;
    for(int i=0;i<g.size && n<=cap;i=g.high[i]+1)
        if(g.high[i]!=i) n*=sizeOfOrders(a,i,g.high[i]+1,cap/n);
    return n<=cap?n:0;
}
inline I countActor(const Actor& a){
    if(std::all_of(a.x,a.x+a.count(),[](Point p){return p.fixed;})) return 1;
    return orderCount(a,std::max(1,100000/a.count()));
}
struct Total {
    I people=0,steps=0,orders=0,touch=0;
    void add(I n,I size){
        ++people;
        steps+=size;
        orders+=n;
        touch+=size*n;
    }
};
