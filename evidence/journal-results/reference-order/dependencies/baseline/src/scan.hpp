// Exact gross ratios. The target is never rounded to a satoshi.
#pragma once
#include "native.hpp"
enum Rule { Flat=1, M=2, D=3 };
struct Bet { I id, b, n, d, y, permit, link, actor, game; };
struct Member { int opening{}, step{}, size{}, exact{}, loose{}; };
struct Target { Wide num,den; };
using Members=vector<Member>;
using Rows=vector<Bet>;
inline bool within(I b,Target target,I tolerance) {
    Wide diff=Wide(b)*target.den-target.num;
    if(diff<0) diff=-diff;
    return target.den>0 && diff*100<=target.num*tolerance;
}
struct Streak {
    const Rows& r;
    Members& members;
    Rule rule;
    I tolerance,start=0,level=1;
    bool exact=true,loose=true,active=false;
    Target martingale(const Bet& a) const {
        if(a.y<0 || a.n<=a.d) return {0,0};
        if(a.y) return {r[start].b,1};
        return {Wide(a.b)*a.n,a.n-a.d};
    }
    Target target(const Bet& a) const {
        if(rule==Flat) return {a.b,1};
        if(rule==M) return martingale(a);
        return {Wide(level)*r[start].b,1};
    }
    void record(I i,I end) const {
        Member& out=members[r[i].id];
        assert(!out.opening);
        out={int(r[start].id),int(i-start),int(end-start),exact,loose};
    }
    void close(I end) const {
        if(!active || end-start<2) return;
        for(I i=start;i<end;++i) record(i,end);
    }
    bool allowed(const Bet& x) const {
        if(!x.permit || x.b<=0 || x.n<=0 || x.d<=0) return false;
        if(rule==Flat) return true;
        return x.y>=0 && (rule!=M || x.n>x.d);
    }
    void open(I i) {
        start=i;
        level=1;
        exact=loose=true;
        active=allowed(r[i]);
    }
    bool consistent(I i) const {
        const auto& a=r[i-1]; const auto& b=r[i];
        return active && allowed(b) && b.link && Wide(a.n)*b.d==Wide(b.n)*a.d;
    }
    void compare(I i,const Bet& a) {
        auto implied=martingale(a);
        exact=exact && within(r[i].b,implied,0);
        loose=loose && within(r[i].b,implied,15);
    }
    bool extend(I i) {
        if(!consistent(i)) return false;
        level=r[i-1].y ? (level>1?level-1:1) : level+1;
        if(!within(r[i].b,target(r[i-1]),tolerance)) return false;
        compare(i,r[i-1]);
        return true;
    }
    void visit(I i) {
        if(extend(i)) return;
        close(i);
        open(i);
    }
    void scan(I begin,I end) {
        open(begin);
        for(I i=begin+1;i<end;++i) visit(i);
        close(end);
    }
};
inline vector<I> boundaries(const Rows& r,bool address) {
    vector<I> cuts{0};
    for(size_t i=1;i<r.size();++i)
        if(r[i].actor!=r[i-1].actor || (address && r[i].game!=r[i-1].game)) cuts.push_back(i);
    if(!r.empty()) cuts.push_back(r.size());
    return cuts;
}
inline void scan(const Rows& r,Members& out,const vector<I>& cuts,Rule rule,I tolerance) {
    const I n=I(cuts.size())-1;
    #pragma omp parallel for schedule(dynamic)
    for(I i=0;i<n;++i) Streak{r,out,rule,tolerance}.scan(cuts[i],cuts[i+1]);
}
