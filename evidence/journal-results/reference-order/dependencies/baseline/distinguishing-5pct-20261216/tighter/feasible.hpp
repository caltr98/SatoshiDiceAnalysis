#pragma once
#include "automata.hpp"

// Necessary rank tests. The unranked walk can skip a whole chain of
// transactions by crossing a block too early. These tests require one
// vertex per rank, but may still reuse vertices. Only a negative answer
// is conclusive here. Positive answers go to the exact convex search.
enum Goal { opening, prior_rise, later_rise };
using Keys=vector<State>;
using Span=pair<int,int>;
struct Feasible {
    const Automaton& a;
    const Order& g;
    vector<int> lo,hi;
    map<std::tuple<int,int,Goal>,bool> memo;
    explicit Feasible(const Automaton& scanner):a(scanner),g(a.g),lo(g.low),hi(g.high) {
        check(g.x==g.actor.x && g.size==g.actor.count(),"need full actor order");
        for(int i=0;i<g.size;i++) for(int j:g.actor.next[i]) {
            if(g.low[i]==g.low[j]) {++lo[j]; --hi[i];}
        }
        for(int i=0;i<g.size;i++) check(lo[i]<=i && i<=hi[i],"inconsistent rank interval");
    }
    bool legal(int node,int rank) const {
        return rank>=lo[node] && rank<=hi[node];
    }
    bool reachable(int id,int rank,Goal goal) {
        if(!legal(a.states[id].pos,rank)) return false;
        auto cell=memo.emplace(std::make_tuple(id,rank,goal),false);
        if(cell.second) cell.first->second=compute(id,rank,goal);
        return cell.first->second;
    }
    bool compute(int id,int rank,Goal goal) {
        const Record& z=a.states[id];
        if(goal==later_rise) return z.future && forward(z,rank+1);
        if(goal==prior_rise && !z.past) return false;
        if(goal==opening && z.s==open_state(a.rule,g.x[z.pos])) return true;
        return a.rule==D?d_back(z,rank-1):m_back(z,rank-1,goal);
    }
    bool forward(const Record& z,int rank) {
        for(int link:z.out) {
            int v=a.states[link].pos;
            if(legal(v,rank) && (raises(g.x[z.pos],g.x[v]) || reachable(link,rank,later_rise))) return true;
        }
        return false;
    }
    bool m_back(const Record& z,int rank,Goal goal) {
        for(int link:z.in) {
            bool raised=raises(g.x[a.states[link].pos],g.x[z.pos]);
            if(reachable(link,rank,raised?opening:goal)) return true;
        }
        return false;
    }
    bool d_back(const Record& z,int rank) {
        for(int i:g.in[z.pos]) if(legal(i,rank)) for(auto k:a.at[i])
            if(advances(D,k.first,g.x[i],g.x[z.pos]) &&
               move_state(D,k.first,g.x[i],g.x[z.pos],true)==z.s &&
               reachable(k.second,rank,opening)) return true;
        return false;
    }
    void restrict_to(Span& r,int i,int offset) const {
        r.first=std::max(r.first,lo[i]-offset);
        r.second=std::min(r.second,hi[i]-offset);
    }
    Span span(const std::deque<int>& window,bool right) const {
        int offset=right?1-narrow(window.size()):0;
        Span result{0,g.size-1};
        for(int i:window) restrict_to(result,i,offset++);
        return result;
    }
    bool possible(const std::deque<int>& window,const Keys& keys,Goal goal) {
        auto ranks=span(window,goal==later_rise);
        int i=goal==later_rise?window.back():window.front();
        for(auto s:keys) for(int r=ranks.first;r<=ranks.second;r++)
            if(reachable(a.at[i].at(s),r,goal)) return true;
        return false;
    }
};

// The unused vertices and the two ends of the segment determine which
// continuations are legal. The scanner state set and the indicated goal
// describe all the remaining conditions. Cache only proven dead ends.
using Signature=std::tuple<int,int,Goal,vector<int>,Keys>;
inline Signature signature(const std::deque<int>& path,const Keys& keys,Goal goal) {
    vector<int> used(path.begin(),path.end());
    std::sort(used.begin(),used.end());
    return {path.front(),path.back(),goal,std::move(used),keys};
}
