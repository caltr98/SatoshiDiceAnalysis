#pragma once
#include "exact.hpp"
#include <climits>
#include <queue>
#include <memory>

// A bit for each stage, relative to a single step and strategy.
// Witnesses are independent of proof. Only a legal joint replay updates them.
struct Cell {
    unsigned short observedAll=31,observedAny=0,all=31,any=0,lo=0,hi=0,start=0,canStart=0;
    bool same=false,stable=true;
    int root=0;
    void see(int bits) {all&=bits; any|=bits;observedAll&=bits;observedAny|=bits;}
    void exact() {validate();
        check(all==observedAll && any==observedAny,"local assertion disagrees with enumeration");
        lo=all; hi=any;}
    void validate() const {
        check(!(lo&~all) && !(any&~hi),"replay outside proven range");
        check(!(lo&2) || (lo&1),"post without raw");
        check(!same || (lo&1),"raw A outside B+C");
    }
};
using Count=std::array<int,9>;
struct History {
    const Actor& p;
    vector<Cell> cells;
    Count mn,mx{};
    int scans=0;
    bool exact=false;
    History(const Actor& a):p(a),cells(p.size+p.count()){mn.fill(INT_MAX);}
    int key(int i,Rule r)const {return r==D?p.size+i:i;}
    Cell& at(int i,Rule r){return cells[key(i,r)];}
    void record(int i,Rule r,const Member& step,bool drop,Count& n,int bits) {
        auto& c=at(i,r);
        if(!scans) c.root=step.opening;
        c.see(!step.opening?0:((drop?1:3)|bits));
        if(step.opening==i+1) {++n[r-1]; if(!drop) ++n[r+2]; if(bits&4) ++n[r+5];}
    }
    void evaluate(const Replay& v) {
        Count n{};
        for(int i=0;i<p.count();++i) progress(i,v,n);
        for(int i=p.count();i<p.size;++i) record(i,Flat,v.fm[i+1],v.drop[v.fm[i+1].opening],n,v.f[v.fm[i+1].opening]);
        for(int k=0;k<9;k++) {mn[k]=std::min(mn[k],n[k]); mx[k]=std::max(mx[k],n[k]);}
        ++scans;
    }
    void progress(int i,const Replay& v,Count& n) {
        record(i,M,v.mm[i+1],v.drop[v.mm[i+1].opening],n,v.m[v.mm[i+1].opening]);
        record(i,D,v.dm[i+1],v.dropD[v.dm[i+1].opening],n,v.d[v.dm[i+1].opening]);
    }
};
inline vector<int> identity(int n){
    vector<int> v(n);
    std::iota(v.begin(),v.end(),0);
    return v;
}

