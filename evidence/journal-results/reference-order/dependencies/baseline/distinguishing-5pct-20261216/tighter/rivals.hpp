#pragma once
#include "window.hpp"

// A maximal Martingale candidate without an assured post-loss rise can be
// displaced by Flat. Find a single joint extension with both properties.
// The two cuts around the candidate have already been proved immovable.
struct Rival {
    const Actor& p;
    const Claim& c;
    int u,v;
    vector<char> selected,visible;
    vector<int> path;
    set<pair<vector<char>,int>> exhausted;
    Rival(const Actor& person,const Claim& claim,const Order& f,int first,int second):
        p(person),c(claim),u(f.x[first].tx),v(f.x[second].tx),
        selected(c.b-c.a),visible(c.b-c.a) {
        for(int i=0;i<f.size;i++) if(inside(f.x[i].tx)) visible[f.x[i].tx-c.a]=1;
    }
    bool inside(int t) const {return t>=c.a && t<c.b;}
    bool visited(int t) const {
        return t<c.a || (t<c.b && selected[t-c.a]);
    }
    bool allowed(int t) const {
        if(visited(t) || (t==v && !visited(u))) return false;
        if(visible[t-c.a] && t!=v && visited(u) && !visited(v)) return false;
        if(!path.empty() && raises(p.x[path.back()],p.x[t])) return false;
        for(int k=c.a;k<t;++k) if(!visited(k) && p.precedes(k,t)) return false;
        return true;
    }
    bool walk() {
        if(narrow(path.size())==c.b-c.a) return true;
        auto state=std::make_pair(selected,path.empty()?-1:path.back());
        if(exhausted.count(state)) return false;
        if(advance()) return true;
        return remember(std::move(state));
    }
    bool remember(pair<vector<char>,int> state) {
        exhausted.insert(std::move(state));
        return false;
    }
    bool advance() {
        for(int i=c.a;i<c.b;++i) if(allowed(i) && branch(i)) return true;
        return false;
    }
    void push(int i) {
        selected[i-c.a]=1;
        path.push_back(i);
    }
    bool branch(int i) {
        push(i);
        if(walk()) return true;
        selected[i-c.a]=0;
        path.pop_back();
        return false;
    }
    void earlier(vector<int>& all) const {
        for(int i=0;i<c.a;i++) if(i!=u && !p.precedes(u,i)) all.push_back(i);
        for(int i=0;i<c.a;i++) if(i==u || p.precedes(u,i)) all.push_back(i);
    }
    void later(vector<int>& all) const {
        for(int i=c.b;i<p.count();i++) if(i==v || p.precedes(i,v)) all.push_back(i);
        for(int i=c.b;i<p.count();i++) if(i!=v && !p.precedes(i,v)) all.push_back(i);
    }
    vector<int> assemble() const {
        vector<int> all;
        earlier(all);
        all.insert(all.end(),path.begin(),path.end());
        later(all);
        return all;
    }
};
inline bool in_claim(const Claim& c,int t) {return t>=c.a && t<c.b;}
inline bool relevant(const Order& f,const Claim& c,int i,int j) {
    return (in_claim(c,f.x[i].tx) || in_claim(c,f.x[j].tx)) && flat_ok(f.x[i],f.x[j]);
}
inline bool dispute(const Order& f,const Claim& c,int i,int j,vector<int>& history) {
    if(!relevant(f,c,i,j)) return false;
    Rival test(f.actor,c,f,i,j);
    if(!test.walk()) return false;
    history=test.assemble();
    return !history.empty();
}
inline bool rival_group(const Order& f,const Claim& c,vector<int>& history) {
    for(int i=0;i<f.size;i++) for(int j:f.out[i])
        if(dispute(f,c,i,j,history)) return true;
    return false;
}
inline bool forces_final(const Order& g,const Claim& c,int i) {
    if(g.x[i].y) return false;
    for(int j:g.out[i]) if(in_claim(c,j) && !raises(g.x[i],g.x[j])) return false;
    return true;
}
// If a smaller loss must precede a larger wager in an intact M run,
// avoiding every post-loss increase requires a win between those two
// actions at or below the smaller stake, before the first increase.
inline bool potential_win(const Order& g,const Claim& c,int i,int j) {
    for(int k=c.a;k<c.b;k++) if(g.x[k].y && g.x[k].b<=g.x[i].b)
        if(!g.before(k,i) && !g.before(j,k)) return true;
    return false;
}
inline bool forced_increase(const Order& g,const Claim& c) {
    for(int i=c.a;i<c.b;i++) if(!g.x[i].y) for(int j=i+1;j<c.b;j++)
        if(g.x[i].b<g.x[j].b && g.before(i,j) && !potential_win(g,c,i,j)) return true;
    return false;
}
inline bool unavoidable(const Order& g,const Claim& c) {
    int terminals=0;
    for(int i=c.a;i<c.b;i++) if(forces_final(g,c,i)) ++terminals;
    return terminals>1 || c.mandatory_rise || forced_increase(g,c);
}
inline bool joint(const Order& g,const Claim& c,vector<int>& history) {
    if(!c.flat_possible || unavoidable(g,c)) return false;
    auto& p=g.actor;
    for(size_t k=1;k<p.groups.size();++k) if(rival_group(Order(p,p.groups[k]),c,history)) return true;
    return false;
}
