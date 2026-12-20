#pragma once
#include "claims.hpp"

// Does a single additive step with this opening unit fit both stakes?
inline bool additive(I u,I v,I base) {
    Wide hi=std::min(Wide(100)*u/(95*Wide(base)),Wide(100)*v/(95*Wide(base))-1);
    return hi>=1 && hi*105*base>=Wide(100)*u && (hi+1)*105*base>=Wide(100)*v;
}
// Called only on accepted joins, never on a break.
inline int signal(Rule k,const Point& u,const Point& v,I base) {
    if(u.n<=u.d || u.y<0) return 0;
    if(u.y) return k==D && v.b<u.b && !flat_ok(u,v) && !within(v.b,{base,1},5)?24:0;
    if(k==Flat) return after_loss(u,v)?8:12;
    if(k==M) return v.b<=u.b?0:flat_ok(u,v)?8:additive(u.b,v.b,base)?12:28;
    return v.b>u.b && !flat_ok(u,v) && !after_loss(u,v)?12:0;
}

// Independent longest-prefix scan with direct rational comparisons.
struct Audit {
    const Rows& r;
    const Members& m;
    Rule k;
    const vector<int>& flags;
    static bool band(I b,Wide n,I d=1){
        Wide x=Wide(100)*b*d;
        return d>0 && x>=95*n && x<=105*n;
    }
    bool ok(const Bet& b)const{
        if(!b.permit||b.b<=0||b.d<=0||b.n<=0) return false;
        return k==Flat || (b.y>=0 && (k!=M || b.n>b.d));
    }
    bool accepts(const Bet& a,const Bet& b,I unit,int level)const{
        if(!ok(b)||Wide(a.n)*b.d!=Wide(a.d)*b.n) return false;
        if(k==Flat) return band(b.b,a.b);
        if(k==D) return band(b.b,Wide(unit)*level);
        return a.y?band(b.b,unit):band(b.b,Wide(a.b)*a.n,a.n-a.d);
    }
    bool rival(I a,I b,I unit)const{
        Wide z=Wide(unit)*105;
        Wide level=std::max({Wide(1),(Wide(a)*100+z-1)/z,(Wide(b)*100+z-1)/z-1});
        return band(a,unit*level) && band(b,unit*(level+1));
    }
    int flagsFor(const Bet& a,const Bet& b,I unit,int level)const{
        if(a.n<=a.d||a.y<0) return 0;
        bool f=band(b.b,a.b), lossM=band(b.b,Wide(a.b)*a.n,a.n-a.d);
        if(a.y) return k==D && level>=2 && !f && b.b<a.b && !band(b.b,unit)?24:0;
        if(k==Flat) return 8+4*(!lossM);
        return increase(a,b,unit,f,lossM);
    }
    int increase(const Bet& a,const Bet& b,I unit,bool f,bool lossM)const{
        if(b.b<=a.b) return 0;
        if(k==D) return !f&&!lossM?12:0;
        return 8+4*(!f)+16*(!f&&!rival(a.b,b.b,unit));
    }
    int extend(int i,int& bits)const{
        if(!ok(r[i])) return i+1;
        int j=i+1,level=1;
        while(j<int(r.size()) && step(j,r[i].b,level,bits)) ++j;
        return j;
    }
    bool step(int j,I unit,int& level,int& bits)const{
        auto& a=r[j-1]; auto& b=r[j];
        level=std::max(1,level+(a.y?-1:1));
        if(!accepts(a,b,unit,level)) return false;
        bits|=flagsFor(a,b,unit,level);
        return true;
    }
    void verify(int i,int j,int bits)const{
        if(j==i+1) return check(!m[r[i].id].opening,"singleton admitted");
        check(flags[r[i].id]==bits,"independent evidence mismatch");
        for(int t=i;t<j;t++) check(m[r[t].id].opening==r[i].id && m[r[t].id].size==j-i,"independent run mismatch");
    }
    void run()const{
        for(int i=0;i<int(r.size());){
            int bits=0,j=extend(i,bits);
            verify(i,j,bits);
            i=j;
        }
    }
};
