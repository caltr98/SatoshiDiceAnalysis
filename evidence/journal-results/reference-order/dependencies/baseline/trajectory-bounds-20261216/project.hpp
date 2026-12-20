#pragma once
#include "ledger.hpp"
#include <limits>
constexpr I inf=std::numeric_limits<I>::max();
struct Interval {
    I lo=inf,hi=-1;
    void add(I x){lo=std::min(lo,x);hi=std::max(hi,x);}
    void span(I a,I b){lo=a;hi=b;}
    void write(Buffer& dst)const{dst<<','<<(lo==inf?-1:lo)<<','<<hi;}
};
struct Ratio {
    I top=0,base=1;
    bool operator<(Ratio b)const{return Wide(top)*b.base<Wide(b.top)*base;}
    bool operator==(Ratio b)const{return !(*this<b)&&!(b<*this);}
};
struct Breaks {
    Ratio best{inf,1},worst{0,1};
    Interval when;
    I hits=0;
    void add(Ratio r,I t){
        ++hits;
        best=std::min(best,r);
        worst=std::max(worst,r);
        when.add(t);
    }
    bool same(const Breaks& b)const{
        return best==b.best && worst==b.worst && hits==b.hits && when.lo==b.when.lo && when.hi==b.when.hi;
    }
};
using Grid=std::array<I,34>;
using Ladder=std::array<Breaks,34>;
struct Piece {
    int a,b;
    vector<Vec> variants;
    void grow(const Ideals& dp,Mask left,Vec& v){
        if(!left) return variants.push_back(v);
        for(Mask m=left;m;m&=m-1)
            if(!(dp.need[__builtin_ctzll(m)]&left)) advance(dp,left,v,m&-m);
    }
    void advance(const Ideals& dp,Mask left,Vec& v,Mask bit){
        v.push_back(a+__builtin_ctzll(bit));
        grow(dp,left^bit,v);
        v.pop_back();
    }
    I generate(const Actor& p,I limit){
        if(b-a>63 || limit<2) return 0;
        Ideals dp(p,a,b,limit);
        I n=dp.count(dp.full());
        if(n>limit) return 0;
        return fill(dp,n);
    }
    I fill(const Ideals& dp,I n){
        Vec v;
        grow(dp,dp.full(),v);
        check(I(variants.size())==n,"projected DP enumeration");
        return n;
    }
};
struct Project {
    const Actor& p;
    int a,b;
    Vec v;
    vector<Piece> parts;
    I orders=1;
    Project(const Actor& x,int start,int stop):p(x),a(start),b(stop),v(stop-start){
        std::iota(v.begin(),v.end(),a);
        if(std::all_of(v.begin(),v.end(),[&](int i){return p.x[i].fixed;})) return;
        Order g(p,{a,b});
        for(int i=0;i<g.size;i=g.high[i]+1) if(i!=g.high[i]) insert(a+i,a+g.high[i]+1);
    }
    void insert(int l,int h){
        parts.push_back({l,h,{}});
        if(orders) orders*=parts.back().generate(p,100000/(b-a)/orders);
    }
    void select(I rank){
        for(auto& c:parts){
            auto& w=c.variants[rank%c.variants.size()];
            std::copy(w.begin(),w.end(),v.begin()+c.a-a);
            rank/=c.variants.size();
        }
    }
};
// Prefix extrema for all topological orders. A state is a downward-closed set.
struct Prefix {
    I gain=0;
    Interval cost{0,0},peak{0,0},draw{0,0};
    void step(Cash z){
        cost.span(std::max(cost.lo,z.stake-gain),std::max(cost.hi,z.stake-gain));
        gain+=z.gain;
        peak.span(std::max(peak.lo,gain),std::max(peak.hi,gain));
        draw.span(std::max(draw.lo,peak.lo-gain),std::max(draw.hi,peak.hi-gain));
    }
    void merge(const Prefix& q){
        check(gain==q.gain,"ideal net");
        cost.add(q.cost.lo); cost.add(q.cost.hi);
        peak.add(q.peak.lo); peak.add(q.peak.hi);
        draw.add(q.draw.lo); draw.add(q.draw.hi);
    }
    void relaxed(const Cash* z,int size){
        I debit=0,up=0,down=0;
        for(int i=0;i<size;i++){debit+=z[i].stake;up+=std::max(I(0),z[i].gain);down+=std::max(I(0),-z[i].gain);}
        widen(debit,up,down);
    }
    void widen(I debit,I up,I down){
        cost.hi=std::max(cost.hi,debit-gain);
        draw.hi=std::max(draw.hi,peak.hi-gain+down);
        peak.hi=std::max(peak.hi,gain+up);
        gain+=up-down;
        peak.lo=std::max(peak.lo,gain); draw.lo=std::max(draw.lo,peak.lo-gain);
    }
};
struct IdealBounds {
    const Ideals& g;
    const Cash* pay;
    using Layer=std::unordered_map<Mask,Prefix>;
    Layer layer,next;
    size_t visited=1;
    void offer(Mask s,int j,Prefix q){
        q.step(pay[j]);
        auto place=next.emplace(s|(1ULL<<j),q);
        if(!place.second) place.first->second.merge(q);
    }
    void extend(Mask s,const Prefix& q){
        for(Mask m=g.full()^s;m;m&=m-1){
            int j=__builtin_ctzll(m);
            if(!(g.need[j]&~s)) offer(s,j,q);
        }
    }
    bool advance(){
        for(auto& item:layer) {
            extend(item.first,item.second);
            if(visited+next.size()>1000000) return false;
        }
        visited+=next.size();layer.swap(next);next.clear();return true;
    }
    bool solve(Prefix& result){
        layer.emplace(0,result);
        for(size_t i=0;i<g.need.size();i++) if(!advance()) return false;
        result=layer.at(g.full());
        return true;
    }
};struct Fixed {
    Project g;
    const Cash* pay;
    const Grid& levels;
    Ladder curve{};
    Interval capital,peak,dd,first,opening,opener,closer;
    I net=0,stake=0,gaps=0;
    int relaxed=0;
    Fixed(const Actor& p,int a,int b,const Cash* z,const Grid& t):g(p,a,b),pay(z),levels(t){
        for(int i=a;i<b;i++){net+=pay[i].gain;stake+=pay[i].stake;gaps+=pay[i].gap;}
        if(g.orders) enumerate(); else fallback();
    }
    void hit(const Account& s,int j,I base,int& index){
        while(index<34 && s.net>0 && Wide(s.net)*1000000000000LL>=Wide(base)*levels[index])
            curve[index++].add({s.cap,base},j);
    }
    void walk(I base){
        Account s;
        int j=0,k=0;
        for(int i:g.v) {s.add(pay[i],++j);hit(s,j,base,k);}
        check(s.net==net && s.stake==stake,"constant totals");
        capital.add(s.cap);peak.add(s.peak);dd.add(s.dd);first.add(s.first);
    }
    void one(I n){
        g.select(n);
        opener.add(g.p.x[g.v.front()].token);closer.add(g.p.x[g.v.back()].token);
        opening.add(pay[g.v.front()].stake);
        if(!gaps) walk(pay[g.v.front()].stake);
    }
    void enumerate(){
        for(I i=0;i<g.orders;i++) one(i);
        if(gaps) return;
        auto r=solve();
        check(r.cost.lo==capital.lo && r.cost.hi==capital.hi && r.peak.lo==peak.lo && r.peak.hi==peak.hi,"DP capital/peak");
        check(r.draw.lo<=dd.lo && r.draw.hi==dd.hi,"DP drawdown");
    }
    bool exactPiece(Prefix& r,const Piece& part){
        if(part.b-part.a>63) return false;
        Ideals dp(g.p,part.a,part.b,1000000);
        return IdealBounds{dp,pay+part.a}.solve(r);
    }
    Prefix solve(){
        Prefix r;
        int index=g.a;
        for(auto& c:g.parts) advance(r,c,index);
        while(index<g.b) r.step(pay[index++]);
        return r;
    }
    void advance(Prefix& r,const Piece& c,int& index){
        while(index<c.a) r.step(pay[index++]);
        if(!exactPiece(r,c)) {r.relaxed(pay+c.a,c.b-c.a);relaxed=1;}
        index=c.b;
    }
    void endpoints(){
        Order order(g.p,{g.a,g.b});
        for(int i:order.first){opening.add(pay[g.a+i].stake);opener.add(g.p.x[g.a+i].token);}
        for(int j:order.last) closer.add(g.p.x[g.a+j].token);
    }
    void bound(int k){
        auto& v=curve[k];
        if(peak.hi<=0 || Wide(peak.hi)*1000000000000LL<Wide(opening.lo)*levels[k]) return;
        v.add({1,1},1);
        v.when.hi=g.b-g.a;
        if(peak.lo>0 && Wide(peak.lo)*1000000000000LL>=Wide(opening.hi)*levels[k]){v.hits=2;v.worst={capital.hi,opening.lo};}
    }
    void fallback(){
        endpoints();
        if(gaps) return;
        auto r=solve();capital=r.cost;peak=r.peak;dd=r.draw;
        capital.lo=std::max(capital.lo,opening.lo);
        for(int k=0;k<34;k++) bound(k);
    }
    void summary(Buffer& out){
        out<<','<<g.orders<<','<<relaxed<<','<<gaps<<','<<stake<<','<<net;
        for(auto& m:{opener,closer,opening,capital,peak,dd}) m.write(out);
        out<<'\n';
    }
    void thresholds(Buffer& out,int start,int stop){
        auto& b=curve[start];
        bool certain=b.hits==(g.orders?g.orders:2);
        out<<','<<start<<','<<stop<<','<<certain<<','<<b.best.top<<','<<b.best.base;
        out<<','<<(certain?b.worst.top:0)<<','<<b.worst.base;
        b.when.write(out);out<<'\n';
    }
};