// All joins of an actual candidate are included in these directed graphs.
// For M, a run vulnerable to Flat cannot include an accepted increase.
struct Links {
    vector<vector<int>> next,prev;
    explicit Links(int n):next(n),prev(n){}
    void add(int i,int j){next[i].push_back(j);prev[j].push_back(i);}
    static vector<char> spread(const vector<vector<int>>& arcs,vector<char> mark){
        vector<int> q;
        for(int i=0;i<int(mark.size());i++) if(mark[i]) q.push_back(i);
        for(size_t i=0;i<q.size();i++) for(int v:arcs[q[i]]) if(!mark[v]) {mark[v]=1;q.push_back(v);}
        return mark;
    }
    vector<char> touches(const vector<char>& seed)const{
        auto a=spread(next,seed),b=spread(prev,seed);
        for(size_t i=0;i<a.size();i++) a[i]|=b[i];
        return a;
    }
};
struct Poss {
    bool left=false,right=false,joinIn=false,joinOut=false;
    bool nonRise=false,anyRise=false,allInRise=true,allOutRise=true;
    int bad=0;
};
struct Scope {
    History& h;
    const Order& g;
    Rule rule;
    int off;
    vector<Poss> s;
    Links links;
    const Automaton* scan;
    Scope(History& z,const Order& x,Rule r,int a,const Automaton* engine=nullptr):
        h(z),g(x),rule(r),off(a),s(g.size),links(g.size),scan(engine) {
        for(int i:g.first) s[i].left=true;
        for(int i:g.last) s[i].right=true;
        for(int i=0;i<g.size;i++) for(int j:g.out[i]) edge(i,j,mask(i,j));
    }
    Cell& cell(int i) {return h.at(off+i,rule);}
    int root(int i) {return cell(i).root-off-1;}
    int mask(int i,int j)const{
        if(scan) return scan->alternatives(i,j);
        return flat_ok(g.x[i],g.x[j])?2:1;
    }
    void broken(int i,int m){
        if(root(i)<0) return;
        auto& b=s[root(i)].bad;
        b=std::max(b,m==3?1:2);
    }
    void edge(int i,int j,int m){
        if(m&1) s[i].right=s[j].left=true;
        if(m&2) add(i,j);
        if(root(i)==root(j)) {if(m&1) broken(i,m);return;}
        if(m&2) {broken(i,m);broken(j,m);}
    }
    void add(int i,int j){
        s[i].joinOut=s[j].joinIn=true;
        if(rule==M && raises(g.x[i],g.x[j])) {s[i].anyRise=s[j].anyRise=true;return;}
        links.add(i,j);
        s[i].allOutRise=s[j].allInRise=false;
        s[i].nonRise=s[j].nonRise=true;
    }
    bool canFailOpen(int i,int j)const{
        if(!scan) return !flat_ok(g.x[i],g.x[j]);
        return !advances(rule,open_state(rule,g.x[i]),g.x[i],g.x[j]);
    }
    // A nonmember must have a break on both sides. A triple p,i,j can
    // be consecutive iff no other projected vertex is forced inside it.
    bool triple(int p,int i,int j)const{
        if(p<0||j<0) return true;
        if(p==j||g.before(j,p)) return false;
        if(!g.before(p,j)) return true;
        for(int k:g.out[p]) if(k!=i&&g.before(p,k)&&g.before(k,j)) return false;
        return true;
    }
    bool first(int i)const{return std::binary_search(g.first.begin(),g.first.end(),i);}
    bool last(int i)const{return std::binary_search(g.last.begin(),g.last.end(),i);}
    bool endPair(int p,int i)const{
        if(p<0) return g.size==1;
        for(int k:g.out[p]) if(k!=i&&g.before(p,k)) return false;
        return true;
    }
    bool beginPair(int i,int j)const{
        for(int k:g.in[j]) if(k!=i&&g.before(k,j)) return false;
        return true;
    }
    bool possibleRight(int p,int i)const{
        if(last(i)&&endPair(p,i)) return true;
        for(int j:g.out[i]) if(canFailOpen(i,j)&&triple(p,i,j)&&(p>=0||beginPair(i,j))) return true;
        return false;
    }
    // A definite incoming break makes the result independent of the prefix.
    // The local scanner has to open i anew (or remain inactive).
    int isolate(int i)const{
        if(first(i)&&possibleRight(-1,i)) return 2;
        int result=0;
        for(int p:g.in[i]) if(mask(p,i)&1 && possibleRight(p,i)){
            if(mask(p,i)==1) return 2;
            result=1;
        }
        return result;
    }
    void refine(int i){
        Cell& c=cell(i);
        if(!c.hi) return;
        if(!c.root) { positive(i,c);return; }
        if(!c.lo) isolation(i,c);
    }
    void isolation(int i,Cell& c){
        int k=isolate(i);
        if(!k) c.lo=1;
        if(k==2) c.all=0;
    }
    void positive(int i,Cell& c){
        for(int p:g.in[i]) if(mask(p,i)==2) {c.any|=1;return;}
        for(int j:g.out[i]) if(mask(i,j)==2) {c.any|=1;return;}
    }
    bool inevitable(int i)const{
        if(!s[i].left || !s[i].right) return true;
        if(std::find(g.last.begin(),g.last.end(),i)!=g.last.end()) return false;
        for(int j:g.out[i]) if(canFailOpen(i,j)) return false;
        return true;
    }
    bool uniform(int i,int end,Trace* trace){
        if(!g.left_cut(i)||!g.right_cut(end-1)||s[i].bad==2) return false;
        if(!s[i].bad) return true;
        Claim c{0,rule,i,end};
        return trace && !trace->changes(c);
    }
    void certify(const vector<Member>& rows,Trace* trace=nullptr){
        for(int i=0;i<g.size;++i) if(root(i)==i) mark(i,rows[off+i+1].size,trace);
        for(int i=0;i<g.size;++i) raw(i);
    }
    void mark(int i,int len,Trace* trace){
        if(uniform(i,i+len,trace)) for(int j=i;j<i+len;j++) cell(j).same=true;
    }
    void raw(int i){
        auto& c=cell(i);
        c.lo=c.same || (c.root && inevitable(i));
        c.hi=s[i].joinIn||s[i].joinOut;
        refine(i);
        c.start=c.lo && !s[i].joinIn;
        c.canStart=s[i].left && s[i].joinOut;
    }
    // Each accepted edge can be ordinary, informative or both depending on state.
    int categories(int i,int j,int bit)const{
        auto& u=g.x[i]; auto& v=g.x[j];
        if(!scan) return flat_ok(u,v)?kind(u,v,0,bit):0;
        int result=0;
        for(auto& x:scan->at[i]) if(advances(rule,x.first,u,v)) result|=kind(u,v,x.first.first,bit);
        return result;
    }
    int kind(const Point& u,const Point& v,I unit,int bit)const{
        return signal(rule,u,v,unit)&bit?2:1;
    }
    struct Reach {
        Links ordinary,joins;
        vector<char> from,to,past,future;
        explicit Reach(int n):ordinary(n),joins(n),from(n),to(n),past(n),future(n){}
        void add(int i,int j,int type){
            if(type) joins.add(i,j);
            if(type&1) ordinary.add(i,j);
            if(type&2) future[i]=past[j]=1;
        }
        void close(){
            from=Links::spread(ordinary.next,from);
            to=Links::spread(ordinary.prev,to);
            past=Links::spread(joins.next,past);
            future=Links::spread(joins.prev,future);
        }
        vector<char> plain(){
            vector<char> out(from.size());
            for(int i=0;i<int(out.size());i++) if(from[i])
                for(int j:ordinary.next[i]) if(to[j]) out[i]=out[j]=1;
            return out;
        }
    };
    void populate(Reach& a,int i,int bit)const{
        a.from[i]=s[i].left; a.to[i]=s[i].right;
        for(int j:g.out[i]) a.add(i,j,categories(i,j,bit));
    }
    void annotate(Reach& a,const vector<char>& plain,int i,int bit){
        auto& c=cell(i);
        if((c.lo&1) && !plain[i]) c.lo|=bit;
        if((c.hi&1) && (a.past[i]||a.future[i])) c.hi|=bit;
    }
#include "cuts.inc"
    void evidence(int bit){
        Reach a(g.size);
        for(int i=0;i<g.size;i++) populate(a,i,bit);
        restrictEdges(a);
        a.close();
        auto plain=a.plain();
        wholeEvidence(plain);
        for(int i=0;i<g.size;i++) annotate(a,plain,i,bit);
    }
    bool mustRise(int i){
        auto& t=s[i];
        return (cell(i).lo&1) && (!t.nonRise || (!t.left&&t.allInRise) || (!t.right&&t.allOutRise));
    }
    void retained(int i,bool guaranteed,bool possible){
        auto& c=cell(i);
        if(guaranteed && (c.lo&1)) c.lo|=2;
        if(possible && (c.hi&1)) c.hi|=2;
    }
};

