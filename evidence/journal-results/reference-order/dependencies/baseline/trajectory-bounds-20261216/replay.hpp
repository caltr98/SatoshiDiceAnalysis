#pragma once
#include "signals.hpp"

// Concrete replay with the frozen R2 scanner. A transaction-level M or D
// member covers all its wagers. A Flat member covers its projected address.
struct Replay {
    const Actor& p;
    vector<int> ranks;
    vector<Member> fm,mm,dm;
    vector<int> f,m,d;
    vector<char> flat_hit,m_hit,priority,drop,dropD;
    Replay(const Actor& actor,const vector<int>& order):p(actor),ranks(p.count(),-1),
        fm(p.size+1),mm(p.size+1),dm(p.size+1),f(p.size+1),m(p.size+1),d(p.size+1),flat_hit(p.count()),m_hit(p.count()),
        priority(p.count()),drop(p.size+1),dropD(p.size+1) {
        validate(order);
        for(auto g:p.groups) calculate(g);
        assign(order);
    }
    void validate(const vector<int>& order) {
        check(narrow(order.size())==p.count(),"witness has wrong length");
        for(int i=0;i<p.count();i++) validate_point(order[i],i);
        for(int i=0;i<p.count();i++) for(int j:p.next[i])
            check(ranks[i]<ranks[j],"witness reverses a dependency");
    }
    void validate_point(int i,int rank) {
        check(i>=0 && i<p.count() && ranks[i]<0,"repeat or invalid action");
        check(p.x[rank].h==p.x[i].h,"different block in witness");
        ranks[i]=rank;
    }
    Bet bet(int i) const {
        auto z=p.x[i];
        return {i+1,z.b,z.n,z.d,z.y,z.ok,1,1,z.game};
    }
    void calculate(Range g) {
        Rows rows;
        for(int i=g.a;i<g.b;i++) rows.push_back(bet(i));
        std::sort(rows.begin(),rows.end(),[&](Bet a,Bet b){return ranks[p.x[a.id-1].tx]<ranks[p.x[b.id-1].tx];});
        if(g.a) detect(rows,fm,Flat,f);
        else {detect(rows,mm,M,m);detect(rows,dm,D,d);}
    }
    void detect(const Rows& rows,Members& out,Rule rule,vector<int>& flags) {
        Streak{rows,out,rule,5}.scan(0,rows.size());
        for(size_t j=1;j<rows.size();j++) flag(rows[j-1].id,rows[j].id,out,rule,flags);
        Audit{rows,out,rule,flags}.run();
    }
    void flag(int i,int j,const Members& out,Rule rule,vector<int>& flags) {
        int root=out[j].opening;
        if(root && root==out[i].opening) flags[root]|=signal(rule,p.x[i-1],p.x[j-1],p.x[root-1].b);
    }
    void raised(int a,int b,vector<char>& earned) const {
        auto head=mm[b+1].opening;
        if(head && mm[a+1].opening==head && p.x[a].y==0 && p.x[b].b>p.x[a].b) earned[head]=1;
    }
    void assign(const vector<int>& order) {
        vector<char> earned(p.size+1);
        for(int i=1;i<p.count();i++) raised(order[i-1],order[i],earned);
        for(int i=p.count();i<p.size;i++) if(fm[i+1].opening) flat_hit[p.x[i].tx]=1;
        for(int i=0;i<p.count();i++) action(i,earned);
        for(int i=p.count();i<p.size;i++) if(priority[p.x[i].tx]) drop[fm[i+1].opening]=1;
    }
    void action(int i,const vector<char>& earned) {
        int root=mm[i+1].opening;
        m_hit[i]=root!=0;
        priority[i]=earned[root];
        if(flat_hit[i] && !priority[i]) drop[root]=1;
        if(flat_hit[i] || m_hit[i]) dropD[dm[i+1].opening]=1;
    }
    bool retained(const Claim& c) const {
        const auto& m=(c.rule==M?mm:c.rule==Flat?fm:dm);
        auto h=m[c.a+1];
        if(!h.opening || (c.rule==D?dropD:drop)[h.opening] || h.size!=c.b-c.a) return false;
        for(int i=c.a;i<c.b;i++) if(m[i+1].opening!=h.opening) return false;
        return true;
    }
};
