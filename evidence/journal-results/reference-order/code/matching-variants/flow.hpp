#pragma once
#include <algorithm>
#include <cassert>
#include <vector>
#include <boost/multiprecision/cpp_int.hpp>

enum Mode { Original, Reverse, Hash, Accuracy };
inline Mode mode=Original;
using Rational = boost::multiprecision::cpp_rational;
using std::vector;

// Cardinality always comes first. Compare the next two costs exactly.
struct Cost {
    int switches=0;
    Rational error=0;
    Cost operator-() const { return {-switches,-error}; }
    Cost operator+(const Cost& b) const { return {switches+b.switches,error+b.error}; }
    bool operator<(const Cost& b) const {
        if(mode==Accuracy) return error==b.error ? switches<b.switches : error<b.error;
        return switches==b.switches ? error<b.error : switches<b.switches;
    }
};
struct Edge { int to,rev,cap; Cost cost; };
struct Pred { int from=-1,index=-1; };

struct Network {
    vector<vector<Edge>> adj;
    vector<Cost> dist;
    vector<Pred> pred;
    vector<char> seen;
    explicit Network(int size):adj(size),dist(size),pred(size),seen(size){}
    int sink() const {return int(adj.size())-1;}
    int arc(int a,int b,int cap,Cost cost={}) {
        int i=adj[a].size(),j=adj[b].size();
        adj[a].push_back({b,j,cap,cost});
        adj[b].push_back({a,i,0,-cost});
        return i;
    }
    void assign(int i,int j,const Edge& e,Cost value) {
        seen[e.to]=1;
        dist[e.to]=std::move(value);
        pred[e.to]={i,j};
    }
    bool relax(int i,int j) {
        const auto& e=adj[i][j];
        if(!e.cap) return false;
        Cost v=dist[i]+e.cost;
        if(seen[e.to] && !(v<dist[e.to])) return false;
        assign(i,j,e,std::move(v)); return true;
    }
    bool pass() {
        bool changed=false;
        for(int i=0;i<=sink();++i) if(seen[i])
            for(int j=0;j<int(adj[i].size());++j) changed|=relax(i,j);
        return changed;
    }
    // With all sources active, distances provide feasible dual potentials.
    void distances(bool all) {
        std::fill(seen.begin(),seen.end(),all);
        std::fill(dist.begin(),dist.end(),Cost{});
        seen[0]=1;
        for(int i=0;i<=sink();++i) if(!pass()) return;
        throw std::logic_error("negative residual cycle");
    }
    Edge& incoming(int i) {return adj[pred[i].from][pred[i].index];}
    void push(int i,int amount) {
        auto& e=incoming(i);
        e.cap-=amount;
        adj[i][e.rev].cap+=amount;
    }
    void augment() {
        int amount=INT_MAX;
        for(int i=sink();i;i=pred[i].from) amount=std::min(amount,incoming(i).cap);
        assert(amount>0);
        for(int i=sink();i;i=pred[i].from) push(i,amount);
    }
    void solve() {
        for(;;) {
            distances(false);
            if(!seen[sink()]) return;
            augment();
        }
    }
    bool usable(int i,const Edge& e,bool tight) const {
        return e.cap && (!tight || !(dist[e.to]<dist[i]+e.cost));
    }
    bool cycle(int i,bool tight,vector<char>& state) const {
        if(state[i]) return state[i]==1;
        state[i]=1;
        for(auto& e:adj[i]) if(usable(i,e,tight) && cycle(e.to,tight,state)) return true;
        state[i]=2;
        return false;
    }
    // Called only if every used class is a singleton. No arc then has
    // residual capacity in both directions. Cycles are alternative flows.
    bool alternative(bool tight) {
        if(tight) distances(true);
        vector<char> state(adj.size());
        for(int i=0;i<=sink();++i) if(cycle(i,tight,state)) return true;
        return false;
    }
};