struct Joint {
    History& h;
    const Actor& p;
    const Replay& ref;
    Book book;
    Order graph;
    vector<char> maybeFlat,sureFlat,maybeRise,sureRise;
    Joint(History& z,const Replay& v):h(z),p(z.p),ref(v),book(p),graph(p,p.groups[0]),
        maybeFlat(p.count()),sureFlat(p.count()),maybeRise(p.count()),sureRise(p.count()) {}
    void certify(){
        progressive(M,ref.mm);
        progressive(D,ref.dm);
        for(auto& c:h.cells) c.validate();
    }
    void progressive(Rule rule,const vector<Member>& rows){
        Automaton a(graph,book,rule);
        a.discover();
        Trace trace(a);
        Scope scope(h,graph,rule,0,&a);
        decide(scope,trace,rows,a);
    }
    void decide(Scope& q,Trace& t,const vector<Member>& rows,Automaton& a){
        q.certify(rows,&t);
        q.evidence(4); q.evidence(8); q.evidence(16);
        if(q.rule==M) {rises(q,a);flat();martingale(q);}
        else dalembert(q);
    }
    void rises(Scope& q,Automaton& a){
        a.priority();
        for(auto& x:a.states) if(x.past||x.future) maybeRise[x.pos]=1;
        for(int i=0;i<p.count();i++) sureRise[i]=q.mustRise(i);
    }
    void flat(){
        for(size_t k=1;k<p.groups.size();++k) project(p.groups[k]);
    }
    void project(Range f){
        Order order(p,f);
        Scope q(h,order,Flat,f.a);
        q.certify(ref.fm);
        q.evidence(4); q.evidence(8);
        projectRivals(q);
    }
    void projectRivals(Scope& q){
        vector<char> priority(q.g.size);
        for(int i=0;i<q.g.size;i++) priority[i]=maybeRise[q.g.x[i].tx];
        auto danger=q.links.touches(priority);
        for(int i=0;i<q.g.size;i++) projectCell(q,i,q.g.x[i].tx,danger[i]);
    }
    void projectCell(Scope& q,int i,int tx,bool risk){
        auto& c=q.cell(i);
        maybeFlat[tx]|=c.hi&1;
        sureFlat[tx]|=c.lo&1;
        q.retained(i,!risk,!sureRise[tx]);
    }
    void martingale(Scope& q){
        auto danger=q.links.touches(maybeFlat);
        for(int i=0;i<p.count();++i)
            q.retained(i,sureRise[i]||!danger[i],maybeRise[i]||!sureFlat[i]);
    }
    void dalembert(Scope& q){
        vector<char> rival=maybeFlat;
        for(int i=0;i<p.count();++i) rival[i]|=h.at(i,M).hi&1;
        auto danger=q.links.touches(rival);
        for(int i=0;i<p.count();++i) q.retained(i,!danger[i],!sureFlat[i]&&!(h.at(i,M).lo&1));
    }
};

