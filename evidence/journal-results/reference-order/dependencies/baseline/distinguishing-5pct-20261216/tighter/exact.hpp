#pragma once
#include "rivals.hpp"
#include "replay.hpp"

struct Exact {
    const Order& g;
    Automaton m,d;
    Trace m_trace,d_trace;
    Exact(Book& book,const Order& graph):g(graph),m(g,book,M),d(g,book,D),m_trace(m),d_trace(d) {
        m.discover();
        m.priority();
        if(needs(book,1<<D)) d.discover();
    }
    bool priority_conflict(const Claim& c,vector<int>& history) {
        for(int i=c.a;i<c.b;i++) if(m_trace.starred(g.actor.x[i].tx)) {
            history=m_trace.w.complete();
            return true;
        }
        return false;
    }
    bool m_conflict(const Claim& c,vector<int>& history) {
        for(int i=c.a;i<c.b;i++) if(m_trace.touched(i)) {
            history=m_trace.w.complete();
            return true;
        }
        return false;
    }
    bool conflict(const Claim& c,vector<int>& history) {
        if(c.rule==Flat) return priority_conflict(c,history);
        if(c.rule==D && m_conflict(c,history)) return true;
        auto& search=c.rule==M?m_trace:d_trace;
        if(search.changes(c)) {history=search.w.complete();return true;}
        return c.rule==M && joint(g,c,history);
    }
    Status resolve(const Claim& c,vector<int>& history) {
        if(!conflict(c,history)) return refined;
        check(!Replay(g.actor,history).retained(c),"counterexample fails replay");
        return witness;
    }
};
