#pragma once
#include "claims.hpp"

// base=0 represents an inactive scanner. The level is the unit count used at
// the current D'Alembert step, before applying that step's outcome.
using State=pair<I,int>;
inline State open_state(Rule rule,const Point& v) {
    if(!v.ok || (rule==M && v.n<=v.d)) return {0,0};
    return {v.b,1};
}
inline int next_level(State state,const Point& point) {
    return point.y?std::max(1,state.second-1):state.second+1;
}
inline bool advances(Rule rule,State s,const Point& u,const Point& v) {
    if(!s.first || !same_rate(u,v)) return false;
    if(rule==D) return within(v.b,{Wide(s.first)*next_level(s,u),1},5);
    return u.y?within(v.b,{s.first,1},5):after_loss(u,v);
}
inline State move_state(Rule rule,State s,const Point& u,const Point& v,bool join) {
    if(!join) return open_state(rule,v);
    if(rule==D) return {s.first,next_level(s,u)};
    return s;
}
struct Record {
    int pos;
    State s;
    vector<int> out,in;
    bool past=false,future=false;
    Record(int p,State v):pos(p),s(v) {}
};

// Every actual ordering is a path here. Additional walks that repeat or skip
// steps only enlarge the state set. Accept only if *all* walks pass. Ambiguous
// cases are passed on for refinement and never treated as proven failures.
struct Automaton {
    const Order& g;
    Book& book;
    Rule rule;
    vector<map<State,int>> at;
    vector<Record> states;
    Automaton(const Order& graph,Book& b,Rule r):g(graph),book(b),rule(r),at(g.size) {}
    int put(int i,State s) {
        auto slot=at[i].emplace(s,narrow(states.size()));
        if(slot.second) states.emplace_back(i,s);
        return slot.first->second;
    }
    void discover() {
        for(int i:g.first) put(i,open_state(rule,g.x[i]));
        for(size_t u=0;u<states.size();u++) explore(narrow(u));
        for(auto& row:at) check(!row.empty(),"incomplete walk image");
    }
    void explore(int u) {
        int i=states[u].pos;
        for(int j:g.out[i]) transition(u,i,j);
    }
    void transition(int u,int i,int j) {
        auto s=states[u].s;
        bool join=advances(rule,s,g.x[i],g.x[j]);
        State t=move_state(rule,s,g.x[i],g.x[j],join);
        if(t.second<=g.high[j]+1) connect(u,put(j,t),join,raises(g.x[i],g.x[j]));
    }
    void connect(int u,int v,bool link,bool increase) {
        if(rule!=M || !link) return;
        states[u].out.push_back(v);
        states[v].in.push_back(u);
        if(increase) states[u].future=states[v].past=true;
    }
    void propagate(bool Record::*flag,vector<int> Record::*arcs) {
        vector<int> queue;
        for(size_t i=0;i<states.size();++i) if(states[i].*flag) queue.push_back(narrow(i));
        for(size_t i=0;i<queue.size();++i) for(int j:states[queue[i]].*arcs)
            if(!(states[j].*flag)) {states[j].*flag=true; queue.push_back(j);}
    }
    void priority() {
        propagate(&Record::past,&Record::out);
        propagate(&Record::future,&Record::in);
        for(auto& z:states) if(!z.out.empty() || !z.in.empty()) book.may_conflict(z.pos,z.past || z.future);
    }
    int alternatives(int i,int j) const {
        int mask=0;
        for(auto& s:at[i]) mask|=advances(rule,s.first,g.x[i],g.x[j])?2:1;
        return mask;
    }
    void test(int i,int j) {
        int mask=alternatives(i,j);
        if(mask&1) book.adjacency(i,j,rule,false,mask==1);
        if(mask&2) book.adjacency(i,j,rule,true,mask==2);
        if(rule==M && mask==2) book.conflict(i,j,raises(g.x[i],g.x[j]));
    }
    void certify() {
        discover();
        for(int i=0;i<g.size;++i) for(int j:g.out[i]) test(i,j);
        if(rule==M) priority();
    }
};
inline bool needs(const Book& st,int mask) {
    for(auto& r:st.runs) if(r.status==pending && (mask&(1<<r.rule))) return true;
    return false;
}
inline void prove(Book& st,const Order& g) {
    basic(st,g);
    if(needs(st,(1<<M)|(1<<D)|(1<<Flat))) Automaton(g,st,M).certify();
    if(needs(st,1<<D)) Automaton(g,st,D).certify();
    st.finish();
}
