#pragma once
#include "scan.hpp"
#include <map>
#include <set>
#include <deque>
#include <tuple>
#include <functional>
#include <omp.h>
using std::pair;
using std::map;
using std::set;

struct Point {
    I b,n,d;
    int tx,h,game,token,run,rule,y;
    bool ok,fixed;
};
struct Edge { int a,b; };
struct Work { I actor; int start,stop,edgeStart,edgeStop; };
struct Pool {
    vector<Point> points;
    vector<Work> jobs;
    vector<Edge> edges;
};
using Columns=std::array<const I*,13>;
inline int narrow(I x) {
    check(x==int(x),"index overflow");
    return int(x);
}
inline Point parse_point(const Columns& c,idx_t i) {
    return {c[0][i],c[1][i],c[2][i],narrow(c[3][i]-1),narrow(c[4][i]),
            narrow(c[5][i]),narrow(c[6][i]),narrow(c[7][i]),narrow(c[8][i]),
            narrow(c[9][i]),bool(c[10][i]),bool(c[11][i])};
}
inline void add_point(Pool& p,I actor,Point x) {
    int pos=narrow(p.points.size());
    if(p.jobs.empty() || p.jobs.back().actor!=actor) p.jobs.push_back({actor,pos,pos,0,0});
    p.points.push_back(x);
    p.jobs.back().stop++;
}
inline void read_nodes(Pool& pool,const Chunk& c) {
    Columns fields;
    for(idx_t i=0;i<fields.size();i++) fields[i]=c.col<I>(i);
    for(idx_t i=0;i<c.n();i++) add_point(pool,fields[12][i],parse_point(fields,i));
}
inline Work& edge_owner(Pool& p,size_t& pos,I actor,Edge edge) {
    while(pos<p.jobs.size() && p.jobs[pos].actor<actor) ++pos;
    check(pos<p.jobs.size() && p.jobs[pos].actor==actor && edge.a<edge.b,"edge key");
    return p.jobs[pos];
}
inline void add_edge(Pool& p,size_t& pos,I actor,Edge edge) {
    auto& w=edge_owner(p,pos,actor,edge);
    if(!w.edgeStop) w.edgeStart=narrow(p.edges.size());
    w.edgeStop=narrow(p.edges.size()+1);
    p.edges.push_back(edge);
}
inline void read_edges(Pool& p,size_t& pos,const Chunk& c) {
    auto a=c.col<I>(0), b=c.col<I>(1), actor=c.col<I>(2);
    for(idx_t i=0;i<c.n();i++) add_edge(p,pos,actor[i],{narrow(a[i]-1),narrow(b[i]-1)});
}
inline string code(const string& chain,const string& name) {
    auto text=file_text(name+".sql");
    for(auto at=text.find("@C@");at!=string::npos;at=text.find("@C@")) text.replace(at,3,chain);
    return text;
}
inline void fetch(Pool& p,const string& chain) {
    Engine db;
    size_t pos=0;
    db.rows(code(chain,"nodes"),[&](const Chunk& c){ read_nodes(p,c); });
    db.rows(code(chain,"edges"),[&](const Chunk& c){ read_edges(p,pos,c); });
    std::cerr<<chain<<" "<<p.jobs.size()<<" actors "<<p.points.size()<<" steps "<<p.edges.size()<<" paths\n";
}
struct Range {
    int a,b;
    int length() const { return b-a; }
};
struct Actor {
    const Point* x;
    int size;
    vector<Range> groups;
    vector<vector<int>> next;
    explicit Actor(const Pool& p,const Work& w): x(p.points.data()+w.start),size(w.stop-w.start) {
        for(int i=0;i<size;) i=project(i);
        check(groups.front().a==0 && !x[0].game,"missing actor projection");
        next.resize(count());
        for(int i=w.edgeStart;i<w.edgeStop;++i) connect(p.edges[i]);
        for(int i=0;i<count();++i) check(x[i].tx==i,"actor rank mismatch");
    }
    int project(int first) {
        int end=first+1;
        while(end<size && x[first].game==x[end].game) ++end;
        groups.push_back({first,end});
        return end;
    }
    int count() const {return groups.front().b;}
    void connect(Edge e) {
        check(e.a>=0 && e.b<count() && x[e.a].h==x[e.b].h,"path endpoint");
        auto& dst=next[e.a];
        check(dst.empty() || dst.back()<e.b,"paths not sorted");
        dst.push_back(e.b);
    }
    bool precedes(int u,int v) const {
        if(u>=v) return false;
        if(x[u].h!=x[v].h) return true;
        return std::binary_search(next[u].begin(),next[u].end(),v);
    }
};