// Enumerate complete orders while they fit in the per-actor path cache.
// If it fills, its contents remain valid witnesses but prove no universals.
struct Paths {
    const Actor& p;
    vector<int> degree,path;
    set<int> ready;
    vector<vector<int>> saved;
    explicit Paths(const Actor& a):p(a),degree(a.count()){
        for(auto& out:p.next) for(int j:out) ++degree[j];
        for(int i=0;i<p.count();i++) if(!degree[i]) ready.insert(i);
    }
    void push(int i){
        ready.erase(i);
        path.push_back(i);
        for(int j:p.next[i]) if(!--degree[j]) ready.insert(j);
    }
    void pop(int i){
        for(int j:p.next[i]) if(!degree[j]++) ready.erase(j);
        ready.insert(i);
        path.pop_back();
    }
    bool visit(int i){
        push(i);
        bool complete=enumerate();
        pop(i);
        return complete;
    }
    bool enumerate(){
        if(ready.empty()) return remember();
        int height=p.x[*ready.begin()].h;
        for(auto it=ready.begin();it!=ready.end()&&p.x[*it].h==height;)
            {int i=*it; if(!visit(i)) return false; it=ready.upper_bound(i);}
        return true;
    }
    bool remember(){
        if((saved.size()+1)*(sizeof(vector<int>)+path.size()*sizeof(int))>16384) return false;
        saved.push_back(path);
        return true;
    }
};
using Priority=std::tuple<I,I,int>;
inline Priority priority(const Point& z,int mode) {
    I sign=mode%2?1:-1;
    if(mode>=8) return {I(z.tx%(2+(mode-8)/2)),sign*z.tx,z.tx};
    if(mode<2) return {0,0,int(sign*z.tx)};
    if(mode<4) return {sign*z.b,0,int(-sign*z.tx)};
    if(mode<6) return {sign*z.y,sign*z.b,-z.tx};
    return {sign*z.n, -sign*z.b,-z.tx};
}
inline vector<int> greedy(const Actor& p,int mode) {
    using Key=std::tuple<int,Priority,int>;
    std::priority_queue<Key> pending;
    vector<int> v,deg(p.count());
    for(auto& row:p.next) for(int j:row) ++deg[j];
    auto offer=[&](int i){pending.emplace(-p.x[i].h,priority(p.x[i],mode),i);};
    for(int i=0;i<p.count();i++) if(!deg[i]) offer(i);
    while(!pending.empty()){
        int i=std::get<2>(pending.top());
        pending.pop();
        v.push_back(i);
        for(int j:p.next[i]) if(!--deg[j]) offer(j);
    }
    return v;
}
inline void completeHistory(History& h){
    h.exact=true;
    for(auto& c:h.cells) c.exact();
}
inline void witnesses(History& h){
    Paths paths(h.p);
    bool complete=size_t(h.p.count())*sizeof(int)<16384 && paths.enumerate();
    for(size_t i=1;i<paths.saved.size();i++) h.evaluate(Replay(h.p,paths.saved[i]));
    if(complete) return completeHistory(h);
    for(int mode=1;mode<=23;mode++) h.evaluate(Replay(h.p,greedy(h.p,mode)));
}
inline void analyze(History& h){
    Replay v(h.p,identity(h.p.count()));
    h.evaluate(v);
    Joint(h,v).certify();
    if(std::all_of(h.p.x,h.p.x+h.p.count(),[](Point z){return z.fixed;})){
        for(auto& c:h.cells) check(c.same==bool(c.root),"unique set mismatch");
        return completeHistory(h);
    }
    witnesses(h);
}
