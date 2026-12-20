#pragma once
#include "flow.hpp"
#include <cstdint>
#include <tuple>
using I=int64_t;
using Wide=__int128;
enum Rule {Flat=1,M=2,D=3};
struct Bet {
    int actor,seq,id,index,game;
    I b,n,d;
    int y,left=0,right=0;
    bool valid(Rule k) const {return k==Flat || (y>=0 && n>d);}
};
struct Trail {int first,level=1,next=-1;};
struct Target {Wide num,den;};
struct Match {
    int edges=0,same=0;
    bool multiple=false,tied=false;
};
struct Class {
    vector<int> items;
    int used=0;
    int size() const {return int(items.size());}
    int pop() {assert(used<size()); return items[used++];}
};
using Groups=vector<Class>;
struct Candidate {int left,right,index;};

struct Boundary {
    const vector<Bet>& bets;
    vector<Trail>& path;
    Rule rule;
    Match result{};
    int nextLevel(int i) const {
        return bets[i].y ? std::max(1,path[i].level-1) : path[i].level+1;
    }
    Target target(int i,int j) const {
        const auto& a=bets[i]; const auto& x=bets[j]; const auto& first=bets[path[i].first];
        if(rule==Flat) return {a.b,1};
        if(rule==M && a.y) return {first.b,1};
        if(rule==M) return {Wide(a.b)*a.n*x.d,Wide(a.d)*(x.n-x.d)};
        return {Wide(nextLevel(i))*first.b*(first.n-first.d)*x.d,Wide(first.d)*(x.n-x.d)};
    }
    Target difference(int i,int j) const {
        auto [num,den]=target(i,j);
        const auto delta=bets[j].b*den-num;
        return {delta<0?-delta:delta,num};
    }
    void link(int i,int j) {
        assert(path[i].next<0 && path[j].first==j && bets[i].seq+1==bets[j].seq);
        path[i].next=j;
        path[j]={path[i].first,rule==D?nextLevel(i):1,-1};
        ++result.edges;
        result.same+=bets[i].game==bets[j].game;
    }
    void direct(int i,int j) {
        if(!bets[i].valid(rule) || !bets[j].valid(rule)) return;
        auto [error,unit]=difference(i,j);
        if(20*error<=unit) link(i,j);
    }
    // Compress only for this decision. Matched outputs retain their own
    // outcome, opening bet and level for the following transaction.
    auto key(int i,bool prev) const {
        auto& a=bets[i]; auto& f=bets[path[i].first];
        const bool start=prev && (rule==D || (rule==M && a.y));
        const bool dal=prev && rule==D;
        return std::make_tuple(a.game,a.b,a.n,a.d,prev && rule!=Flat?a.y:0,
              start?f.b:0,dal?f.n:0,dal?f.d:0,dal?nextLevel(i):0);
    }
    void add(Groups& groups,int i,bool prev) const {
        if(!bets[i].valid(rule)) return;
        for(auto& c:groups) if(key(c.items[0],prev)==key(i,prev)) return c.items.push_back(i);
        groups.push_back({{i}});
    }
    bool before(int i,int j,bool prev) const {
        auto rank=[&](int k){return prev?bets[k].left:bets[k].right;};
        if(mode==Hash) return rank(i)<rank(j);
        return (mode==Reverse && !prev) ? i>j : i<j;
    }
    Groups classes(int start,int end,bool prev) const {
        Groups groups;
        vector<int> order;
        for(int i=start;i<end;++i) order.push_back(i);
        std::sort(order.begin(),order.end(),[&](int i,int j){return before(i,j,prev);});
        for(int i:order) add(groups,i,prev);
        return groups;
    }
    void one(Class& a,Class& b) {
        auto [error,unit]=difference(a.items[0],b.items[0]);
        if(20*error>unit) return;
        result.multiple=result.tied=a.size()>1 || b.size()>1;
        while(a.used<a.size() && b.used<b.size()) link(a.pop(),b.pop());
    }
    struct Problem {
        Boundary& step;
        Groups& a;
        Groups& b;
        Network net;
        vector<Candidate> arcs;
        int right(int j) const {return 1+int(a.size())+j;}
        void consider(int i,int j) {
            int u=a[i].items[0],v=b[j].items[0];
            auto [error,unit]=step.difference(u,v);
            if(20*error>unit) return;
            Cost cost{step.bets[u].game!=step.bets[v].game,Rational(error)/Rational(unit)};
            arcs.push_back({i,j,net.arc(1+i,right(j),std::min(a[i].size(),b[j].size()),cost)});
        }
        void build() {
            for(int i=0;i<int(a.size());++i) net.arc(0,i+1,a[i].size());
            for(int j=0;j<int(b.size());++j) net.arc(right(j),net.sink(),b[j].size());
            for(int i=0;i<int(a.size());++i)
                for(int j=0;j<int(b.size());++j) consider(i,j);
        }
        void expand(Candidate arc) {
            auto [i,j,k]=arc; auto& edge=net.adj[i+1][k];
            int count=net.adj[edge.to][edge.rev].cap;
            if(count && (a[i].size()>1 || b[j].size()>1)) step.result.tied=true;
            while(count-->0) step.link(a[i].pop(),b[j].pop());
        }
        void solve() {
            build();
            net.solve(); net.distances(true); // independently check that no cost-improving cycle remains
            for(auto arc:arcs) expand(arc);
            step.result.multiple=step.result.tied || net.alternative(false);
            if(step.result.multiple && !step.result.tied) step.result.tied=net.alternative(true);
        }
    };
    void match(int begin,int mid,int end) {
        if(end-begin==2) return direct(begin,mid);
        auto a=classes(begin,mid,true),b=classes(mid,end,false);
        if(a.empty() || b.empty()) return;
        if(a.size()==1 && b.size()==1) return one(a.front(),b.front());
        Problem{*this,a,b,Network(2+a.size()+b.size()),{}}.solve();
    }
};
