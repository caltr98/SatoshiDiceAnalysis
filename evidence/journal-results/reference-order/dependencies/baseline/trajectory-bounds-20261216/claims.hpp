#pragma once
#include "order.hpp"

enum Status {
    pending=0, certified=1, moving_cut=2, flat_link=3, flat_rival=4,
    m_rise=5, m_rival=6, boundary_change=7, internal_change=8,
    witness=9, refined=10
};
struct Claim {
    int id,rule,a,b;
    Status status=pending;
    int u=-1,v=-1;
    bool possible_issue=false,mandatory_rise=false,flat_possible=false;
    void reject(Status s,int i,int j) {
        if(status!=pending) return;
        status=s;
        u=i;
        v=j;
    }
};
struct Book {
    const Actor& p;
    vector<Claim> runs;
    vector<int> owner;
    vector<vector<int>> flat;
    vector<int> touch;
    explicit Book(const Actor& person):p(person),owner(p.size,-1),flat(p.count()),touch(p.count(),-1) {
        for(auto g:p.groups) for(int i=g.a;i<g.b;i++) if(p.x[i].run) insert(i);
    }
    void insert(int i) {
        auto& z=p.x[i];
        if(runs.empty() || runs.back().id!=z.run) runs.push_back({z.run,z.rule,i,i});
        runs.back().b=i+1;
        owner[i]=int(runs.size())-1;
        if(z.rule==Flat) flat[z.tx].push_back(owner[i]);
    }
    void cuts(const Order& g,int offset) {
        for(int i=0;i<g.size;++i) if(g.x[i].run) boundary(g,i,offset, runs[owner[offset+i]]);
    }
    void boundary(const Order& g,int i,int offset,Claim& r) {
        if(i+offset==r.a && !g.left_cut(i)) r.reject(moving_cut,g.x[i].tx,g.x[g.low[i]].tx);
        if(i+offset+1==r.b && !g.right_cut(i)) r.reject(moving_cut,g.x[i].tx,g.x[g.high[i]].tx);
    }
    void reject_flat(int i,Status why,int a,int b) {
        for(int r:flat[i]) runs[r].reject(why,a,b);
    }
    void reject_d(int i,int a,int b) {
        if(p.x[i].rule==D) runs[owner[i]].reject(m_rival,a,b);
    }
    void conflict(int i,int j,bool rise) {
        reject_d(i,i,j);
        reject_d(j,i,j);
        if(rise) reject_flat(i,m_rise,i,j);
        if(rise) reject_flat(j,m_rise,i,j);
    }
    void may_conflict(int i,bool priority) {
        if(p.x[i].rule==D) runs[owner[i]].possible_issue=true;
        if(priority) for(int r:flat[i]) runs[r].possible_issue=true;
    }
    void adjacency(int i,int j,Rule rule,bool joins,bool certain) {
        if(p.x[i].rule==rule) check_edge(runs[owner[i]],i,j,joins,certain);
        if(p.x[j].rule==rule && owner[i]!=owner[j]) check_edge(runs[owner[j]],i,j,joins,certain);
    }
    void check_edge(Claim& c,int i,int j,bool joins,bool certain) {
        bool internal=owner[i]==owner[j];
        if(internal==joins) return;
        if(certain) c.reject(internal?internal_change:boundary_change,i,j);
        else c.possible_issue=true;
    }
    void finish() {
        for(Claim& r:runs) if(r.status==pending) decide(r);
    }
    void decide(Claim& r) {
        if(r.rule==M && r.flat_possible && !r.mandatory_rise) r.possible_issue=true;
        if(!r.possible_issue) r.status=certified;
    }
};
inline bool same_rate(const Point& u,const Point& v) {
    return u.ok && v.ok && u.n==v.n && u.d==v.d;
}
inline bool flat_ok(const Point& a,const Point& b) {
    return same_rate(a,b) && within(b.b,{a.b,1},5);
}
inline bool after_loss(const Point& a,const Point& b) {
    return same_rate(a,b) && a.n>a.d && within(b.b,{Wide(a.b)*a.n,a.n-a.d},5);
}
inline bool raises(const Point& a,const Point& b) {
    return !a.y && b.b>a.b && after_loss(a,b);
}
inline void flat_edge(Book& st,const Order& g,int offset,int i,int j) {
    const auto& a=g.x[i]; const auto& b=g.x[j];
    bool joins=flat_ok(a,b);
    if(joins) {st.touch[a.tx]=b.tx; st.touch[b.tx]=a.tx;}
    if(a.run && joins!=(a.run==b.run)) st.runs[st.owner[offset+i]].reject(flat_link,a.tx,b.tx);
    if(b.run && joins!=(a.run==b.run)) st.runs[st.owner[offset+j]].reject(flat_link,a.tx,b.tx);
}
inline void flat_check(Book& st,Range g) {
    Order graph(st.p,g);
    st.cuts(graph,g.a);
    for(int i=0;i<graph.size;i++) for(int j:graph.out[i]) flat_edge(st,graph,g.a,i,j);
}
inline void touch_check(Book& st,int i) {
    if(st.touch[i]<0) return;
    if(st.p.x[i].rule==D) st.runs[st.owner[i]].reject(flat_rival,i,st.touch[i]);
    if(st.p.x[i].rule==M) st.runs[st.owner[i]].flat_possible=true;
}
inline void forced_rise(Book& st,const Order& g,int i) {
    if(g.x[i].rule!=M || g.x[i].y || g.out[i].empty()) return;
    if(std::find(g.last.begin(),g.last.end(),i)!=g.last.end()) return;
    for(int j:g.out[i]) if(st.owner[i]!=st.owner[j] || !raises(g.x[i],g.x[j])) return;
    st.runs[st.owner[i]].mandatory_rise=true;
}
inline void basic(Book& st,const Order& g) {
    st.cuts(g,0);
    for(size_t k=1;k<st.p.groups.size();++k) flat_check(st,st.p.groups[k]);
    for(int i=0;i<g.size;++i) touch_check(st,i);
    for(int i=0;i<g.size;++i) forced_rise(st,g,i);
}
