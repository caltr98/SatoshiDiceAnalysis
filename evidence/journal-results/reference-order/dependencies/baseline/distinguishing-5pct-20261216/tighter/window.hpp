#pragma once
#include "feasible.hpp"

// A list is a contiguous part of some linear extension precisely when it
// respects precedence and no outside point lies strictly between members.
// The only new intervals after adding p at the left (right) start (end) at p.
// It suffices to inspect covers of p, since the current list is convex.
struct Window {
    const Order& g;
    std::deque<int> path;
    vector<char> used;
    explicit Window(const Order& graph):g(graph),used(g.size,0) {}
    int first() const {return path.front();}
    int last() const {return path.back();}
    bool precedes(int u,int v,bool left) const {
        return left?g.before(u,v):g.before(v,u);
    }
    bool ahead(int u,bool left) const {
        for(int v:path) if(precedes(u,v,left)) return true;
        return false;
    }
    bool allowed(int u,bool left) const {
        if(used[u] || ahead(u,!left)) return false;
        for(int k:(left?g.out[u]:g.in[u]))
            if(!used[k] && precedes(u,k,left) && ahead(k,left)) return false;
        return true;
    }
    bool initial() const {
        for(int v:path) for(int u:g.in[v]) if(!used[u] && g.before(u,v)) return false;
        return true;
    }
    void add(int v,bool left) {
        check(!used[v],"repeated point in segment");
        used[v]=1;
        if(left) path.push_front(v); else path.push_back(v);
    }
    void drop(bool left) {
        used[left?first():last()]=0;
        if(left) path.pop_front(); else path.pop_back();
    }
    void reset(int i) {
        while(!path.empty()) drop(true);
        add(i,false);
    }
    vector<int> complete() const {
        vector<int> head,tail;
        for(int i=0;i<g.size;++i) if(!used[i]) (ahead(i,true)?head:tail).push_back(i);
        head.insert(head.end(),path.begin(),path.end());
        head.insert(head.end(),tail.begin(),tail.end());
        return head;
    }
};
inline bool contains(const Keys& keys,State x) {
    return std::binary_search(keys.begin(),keys.end(),x);
}

// Reverse the scanner on all legal predecessors. The walk image is a
// necessary condition, never a witness. Every successful return leaves
// a convex segment which can be completed in the original DAG.
struct Trace {
    const Automaton& a;
    const Order& g;
    Window w;
    Feasible feasible;
    set<Signature> exhausted;
    explicit Trace(const Automaton& engine):a(engine),g(engine.g),w(g),feasible(engine) {}
    bool cached(const Keys& keys,Goal goal) {
        if(!feasible.possible(w.path,keys,goal)) return false;
        auto tag=signature(w.path,keys,goal);
        if(exhausted.count(tag)) return false;
        if(goal==later_rise?onward(keys):backward(keys,goal==prior_rise)) return true;
        return remember(std::move(tag));
    }
    bool remember(Signature tag) {
        exhausted.insert(std::move(tag));
        return false;
    }
    bool reachable(int i,State s) const {return a.at[i].count(s);}
    bool fit(int i,int j,State s) const {return advances(a.rule,s,g.x[i],g.x[j]);}
    bool prefix(const Keys& keys,bool need_rise) {
        if(keys.empty()) return false;
        if(!need_rise && starts(keys)) return true;
        return cached(keys,need_rise?prior_rise:opening);
    }
    bool backward(const Keys& keys,bool need_rise) {
        for(int p:g.in[w.first()]) if(extend_left(p,keys,need_rise)) return true;
        return false;
    }
    bool starts(const Keys& keys) const {
        if(keys.size()==a.at[w.first()].size()) return true;
        return contains(keys,open_state(a.rule,g.x[w.first()])) && w.initial();
    }
    bool extend_left(int p,const Keys& keys,bool need_rise) {
        bool earlier=need_rise && !raises(g.x[p],g.x[w.first()]);
        auto parent=preimage(p,keys,need_rise,earlier);
        if(parent.empty() || !w.allowed(p,true)) return false;
        w.add(p,true);
        return recurse(parent,earlier);
    }
    bool recurse(const Keys& keys,bool earlier) {
        if(prefix(keys,earlier)) return true;
        w.drop(true);
        return false;
    }
    Keys preimage(int p,const Keys& keys,bool need_rise,bool earlier) const {
        Keys parent;
        for(auto& k:a.at[p]) if(!earlier || a.states[k.second].past)
            if(maps(p,k.first,keys,need_rise)) parent.push_back(k.first);
        return parent;
    }
    bool maps(int p,State s,const Keys& keys,bool need_rise) const {
        auto& next=g.x[w.first()];
        bool join=fit(p,w.first(),s);
        return (!need_rise || join) && contains(keys,move_state(a.rule,s,g.x[p],next,join));
    }
    bool pair_event(int i,int j,bool linked) {
        Keys possible;
        for(auto k:a.at[i]) if(fit(i,j,k.first)==linked) possible.push_back(k.first);
        w.reset(i);
        w.add(j,false);
        return prefix(possible,false);
    }
    bool touched(int t) {
        for(int i:g.in[t]) if(pair_event(i,t,true)) return true;
        for(int j:g.out[t]) if(pair_event(t,j,true)) return true;
        return false;
    }
    bool starred(int t) {
        Keys past,future;
        for(auto k:a.at[t]) if(a.states[k.second].past) past.push_back(k.first);
        for(auto k:a.at[t]) if(a.states[k.second].future) future.push_back(k.first);
        w.reset(t);
        return prefix(past,true) || later(future);
    }
    bool later(const Keys& openings) {
        return !openings.empty() && cached(openings,later_rise);
    }
    bool onward(const Keys& openings) {
        for(int j:g.out[w.last()]) if(raises(g.x[w.last()],g.x[j]) && extend_right(j,openings)) return true;
        for(int j:g.out[w.last()]) if(!raises(g.x[w.last()],g.x[j]) && extend_right(j,openings)) return true;
        return false;
    }
    // A linked Martingale step preserves the opening. The first rise finishes
    // this forward search. Its original opening must be feasible on the left.
    Keys linked_states(int j,const Keys& openings,bool rise) const {
        Keys keys;
        for(State s:openings) if(fit(w.last(),j,s) && reachable(j,s))
            if(rise || a.states[a.at[j].at(s)].future) keys.push_back(s);
        return keys;
    }
    bool extend_right(int j,const Keys& openings) {
        bool rise=raises(g.x[w.last()],g.x[j]);
        auto keys=linked_states(j,openings,rise);
        if(keys.empty() || !w.allowed(j,false)) return false;
        w.add(j,false);
        return descend(keys,rise);
    }
    bool descend(const Keys& keys,bool rise) {
        if(rise?prefix(keys,false):later(keys)) return true;
        w.drop(false);
        return false;
    }
    bool changes(const Claim& r,int i) {
        for(int p:g.in[i]) if(p<r.a && pair_event(p,i,true)) return true;
        for(int q:g.out[i]) if(pair_event(i,q,q>=r.b || q<r.a)) return true;
        return false;
    }
    bool changes(const Claim& r) {
        for(int i=r.a;i<r.b;++i) if(changes(r,i)) return true;
        return false;
    }
};
